#!/usr/bin/env bash
# Decompress every *.ndjson.zst under data/raw/ into data/decompressed/.
# Requires zstd. On macOS: `brew install zstd`. On Debian/Ubuntu: `apt install zstd`.

set -euo pipefail

SRC="${SRC:-data/raw}"
DST="${DST:-data/decompressed}"
mkdir -p "$DST"

command -v zstd >/dev/null || { echo "zstd not installed"; exit 1; }

shopt -s nullglob
found=0
for f in "$SRC"/*.ndjson.zst "$SRC"/*.zst; do
  found=1
  name="$(basename "$f" .zst)"
  echo "==> $name"
  zstd -d -f -o "$DST/$name" "$f"
  lines=$(wc -l < "$DST/$name")
  echo "    $lines lines"
done

if [[ $found -eq 0 ]]; then
  echo "no .zst files found under $SRC — run 'make fetch' first"
  exit 2
fi

echo
echo "Done. Files in $DST:"
ls -lh "$DST"
