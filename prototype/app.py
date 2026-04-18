"""Tiny CMS National Provider Directory prototype.

Serves three things:
  GET /                 — a minimal HTML search page
  GET /api/search       — JSON search over practitioners + organizations
  GET /api/provider/{id}— denormalized provider view (practitioner + roles
                          + locations + organizations)

Run with:
    make index     # build npd.sqlite from NDJSON
    make prototype # uvicorn on :8000
"""

from __future__ import annotations

import json
import pathlib
import sqlite3
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse

DB_PATH = pathlib.Path("npd.sqlite")


def conn() -> sqlite3.Connection:
    if not DB_PATH.exists():
        raise HTTPException(
            status_code=503,
            detail="npd.sqlite missing — run `make index` first",
        )
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    return c


def load_json_lines(path: pathlib.Path) -> list[dict]:
    if not path.exists():
        return []
    out = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def pick_ndjson(resource: str) -> pathlib.Path:
    """Prefer decompressed bulk file, fall back to committed sample."""
    for base in ("data/decompressed", "samples"):
        p = pathlib.Path(base) / f"{resource}.ndjson"
        if p.exists():
            return p
        p = pathlib.Path(base) / f"{resource}.sample.ndjson"
        if p.exists():
            return p
    return pathlib.Path("samples") / f"{resource}.sample.ndjson"


app = FastAPI(title="CMS NPD prototype", version="0.1.0")


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return """<!doctype html>
<html><head><meta charset=utf-8><title>NPD prototype</title>
<style>
  body{font:15px/1.5 system-ui;margin:40px auto;max-width:780px;color:#222}
  input{font:inherit;padding:8px 10px;width:100%;box-sizing:border-box}
  .hit{border-top:1px solid #eee;padding:12px 0}
  .tag{display:inline-block;background:#eef;color:#225;padding:1px 6px;border-radius:3px;font-size:12px;margin-right:4px}
  h1{font-size:20px;margin-bottom:4px} .muted{color:#888;font-size:13px}
  a{color:#06c;text-decoration:none} a:hover{text-decoration:underline}
</style></head><body>
<h1>CMS National Provider Directory — prototype</h1>
<p class=muted>Typeahead search over denormalized Practitioners + Organizations.</p>
<input id=q placeholder="search name, org, or NPI…" autofocus>
<div id=out></div>
<script>
const q=document.getElementById('q'),out=document.getElementById('out');
let t;q.oninput=()=>{clearTimeout(t);t=setTimeout(run,120)};
async function run(){
  const v=q.value.trim();if(!v){out.innerHTML='';return}
  const r=await fetch('/api/search?q='+encodeURIComponent(v));
  const j=await r.json();
  out.innerHTML=j.hits.map(h=>`
    <div class=hit>
      <div><strong>${h.label}</strong> <span class=muted>${h.kind}</span></div>
      <div class=muted>${h.state||''} · NPI ${h.npi||'n/a'}</div>
      <div>${(h.specialties||[]).map(s=>`<span class=tag>${s}</span>`).join('')}</div>
      <div><a href="/api/provider/${h.id}">full record</a></div>
    </div>`).join('')||'<p class=muted>no results</p>';
}
</script></body></html>"""


@app.get("/api/search")
def search(q: str = Query(min_length=1), limit: int = 20) -> dict:
    # FTS5 MATCH syntax: tokenize on whitespace, wrap each token with prefix *
    terms = " ".join(f"{t}*" for t in q.replace(":", " ").split() if t)
    c = conn()
    hits: list[dict[str, Any]] = []

    for row in c.execute(
        """
        SELECT p.npi, p.family, p.given, p.state, p.raw
        FROM practitioners_fts f
        JOIN practitioners p ON p.rowid = f.rowid
        WHERE practitioners_fts MATCH ?
        LIMIT ?
        """,
        (terms, limit),
    ):
        specs = _role_specialties_for(c, row["raw"])
        hits.append({
            "kind": "practitioner",
            "id": json.loads(row["raw"]).get("id"),
            "label": f"{row['given']} {row['family']}".strip(),
            "npi": row["npi"],
            "state": row["state"],
            "specialties": specs,
        })

    for row in c.execute(
        """
        SELECT o.npi, o.name, o.state, o.raw
        FROM organizations_fts f
        JOIN organizations o ON o.rowid = f.rowid
        WHERE organizations_fts MATCH ?
        LIMIT ?
        """,
        (terms, limit),
    ):
        hits.append({
            "kind": "organization",
            "id": json.loads(row["raw"]).get("id"),
            "label": row["name"],
            "npi": row["npi"],
            "state": row["state"],
            "specialties": [],
        })

    return {"q": q, "hits": hits}


def _role_specialties_for(c: sqlite3.Connection, practitioner_raw: str) -> list[str]:
    obj = json.loads(practitioner_raw)
    pid = obj.get("id")
    if not pid:
        return []
    roles = load_json_lines(pick_ndjson("PractitionerRole"))
    out: list[str] = []
    for r in roles:
        ref = (r.get("practitioner") or {}).get("reference", "")
        if ref.endswith(f"/{pid}"):
            for s in r.get("specialty") or []:
                for coding in s.get("coding") or []:
                    if coding.get("display"):
                        out.append(coding["display"])
    return list(dict.fromkeys(out))


@app.get("/api/provider/{pid}")
def provider(pid: str) -> JSONResponse:
    practitioners = load_json_lines(pick_ndjson("Practitioner"))
    pract = next((p for p in practitioners if p.get("id") == pid), None)
    if not pract:
        raise HTTPException(404, f"unknown practitioner {pid}")

    roles = load_json_lines(pick_ndjson("PractitionerRole"))
    organizations = {o["id"]: o for o in load_json_lines(pick_ndjson("Organization"))}
    locations = {l["id"]: l for l in load_json_lines(pick_ndjson("Location"))}

    ref_id = lambda ref: (ref or {}).get("reference", "").split("/")[-1]
    denorm_roles = []
    for r in roles:
        if ref_id(r.get("practitioner")) != pid:
            continue
        denorm_roles.append({
            "role": r,
            "organization": organizations.get(ref_id(r.get("organization"))),
            "locations": [locations.get(ref_id(l)) for l in (r.get("location") or [])],
        })

    return JSONResponse({
        "practitioner": pract,
        "roles": denorm_roles,
    })
