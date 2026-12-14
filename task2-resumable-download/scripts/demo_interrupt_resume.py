"""Demo: interrupt a download (network drop, then SIGKILL) and resume it.

Run: python3 scripts/demo_interrupt_resume.py
Uses the local test server from tests/support.py; no internet needed.
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
from support import TestServer, make_data  # noqa: E402
from resumable_download import DownloadError, __version__, download  # noqa: E402

SIZE = 4 * 1024 * 1024


def sha(b):
    return hashlib.sha256(b).hexdigest()[:16]


def synced(path):
    with open(path + ".part.meta") as f:
        return json.load(f)["synced"]


def main():
    print(f"resumable-download v{__version__}  |  file size {SIZE:,} bytes")
    data = make_data(SIZE)
    with tempfile.TemporaryDirectory() as tmp, TestServer(data) as srv:
        st = srv.state
        # 1. network drop
        print("\n[1] Network drop")
        save = os.path.join(tmp, "a.bin")
        st.drop_after = 1_500_000
        try:
            download(srv.url, save, sync_every=100_000)
        except DownloadError as e:
            print(f"    interrupted: {type(e).__name__}: {e}")
        print(f"    .part on disk: {os.path.getsize(save + '.part'):,} bytes, final file exists: {os.path.exists(save)}")
        st.drop_after = None
        n = len(st.requests)
        download(srv.url, save)
        print(f"    resume request: Range={st.requests[n][0]!r} If-Range={st.requests[n][1]!r}")
        with open(save, "rb") as f:
            got = f.read()
        print(f"    sha256 expected {sha(data)}  got {sha(got)}  -> {'OK' if got == data else 'MISMATCH'}")

        # 2. process killed
        print("\n[2] Process killed (SIGKILL)")
        save = os.path.join(tmp, "b.bin")
        st.throttle = 0.01
        victim = os.path.join(ROOT, "tests", "_victim.py")
        p = subprocess.Popen([sys.executable, victim, srv.url, save])
        while not (os.path.exists(save + ".part") and os.path.getsize(save + ".part") >= 1_000_000):
            time.sleep(0.005)
        p.kill()
        p.wait()
        print(f"    child pid {p.pid} killed, exit code {p.returncode}")
        print(f"    .part on disk: {os.path.getsize(save + '.part'):,} bytes, recorded synced offset: {synced(save):,}")
        st.throttle = 0
        n = len(st.requests)
        download(srv.url, save)
        print(f"    resume request: Range={st.requests[n][0]!r}")
        with open(save, "rb") as f:
            got = f.read()
        print(f"    sha256 expected {sha(data)}  got {sha(got)}  -> {'OK' if got == data else 'MISMATCH'}")
        print(f"    leftovers: {sorted(os.listdir(tmp))}")


if __name__ == "__main__":
    main()
