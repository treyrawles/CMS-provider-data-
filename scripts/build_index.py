"""Build a sqlite FTS5 index of Practitioners and Organizations.

Loads NDJSON (decompressed bulk files if present, otherwise samples/), writes
npd.sqlite with:

  practitioners(npi TEXT PRIMARY KEY, family TEXT, given TEXT, state TEXT, raw JSON)
  organizations(npi TEXT PRIMARY KEY, name TEXT, state TEXT, raw JSON)
  practitioners_fts / organizations_fts  -- FTS5 virtual tables

The prototype uses this db to answer typeahead and lookup queries.
"""

from __future__ import annotations

import json
import pathlib
import sqlite3
import sys

DB = pathlib.Path("npd.sqlite")


def pick_src() -> pathlib.Path:
    for candidate in ("data/decompressed", "samples"):
        p = pathlib.Path(candidate)
        if p.exists() and any(p.glob("*.ndjson")):
            return p
    print("no NDJSON found", file=sys.stderr)
    sys.exit(2)


def npi_from(obj: dict) -> str | None:
    for ident in obj.get("identifier") or []:
        sys_url = (ident.get("system") or "").lower()
        if "us-npi" in sys_url or sys_url.endswith("npi"):
            return ident.get("value")
    return obj.get("id")


def first_state(obj: dict) -> str | None:
    addrs = obj.get("address") or []
    if isinstance(addrs, dict):
        addrs = [addrs]
    for a in addrs:
        if a.get("state"):
            return str(a["state"]).upper()
    return None


def load_practitioners(conn: sqlite3.Connection, path: pathlib.Path) -> int:
    cur = conn.cursor()
    n = 0
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            npi = npi_from(obj) or ""
            name = (obj.get("name") or [{}])[0] if isinstance(obj.get("name"), list) else (obj.get("name") or {})
            family = name.get("family", "")
            given = " ".join(name.get("given", []) or [])
            state = first_state(obj) or ""
            cur.execute(
                "INSERT OR REPLACE INTO practitioners VALUES (?, ?, ?, ?, ?)",
                (npi, family, given, state, json.dumps(obj)),
            )
            n += 1
    conn.commit()
    return n


def load_organizations(conn: sqlite3.Connection, path: pathlib.Path) -> int:
    cur = conn.cursor()
    n = 0
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            npi = npi_from(obj) or ""
            name = obj.get("name") or ""
            state = first_state(obj) or ""
            cur.execute(
                "INSERT OR REPLACE INTO organizations VALUES (?, ?, ?, ?)",
                (npi, name, state, json.dumps(obj)),
            )
            n += 1
    conn.commit()
    return n


def main() -> int:
    src = pick_src()
    if DB.exists():
        DB.unlink()
    conn = sqlite3.connect(DB)
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE practitioners (
            npi TEXT PRIMARY KEY, family TEXT, given TEXT, state TEXT, raw TEXT
        );
        CREATE TABLE organizations (
            npi TEXT PRIMARY KEY, name TEXT, state TEXT, raw TEXT
        );
        CREATE VIRTUAL TABLE practitioners_fts USING fts5(
            family, given, state, content='practitioners', content_rowid='rowid'
        );
        CREATE VIRTUAL TABLE organizations_fts USING fts5(
            name, state, content='organizations', content_rowid='rowid'
        );
        """
    )

    total_p = 0
    total_o = 0
    for f in sorted(src.glob("*.ndjson")):
        lower = f.name.lower()
        if "practitioner" in lower and "role" not in lower:
            total_p += load_practitioners(conn, f)
        elif "organization" in lower and "affiliation" not in lower:
            total_o += load_organizations(conn, f)

    cur.executescript(
        """
        INSERT INTO practitioners_fts(rowid, family, given, state)
          SELECT rowid, family, given, state FROM practitioners;
        INSERT INTO organizations_fts(rowid, name, state)
          SELECT rowid, name, state FROM organizations;
        """
    )
    conn.commit()
    conn.close()
    print(f"Wrote {DB} — practitioners={total_p:,} organizations={total_o:,}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
