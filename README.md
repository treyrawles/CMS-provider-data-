# CMS National Provider Directory — analysis & prototype

This repo is a workbench for understanding the **CMS National Provider
Directory** (NPD) at [`directory.cms.gov`](https://directory.cms.gov/) and
for building prototypes on top of it. It is designed to be opened directly
by Claude on the web — every file here is meant to be readable without
running anything.

## TL;DR — what is directory.cms.gov?

In late 2025 CMS launched the beta of a **National Provider Directory**: a
single authoritative source for "who is a real Medicare-accepting clinician,
where do they practice, and how do you reach them." It is a FHIR R4-based
system aligned with the HL7 NDH Implementation Guide, and it publishes its
contents as **bulk NDJSON files compressed with zstd**, one file per FHIR
resource type (Practitioner, PractitionerRole, Organization, Location,
HealthcareService, Endpoint, Network, InsurancePlan,
OrganizationAffiliation). The files are multi-GB — not a spreadsheet job.

This matters because US healthcare has lived for decades with fragmented,
often-wrong provider directories maintained independently by every payer.
Phantom networks, stale addresses, dead phone numbers, wrong specialties —
the "ghost network" problem. A single public source of truth, refreshed
regularly and published as open bulk FHIR, is the foundation a lot of the
rest of interoperability has been waiting on.

## Repo layout

```
README.md                     you are here — orientation for humans and Claude
docs/
  data-sources.md             every URL the pipeline touches, and why
  schema.md                   FHIR R4 resource reference tailored to NPD
essay/
  outline.md                  draft structure for the essay
scripts/
  fetch.sh                    bulk download (you run this locally)
  decompress.sh               zstd -> plain NDJSON
  sample.py                   write first N rows of each resource to samples/
  analyze.py                  streaming schema + stats + quality report
  build_index.py              sqlite FTS index for the prototype
prototype/
  app.py                      FastAPI: typeahead search + denormalized lookup
samples/
  *.sample.ndjson             tiny handcrafted FHIR R4 samples (checked in)
analysis/
  output/                     produced by `make analyze` (gitignored)
Makefile                      the one-command interface
requirements.txt              python deps
```

## Quick start

```sh
# 1. install deps
make install

# 2. grab the current bulk release — get the URL from directory.cms.gov first
CMS_NPD_BASE="https://directory.cms.gov/downloads/<release>" make fetch
make decompress

# 3. build indexes + reports
make sample      # writes samples/*.sample.ndjson
make analyze     # writes analysis/output/summary.md
make index       # writes npd.sqlite

# 4. run the prototype at http://127.0.0.1:8000
make prototype
```

Every step works on the checked-in `samples/` even without a download, so
you can verify the pipeline end-to-end with zero network.

## Handoff to Claude on the web

If you want to point Claude.ai (web) at this repository to reason about the
data, the best single URL is the GitHub tree root. From there the useful
files, in rough reading order, are:

1. `README.md` — you're reading it
2. `docs/data-sources.md` — what the CMS directory _is_, where it fits
3. `docs/schema.md` — the fields that actually matter per resource
4. `samples/*.sample.ndjson` — 8–10 real-shape rows per resource
5. `analysis/output/summary.md` — auto-generated stats (regenerate after
   downloading the full release)
6. `essay/outline.md` — the essay scaffold to write against
7. `prototype/app.py` — what a tiny consumer looks like
8. `scripts/analyze.py`, `scripts/build_index.py` — the actual reading
   patterns (streaming NDJSON, FTS5 index, denormalized joins)

If you have run the full pipeline locally and committed the stats output,
Claude on the web can also read `analysis/output/*.stats.json` for the
real numeric distributions.

## What's worth building on top of this

A shortlist; `essay/outline.md` has the full treatment.

- **A ghost-network auditor.** Plans publish their directories via the
  Provider Directory API mandated by the 2020 CMS rule. Diff those against
  the NPD and you have a measurable quality signal per plan.
- **A geospatial accessibility map.** Join `Location.position` +
  `PractitionerRole.specialty` and you can answer "how many in-network
  pediatric endocrinologists within 30 miles of ZIP X?" — a question no
  single payer can answer honestly today.
- **Language-matched care search.** `Practitioner.communication[]` carries
  BCP-47 codes. Filtering on it plus location produces a genuinely useful
  patient tool, especially in immigrant-heavy markets.
- **A FHIR-native LLM tool.** The NDJSON shape is exactly what an agent
  wants: one resource per line, stable URLs, predictable refs. A MCP server
  that exposes the NPD as tools (`find_practitioner`, `roles_for`,
  `nearby`) lets any Claude conversation ground answers in current data.
- **Directory quality research.** Turnover by specialty, by state, by
  organization type; inactive-row rates; address-invalidation rates across
  refreshes. The refresh cadence + snapshot history make this a rare open
  longitudinal dataset about US clinical supply.
