import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest

from support import TestServer, make_data
from resumable_download import ChecksumMismatch, DownloadError, download

SIZE = 4 * 1024 * 1024 + 123  # not a multiple of any chunk size
VICTIM = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_victim.py")


def read(path):
    with open(path, "rb") as f:
        return f.read()


def range_start(header):
    return int(re.match(r"bytes=(\d+)-", header).group(1))


class DownloadTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.save = os.path.join(self._tmp.name, "out", "file.bin")
        self.data = make_data(SIZE)
        self.server = TestServer(self.data)
        self.server.__enter__()
        self.addCleanup(self.server.__exit__)
        self.st = self.server.state
        self.url = self.server.url

    def assertClean(self):
        """Only the final file remains; no .part/.meta/.lock leftovers."""
        self.assertEqual(os.listdir(os.path.dirname(self.save)), ["file.bin"])

    def test_plain_download(self):
        download(self.url, self.save)
        self.assertEqual(read(self.save), self.data)
        self.assertClean()
        self.assertEqual(self.st.requests, [(None, None)])

    def test_connection_drop_then_resume(self):
        self.st.drop_after = 1_500_000
        with self.assertRaises(DownloadError):
            download(self.url, self.save, sync_every=100_000)
        self.assertFalse(os.path.exists(self.save), "no final file after a partial download")
        got = os.path.getsize(self.save + ".part")
        self.assertGreater(got, 0)
        self.assertLessEqual(got, 1_500_000)

        self.st.drop_after = None  # network is back
        before = len(self.st.requests)
        download(self.url, self.save)
        self.assertEqual(read(self.save), self.data)
        self.assertClean()
        rng, if_range = self.st.requests[before]
        self.assertGreater(range_start(rng), 0, "second call must resume, not restart")
        self.assertEqual(range_start(rng), got, "resume offset = bytes already saved")
        self.assertEqual(if_range, self.st.etag)

    def test_repeated_drops_eventually_complete(self):
        self.st.drop_after = 700_000
        for _ in range(20):
            try:
                download(self.url, self.save, sync_every=100_000)
                break
            except DownloadError:
                pass
        self.assertEqual(read(self.save), self.data)
        self.assertClean()

    def test_process_killed_then_resume(self):
        self.st.throttle = 0.01  # ~1.3 s for the whole file: enough time to kill it
        proc = subprocess.Popen([sys.executable, VICTIM, self.url, self.save])
        part = self.save + ".part"
        deadline = time.time() + 20
        while time.time() < deadline:
            if os.path.exists(part) and os.path.getsize(part) >= 600_000:
                break
            time.sleep(0.005)
        proc.kill()  # SIGKILL: no cleanup code runs in the child
        proc.wait()
        self.assertFalse(os.path.exists(self.save), "download should not have finished")
        self.assertTrue(os.path.exists(part))
        self.assertTrue(os.path.exists(self.save + ".part.meta"))
        with open(self.save + ".part.meta") as f:
            saved = json.load(f)["synced"]
        self.assertGreater(saved, 0)

        self.st.throttle = 0
        before = len(self.st.requests)
        download(self.url, self.save)
        self.assertEqual(read(self.save), self.data)
        self.assertClean()
        self.assertEqual(range_start(self.st.requests[before][0]), saved)

    def test_untrusted_tail_is_discarded(self):
        """Simulates power loss: file tail past the last fsync holds garbage."""
        good = 1_000_000
        os.makedirs(os.path.dirname(self.save))
        with open(self.save + ".part", "wb") as f:
            f.write(self.data[:good] + b"\x00garbage" * 1000)
        with open(self.save + ".part.meta", "w") as f:
            json.dump({"url": self.url, "etag": self.st.etag, "last_modified": None,
                       "total": SIZE, "synced": good}, f)
        download(self.url, self.save)
        self.assertEqual(read(self.save), self.data)
        self.assertEqual(range_start(self.st.requests[0][0]), good)

    def test_server_without_range_support_restarts(self):
        self.st.drop_after = 1_000_000
        with self.assertRaises(DownloadError):
            download(self.url, self.save, sync_every=100_000)
        self.st.drop_after, self.st.ignore_range = None, True
        download(self.url, self.save)
        self.assertEqual(read(self.save), self.data)
        self.assertClean()

    def test_remote_file_changed_restarts(self):
        self.st.drop_after = 1_000_000
        with self.assertRaises(DownloadError):
            download(self.url, self.save, sync_every=100_000)
        new = make_data(SIZE + 5000, seed=1)
        self.st.data, self.st.etag, self.st.drop_after = new, '"v2"', None
        download(self.url, self.save)
        self.assertEqual(read(self.save), new, "must not mix bytes of old and new versions")
        self.assertClean()

    def test_killed_after_last_byte_before_rename(self):
        """Whole file is in .part and recorded; server answers 416 -> just finalize."""
        os.makedirs(os.path.dirname(self.save))
        with open(self.save + ".part", "wb") as f:
            f.write(self.data)
        with open(self.save + ".part.meta", "w") as f:
            json.dump({"url": self.url, "etag": self.st.etag, "last_modified": None,
                       "total": SIZE, "synced": SIZE}, f)
        download(self.url, self.save)
        self.assertEqual(read(self.save), self.data)
        self.assertClean()

    def test_checksum_ok_and_mismatch(self):
        download(self.url, self.save, sha256=self.st.sha256())
        self.assertEqual(read(self.save), self.data)
        other = self.save + "2"
        with self.assertRaises(ChecksumMismatch):
            download(self.url, other, sha256="0" * 64)
        self.assertFalse(os.path.exists(other))
        self.assertFalse(os.path.exists(other + ".part"))

    def test_existing_file_is_not_downloaded_again(self):
        download(self.url, self.save)
        n = len(self.st.requests)
        download(self.url, self.save)
        self.assertEqual(len(self.st.requests), n)


if __name__ == "__main__":
    unittest.main()
