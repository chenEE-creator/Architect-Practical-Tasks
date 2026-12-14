"""Build releases/resumable-download-v<VERSION>.zip from the committed task-2 tree.

Usage (from anywhere):
    python3 scripts/make_release.py [git-ref] [--version X.Y.Z]

Only files under task2-resumable-download/ at <git-ref> (default HEAD) are packed,
excluding releases/ itself, so nothing from task 1 or uncommitted work is included.
Versions before v0.4.0 have no VERSION file: pass --version for them.
"""
import argparse
import hashlib
import io
import os
import subprocess
import zipfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SUBDIR = "task2-resumable-download"


def git(*args: str) -> bytes:
    # Run from the repository root: from a subdirectory `git archive` limits
    # the archive to that subdirectory's paths and would produce an empty zip.
    root = subprocess.run(["git", "-C", HERE, "rev-parse", "--show-toplevel"],
                          check=True, capture_output=True, text=True).stdout.strip()
    return subprocess.run(["git", "-C", root, *args], check=True, capture_output=True).stdout


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("ref", nargs="?", default="HEAD")
    ap.add_argument("--version")
    a = ap.parse_args()
    version = a.version or git("show", f"{a.ref}:{SUBDIR}/VERSION").decode().strip()
    name = f"resumable-download-v{version}"

    raw = git("archive", "--format=zip", f"--prefix={name}/", f"{a.ref}:{SUBDIR}")
    out_dir = os.path.join(HERE, "releases")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"{name}.zip")
    with zipfile.ZipFile(io.BytesIO(raw)) as src, zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as dst:
        for info in src.infolist():
            if info.filename.startswith(f"{name}/releases/"):
                continue
            dst.writestr(info, src.read(info))
    with zipfile.ZipFile(path) as check:
        if len(check.namelist()) < 3:
            raise SystemExit(f"{path} looks empty; aborting")
    digest = hashlib.sha256(open(path, "rb").read()).hexdigest()
    with open(path + ".sha256", "w") as f:
        f.write(f"{digest}  {name}.zip\n")
    print(f"built releases/{name}.zip")


if __name__ == "__main__":
    main()
