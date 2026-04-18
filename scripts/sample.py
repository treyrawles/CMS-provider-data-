"""Extract a small, representative sample of each NDJSON resource file.

Writes samples/<Resource>.sample.ndjson with the first N lines of each
decompressed file under data/decompressed/. These samples are small enough
to commit to git and are what Claude on the web can read directly.
"""

from __future__ import annotations

import os
import pathlib
import sys

SRC = pathlib.Path("data/decompressed")
DST = pathlib.Path("samples")
N = int(os.environ.get("SAMPLE_N", "200"))


def main() -> int:
    if not SRC.exists():
        print(f"no {SRC}/ — run 'make decompress' first", file=sys.stderr)
        return 2

    DST.mkdir(parents=True, exist_ok=True)
    any_written = False
    for f in sorted(SRC.glob("*.ndjson")):
        out = DST / f"{f.stem}.sample.ndjson"
        with f.open("r", encoding="utf-8") as src, out.open("w", encoding="utf-8") as dst:
            for i, line in enumerate(src):
                if i >= N:
                    break
                dst.write(line)
        print(f"  {f.name} -> {out} ({N} lines)")
        any_written = True

    if not any_written:
        print("no *.ndjson files found under data/decompressed/", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
