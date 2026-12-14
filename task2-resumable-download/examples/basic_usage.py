"""Minimal caller of download(url, save_path).

Usage: python3 examples/basic_usage.py <url> <save_path>
If interrupted (Ctrl-C, network drop, kill), run the same command again to resume.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from resumable_download import download  # noqa: E402

url, save_path = sys.argv[1], sys.argv[2]
download(url, save_path)
print(f"saved {os.path.getsize(save_path):,} bytes to {save_path}")
