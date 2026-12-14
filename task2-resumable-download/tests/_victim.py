"""Child process used by the SIGKILL test: downloads slowly until it is killed."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from resumable_download import download  # noqa: E402

url, path = sys.argv[1], sys.argv[2]
download(url, path, chunk_size=16 * 1024, sync_every=64 * 1024)
