#!/usr/bin/env sh
# Build releases/resumable-download-v<VERSION>.zip from the committed tree of task 2.
# Usage: scripts/make_release.sh [git-ref]   (default: HEAD; commit first, the archive uses committed files)
# Only task2-resumable-download/ is archived; nothing from task 1 is included.
set -eu
cd "$(dirname "$0")/.."
REF="${1:-HEAD}"
# Versions before v0.4.0 have no VERSION file: set VERSION_OVERRIDE=x.y.z for them.
VERSION="${VERSION_OVERRIDE:-$(git show "$REF:task2-resumable-download/VERSION" | tr -d '[:space:]')}"
NAME="resumable-download-v$VERSION"
mkdir -p releases
git archive --format=zip --prefix="$NAME/" -o "releases/$NAME.zip" "$REF:task2-resumable-download" \
  -- . ':(exclude)releases'
(cd releases && sha256sum "$NAME.zip" > "$NAME.zip.sha256")
echo "built releases/$NAME.zip"
