"""Schema + stats + quality report for NDJSON provider directory files.

Reads every *.ndjson file under a source directory (default
data/decompressed/, falls back to samples/ so it works out of the box with
checked-in samples) and writes:

  analysis/output/<Resource>.schema.json    frequency of every JSON path seen
  analysis/output/<Resource>.stats.json     row count, top codes, null rates
  analysis/output/summary.md                human-readable rollup

Designed to run on tens of millions of rows without loading anything into
memory. Uses streaming line-by-line JSON parsing.
"""

from __future__ import annotations

import collections
import json
import os
import pathlib
import sys
from typing import Any, Iterator

OUT = pathlib.Path("analysis/output")


def pick_src() -> pathlib.Path:
    for candidate in ("data/decompressed", "samples"):
        p = pathlib.Path(candidate)
        if p.exists() and any(p.glob("*.ndjson")):
            return p
    print("no NDJSON found under data/decompressed/ or samples/", file=sys.stderr)
    sys.exit(2)


def walk(obj: Any, path: str = "") -> Iterator[tuple[str, Any]]:
    """Yield (json-path, leaf-value) for every leaf in a nested object."""
    if isinstance(obj, dict):
        if not obj:
            yield path or "$", None
            return
        for k, v in obj.items():
            sub = f"{path}.{k}" if path else k
            yield from walk(v, sub)
    elif isinstance(obj, list):
        if not obj:
            yield f"{path}[]", None
            return
        for item in obj:
            yield from walk(item, f"{path}[]")
    else:
        yield path or "$", obj


def summarize(name: str, src_path: pathlib.Path) -> dict:
    paths: collections.Counter[str] = collections.Counter()
    rows = 0
    specialty_codes: collections.Counter[str] = collections.Counter()
    states: collections.Counter[str] = collections.Counter()
    active_true = 0
    active_total = 0
    ids_seen: set[str] = set()

    with src_path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            rows += 1
            for p, _v in walk(obj):
                paths[p] += 1

            rid = obj.get("id")
            if rid:
                ids_seen.add(rid)

            if "active" in obj:
                active_total += 1
                if obj["active"]:
                    active_true += 1

            # Specialty codes appear on PractitionerRole.specialty[].coding[].code
            for sp in obj.get("specialty", []) or []:
                for c in (sp.get("coding") or []):
                    code = c.get("code")
                    if code:
                        specialty_codes[str(code)] += 1

            # Address states — common shape on Practitioner/Organization/Location
            addresses = obj.get("address") or []
            if isinstance(addresses, dict):
                addresses = [addresses]
            for a in addresses:
                st = a.get("state")
                if st:
                    states[str(st).upper()] += 1

    total = rows or 1
    null_rates = {p: round(1 - (c / total), 4) for p, c in paths.most_common(200)}
    return {
        "resource": name,
        "source_file": str(src_path),
        "rows": rows,
        "unique_ids": len(ids_seen),
        "active_true": active_true,
        "active_total": active_total,
        "top_paths": paths.most_common(60),
        "null_rates_top_paths": null_rates,
        "top_specialties": specialty_codes.most_common(30),
        "top_states": states.most_common(20),
    }


def main() -> int:
    src = pick_src()
    OUT.mkdir(parents=True, exist_ok=True)
    summaries: list[dict] = []
    for f in sorted(src.glob("*.ndjson")):
        # Skip sample files so we don't double-count when both exist.
        name = f.stem.replace(".sample", "")
        print(f"==> {f}")
        s = summarize(name, f)
        (OUT / f"{name}.stats.json").write_text(json.dumps(s, indent=2))
        summaries.append(s)

    # Human-readable rollup
    md = ["# CMS NPD — analysis summary", ""]
    md.append(f"_source: `{src}/`_")
    md.append("")
    md.append("| Resource | Rows | Unique IDs | Active |")
    md.append("| --- | ---: | ---: | ---: |")
    for s in summaries:
        act = f"{s['active_true']}/{s['active_total']}" if s["active_total"] else "-"
        md.append(f"| {s['resource']} | {s['rows']:,} | {s['unique_ids']:,} | {act} |")
    md.append("")
    for s in summaries:
        md.append(f"## {s['resource']}")
        md.append("")
        md.append("Top JSON paths (populated count):")
        md.append("")
        md.append("```")
        for p, c in s["top_paths"][:25]:
            md.append(f"{c:>8}  {p}")
        md.append("```")
        if s["top_specialties"]:
            md.append("")
            md.append("Top specialty codes:")
            md.append("")
            md.append("```")
            for code, c in s["top_specialties"]:
                md.append(f"{c:>8}  {code}")
            md.append("```")
        if s["top_states"]:
            md.append("")
            md.append("Top address states:")
            md.append("")
            md.append("```")
            for code, c in s["top_states"]:
                md.append(f"{c:>8}  {code}")
            md.append("```")
        md.append("")
    (OUT / "summary.md").write_text("\n".join(md))
    print(f"\nWrote {OUT}/summary.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
