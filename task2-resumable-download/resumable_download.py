"""Resumable HTTP download using only the Python standard library.

    download(url, save_path)

Interrupted calls (network drop, SIGKILL, power loss) leave a ``<save_path>.part``
file and a small ``<save_path>.part.meta`` JSON file. Calling ``download`` again
with the same arguments resumes from the last durable offset.

See README.md for the design notes.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import urllib.error
import urllib.request
from typing import Optional

__version__ = "0.4.0"

__all__ = ["__version__", "download", "DownloadError", "IncompleteDownload", "ChecksumMismatch"]

CHUNK_SIZE = 64 * 1024
SYNC_EVERY = 1024 * 1024  # fsync the .part file and record progress every 1 MiB


class DownloadError(Exception):
    """Base class for download failures."""


class IncompleteDownload(DownloadError):
    """The server closed the connection before all bytes arrived."""


class ChecksumMismatch(DownloadError):
    """The finished file does not match the expected SHA-256."""


# ---------------------------------------------------------------- small helpers

def _fsync_dir(path: str) -> None:
    # Make the rename durable. Not supported on Windows, so best effort.
    with contextlib.suppress(OSError):
        fd = os.open(path, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def _write_meta(path: str, meta: dict) -> None:
    """Atomically replace the metadata file."""
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(meta, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def _load_meta(path: str) -> Optional[dict]:
    try:
        with open(path, encoding="utf-8") as f:
            meta = json.load(f)
        if isinstance(meta, dict) and isinstance(meta.get("synced"), int):
            return meta
    except (OSError, ValueError):
        pass
    return None


def _discard(*paths: str) -> None:
    for p in paths:
        with contextlib.suppress(FileNotFoundError):
            os.remove(p)


@contextlib.contextmanager
def _exclusive_lock(path: str):
    """Stop two processes from writing the same .part file (released on kill)."""
    f = open(path, "a+b")
    try:
        try:
            import fcntl
        except ImportError:  # Windows: no locking, document the limitation
            fcntl = None
        if fcntl is not None:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as exc:
                raise DownloadError("another download of this file is in progress") from exc
        yield
    finally:
        f.close()


def _validator(etag: Optional[str], last_modified: Optional[str]) -> Optional[str]:
    """Value usable in If-Range. Weak ETags are not allowed there."""
    if etag and not etag.startswith("W/"):
        return etag
    return last_modified


def _sha256_of(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


# ---------------------------------------------------------------------- public

def download(
    url: str,
    save_path: str,
    *,
    sha256: Optional[str] = None,
    chunk_size: int = CHUNK_SIZE,
    sync_every: int = SYNC_EVERY,
    timeout: float = 30.0,
) -> str:
    """Download ``url`` to ``save_path``, resuming an earlier interrupted attempt.

    Returns ``save_path``. Raises ``DownloadError`` subclasses or ``OSError``
    (``URLError`` etc.) when interrupted; call again with the same arguments to
    resume. If ``save_path`` already exists it is treated as complete and no
    request is made. ``sha256`` (hex) optionally verifies the final content.
    """
    save_path = os.fspath(save_path)
    if os.path.exists(save_path):
        return save_path

    directory = os.path.dirname(os.path.abspath(save_path))
    os.makedirs(directory, exist_ok=True)
    part, meta_path, lock_path = save_path + ".part", save_path + ".part.meta", save_path + ".part.lock"

    with _exclusive_lock(lock_path):
        if os.path.exists(save_path):  # finished by another process meanwhile
            return save_path
        _run(url, save_path, part, meta_path, sha256, chunk_size, sync_every, timeout)
    with contextlib.suppress(OSError):
        os.remove(lock_path)
    return save_path


# --------------------------------------------------------------------- engine

def _run(url, save_path, part, meta_path, sha256, chunk_size, sync_every, timeout):
    meta = _load_meta(meta_path)
    offset = 0
    if meta and meta.get("url") == url and os.path.exists(part):
        # Only bytes that were fsynced *and* recorded are trusted: after a power
        # loss the tail of the file may contain zeros or garbage.
        offset = min(meta["synced"], os.path.getsize(part))
        if not _validator(meta.get("etag"), meta.get("last_modified")):
            offset = 0  # cannot prove the remote file is unchanged -> start over
    else:
        meta = None
    if offset == 0:
        _discard(part, meta_path)
        meta = None

    for _ in range(2):  # at most one forced restart from zero
        headers = {"Accept-Encoding": "identity", "User-Agent": f"resumable-download/{__version__}"}
        if offset > 0:
            headers["Range"] = f"bytes={offset}-"
            headers["If-Range"] = _validator(meta.get("etag"), meta.get("last_modified"))
        try:
            resp = urllib.request.urlopen(
                urllib.request.Request(url, headers=headers), timeout=timeout
            )
        except urllib.error.HTTPError as err:
            if err.code == 416 and offset > 0:
                # Range not satisfiable: either we already hold the whole file
                # (killed just before the rename) or the file shrank.
                m = re.match(r"bytes \*/(\d+)", err.headers.get("Content-Range", ""))
                if m and int(m.group(1)) == offset:
                    with contextlib.suppress(OSError):
                        os.truncate(part, offset)
                    _finalize(part, meta_path, save_path, sha256)
                    return
                _discard(part, meta_path)
                offset, meta = 0, None
                continue
            raise

        with resp:
            status = resp.status
            if offset > 0 and status == 206:
                m = re.match(r"bytes (\d+)-(\d+)/(\d+|\*)", resp.headers.get("Content-Range", ""))
                new_etag = resp.headers.get("ETag")
                if not m or int(m.group(1)) != offset or (
                    new_etag and meta.get("etag") and new_etag != meta["etag"]
                ):
                    _discard(part, meta_path)
                    offset, meta = 0, None
                    continue
                total = int(m.group(3)) if m.group(3).isdigit() else None
            elif status == 200:
                # Fresh start, or the server ignored Range / If-Range failed
                # (file changed). Either way the body is the whole file.
                offset = 0
                length = resp.headers.get("Content-Length", "")
                total = int(length) if length.isdigit() else None
                meta = {
                    "url": url,
                    "etag": resp.headers.get("ETag"),
                    "last_modified": resp.headers.get("Last-Modified"),
                    "total": total,
                    "synced": 0,
                }
            else:
                raise DownloadError(f"unexpected HTTP status {status}")
            meta["total"] = total
            _stream(resp, part, meta_path, meta, offset, total, chunk_size, sync_every)
        _finalize(part, meta_path, save_path, sha256)
        return
    raise DownloadError("could not obtain a consistent response from the server")


def _stream(resp, part, meta_path, meta, offset, total, chunk_size, sync_every):
    mode = "r+b" if offset > 0 else "wb"
    with open(part, mode) as f:
        if offset > 0:
            f.truncate(offset)  # drop any untrusted tail
            f.seek(offset)
        meta["synced"] = offset
        _write_meta(meta_path, meta)
        written = offset
        last_sync = offset

        def checkpoint():
            f.flush()
            os.fsync(f.fileno())
            meta["synced"] = written
            _write_meta(meta_path, meta)

        try:
            while True:
                chunk = resp.read(chunk_size)
                if not chunk:
                    break
                f.write(chunk)
                written += len(chunk)
                if written - last_sync >= sync_every:
                    checkpoint()
                    last_sync = written
        except BaseException:
            # Interrupted (network error, Ctrl-C): keep what we have for next time.
            with contextlib.suppress(Exception):
                checkpoint()
            raise
        checkpoint()

    if total is not None and written != total:
        if written > total:
            _discard(part, meta_path)
            raise DownloadError("received more bytes than announced; discarded")
        raise IncompleteDownload(f"connection closed after {written} of {total} bytes")


def _finalize(part, meta_path, save_path, sha256):
    if sha256 is not None and _sha256_of(part) != sha256.lower():
        _discard(part, meta_path)
        raise ChecksumMismatch("SHA-256 of downloaded file does not match; partial data discarded")
    with open(part, "rb") as f:
        os.fsync(f.fileno())
    os.replace(part, save_path)  # atomic: save_path is either absent or complete
    _fsync_dir(os.path.dirname(os.path.abspath(save_path)))
    _discard(meta_path)
