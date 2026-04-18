# Essay outline — "What directory.cms.gov is, why it matters, what I built"

A scaffold for the finished piece. Claude on the web can expand each
bullet into prose; the numbers and code snippets you want to cite are all
in-repo.

## Opening — the broken status quo

- Every US health plan publishes its own provider directory. They
  disagree. Studies routinely find 30-50% of entries contain errors:
  wrong address, wrong phone, wrong specialty, doctor no longer
  practicing, doctor not actually in-network.
- Consequences: surprise bills, denied care, wasted phone calls, and a
  measurable patient-safety cost. "Ghost networks" are regulated against
  but still common.
- The root problem is that there is no single, public, authoritative
  source of "who is a real clinician, where, and how do you reach them."

## What CMS actually shipped

- `directory.cms.gov` — beta 2025, aligned with HL7 NDH IG (FHIR R4 +
  US Core 6.1.0).
- Bulk NDJSON output, zstd-compressed, one file per FHIR resource type:
  Practitioner, PractitionerRole, Organization, OrganizationAffiliation,
  Location, HealthcareService, Endpoint, Network, InsurancePlan.
- Three-phase rollout: interim MA data → dual-option CY2027 →
  full FHIR-API-backed NPD.
- Contrast with the existing ecosystem: NPPES (identifiers only), the
  Provider Data Catalog (Medicare-enrolled clinicians as CSV), plan-by-
  plan Provider Directory APIs mandated by the 2020 rule. NPD is the
  connective tissue.

## The data, in detail

_(cite `docs/schema.md` and `analysis/output/summary.md`)_

- Resource-by-resource tour of what's actually in each NDJSON file.
- The critical join: PractitionerRole is the fact table; Practitioner,
  Organization, Location, HealthcareService are dimensions.
- Identifier systems: NPI (`http://hl7.org/fhir/sid/us-npi`), state
  license, CCN, tax ID.
- Coded vocabularies: NUCC for specialties, SNOMED CT for service type
  and facility type, BCP-47 for language.
- Quirks: `active: false` rows are retained in every file; `address` is
  a list on Practitioner/Organization but a single object on Location;
  `position.{lat,long}` is sparse in the beta; some US territories use
  non-standard state codes.

## What can be built off of it

1. **Ghost-network auditor.** Crawl payer Provider Directory APIs, diff
   against NPD, surface per-plan accuracy scores. First public dataset
   that makes this possible at scale.
2. **Geospatial access tool.** Specialty + language + network +
   geography → "closest in-network Korean-speaking endocrinologist."
3. **Longitudinal supply research.** Each release is a snapshot; stacked
   snapshots measure clinician churn, geographic mobility, retirement
   waves, new-grad placement.
4. **Agent-ready directory.** FHIR NDJSON is a perfect shape for LLM
   tools. An MCP server over the NPD lets any assistant ground its
   answers in current directory data.
5. **Interoperability hub bootstrap.** `Endpoint` resources carry the
   technical connectivity (FHIR base URLs, Direct addresses). A public
   NPD means any new HIE onboarding can self-serve.
6. **Trust tooling.** A changelog of who got added/removed across
   releases is a fraud signal; a sudden specialty change on a
   Practitioner is a data-quality signal; mismatch between
   Practitioner.address and PractitionerRole.location.address suggests
   stale information.

## What I built

_(swap in your actual scope)_

- Full fetch/decompress pipeline (`scripts/fetch.sh`,
  `scripts/decompress.sh`) — handles the zstd-compressed manifest.
- Streaming schema/stats/quality report (`scripts/analyze.py`) — never
  loads full files into memory, so it runs on a laptop.
- SQLite FTS5 denormalized search index (`scripts/build_index.py`) —
  practitioners + organizations in one searchable table, ~seconds to
  build from the sample.
- FastAPI prototype (`prototype/app.py`) — minimal HTML typeahead +
  `/api/provider/{id}` endpoint that denormalizes on the fly across
  Practitioner + PractitionerRole + Organization + Location.
- Schema/source docs (`docs/`) written against the actual FHIR R4 +
  NDH profiles.

Design choices worth naming:

- NDJSON-in, NDJSON-out. Every stage is line-at-a-time; no stage holds
  more than one resource in memory at once.
- Samples-in-repo. The pipeline works end-to-end without any download,
  which is what lets Claude on the web reason about it without live
  network access.
- SQLite over anything heavier. For 2M practitioners, FTS5 fits on a
  laptop, and it's the lowest-overhead way to ship a reproducible index.

## Limits and caveats

- The beta dataset is incomplete — MA-first, growing through 2026.
- Coverage of `Endpoint`, `InsurancePlan`, and `Network` is sparse
  early; don't build products that rely on them yet.
- NDH is still evolving; expect field additions between releases.
- Geocodes (`Location.position`) are not guaranteed — many rows lack
  them in the beta, so any mapping product needs a geocoder fallback.
- Names, languages, and addresses come from self-reported provider data
  ultimately sourced upstream — the NPD is canonical about _identity_,
  not necessarily _correctness_.

## Where this goes

- Short term: NPD as the public ledger that every payer directory is
  compared against.
- Medium term: agent tooling that lets patients (or patient-advocate
  AIs) answer their own "who can I see" questions without a call center.
- Long term: NPD becomes the anchor for an open US healthcare graph —
  payers, networks, providers, services, endpoints — where the public
  spine is visible and everyone else extends it.
