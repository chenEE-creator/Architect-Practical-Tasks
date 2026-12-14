"""A tiny HTTP server with Range support and fault injection, for the tests."""
import hashlib
import os
import random
import re
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def make_data(size: int, seed: int = 0) -> bytes:
    return random.Random(seed).randbytes(size)


class State:
    def __init__(self, data: bytes):
        self.data = data
        self.etag = '"v1"'
        self.ignore_range = False   # always answer 200 with the full body
        self.drop_after = None      # send only N body bytes, then cut the connection
        self.throttle = 0.0         # seconds to sleep between 32 KiB chunks
        self.requests = []          # (Range header, If-Range header) per request

    def sha256(self) -> str:
        return hashlib.sha256(self.data).hexdigest()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # keep test output quiet
        pass

    def do_GET(self):
        st: State = self.server.state
        rng, if_range = self.headers.get("Range"), self.headers.get("If-Range")
        st.requests.append((rng, if_range))
        data, total = st.data, len(st.data)

        start = 0
        m = re.match(r"bytes=(\d+)-$", rng or "")
        if m and not st.ignore_range and (if_range is None or if_range == st.etag):
            start = int(m.group(1))
            if start >= total:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{total}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {start}-{total - 1}/{total}")
        else:
            self.send_response(200)
        body = data[start:]
        self.send_header("Content-Length", str(len(body)))
        self.send_header("ETag", st.etag)
        self.send_header("Accept-Ranges", "bytes")
        self.end_headers()

        limit = st.drop_after if st.drop_after is not None else len(body)
        try:
            for i in range(0, min(limit, len(body)), 32 * 1024):
                self.wfile.write(body[i:min(i + 32 * 1024, limit)])
                self.wfile.flush()
                if st.throttle:
                    time.sleep(st.throttle)
            if st.drop_after is not None:
                self.request.shutdown(socket.SHUT_RDWR)  # abrupt end, body incomplete
        except (BrokenPipeError, ConnectionResetError):
            pass  # client was killed


class TestServer:
    def __init__(self, data: bytes):
        self.state = State(data)
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.httpd.state = self.state
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}/file.bin"
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.httpd.shutdown()
        self.httpd.server_close()
