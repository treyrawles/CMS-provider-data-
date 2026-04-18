# Data sources

CMS publishes provider information across several complementary systems. This
repo focuses on the **National Provider Directory** at `directory.cms.gov`,
but the ecosystem around it matters for anyone building on top of the data.

## 1. National Provider Directory (NPD) — `directory.cms.gov`

The primary target of this repo.

- Beta launched in late 2025 and continues to grow through 2026. The first
  phase shipped Medicare Advantage (MA) provider data as an interim tool
  during open enrollment; Phase 2 (CY2027) expands beyond MA; Phase 3 is a
  full FHIR-based API.
- Public-use files are **NDJSON compressed with zstd** (one resource per
  line, one file per resource type). The site warns that the files are too
  large for spreadsheet tools — expect multi-GB downloads for the largest
  resources (Practitioner, PractitionerRole, Location).
- Each release contains a bundle keyed by date. The file list is stable
  across releases even if counts change:
  - `Practitioner.ndjson.zst`
  - `PractitionerRole.ndjson.zst`
  - `Organization.ndjson.zst`
  - `OrganizationAffiliation.ndjson.zst`
  - `Location.ndjson.zst`
  - `HealthcareService.ndjson.zst`
  - `Endpoint.ndjson.zst`
  - `Network.ndjson.zst` _(Organization profile)_
  - `InsurancePlan.ndjson.zst`
- Data structure follows **FHIR R4** and is closely aligned with the HL7
  **National Directory of Healthcare Providers & Services (NDH)** IG, which
  in turn builds on **US Core 6.1.0**. See `docs/schema.md` for field-level
  details.

### Downloading

The download URLs change per release — do not hardcode them. Either:

1. Open `https://directory.cms.gov/` in a browser, copy a download link,
   and set its parent as `CMS_NPD_BASE`:
   ```sh
   CMS_NPD_BASE="https://directory.cms.gov/downloads/<release>" make fetch
   ```
2. Or use a bulk-data manifest if the portal exposes one:
   ```sh
   CMS_NPD_MANIFEST="https://directory.cms.gov/downloads/<release>/manifest.json" make fetch
   ```

`make decompress` then produces plain NDJSON under `data/decompressed/`.

## 2. Provider Data Catalog — `data.cms.gov/provider-data`

This is the older, complementary source — it is _not_ what the NPD replaces.
Relevant datasets:

- **Doctors and clinicians — National Downloadable File** (`mj5m-pzi6`):
  CSV of every Medicare-enrolled clinician with NPI, specialty, group
  practice, hospital affiliations, and a mailing address. Roughly 1M+ rows.
- **Hospital general information**, **Nursing home compare**, **Home health
  compare**, etc. — quality metrics by facility.
- **Measure dates** / **Data updates** — metadata about refresh cadence.

The catalog is DKAN-backed and exposes:

- Human search at `data.cms.gov/provider-data/search`
- Dataset landing pages at `data.cms.gov/provider-data/dataset/<id>`
- JSON metadata via `metastore/schemas/dataset/items` (DKAN metastore)
- Direct CSV downloads linked from every dataset page

## 3. NPPES NPI Registry — `npiregistry.cms.hhs.gov`

The canonical source of NPIs themselves. Not in scope for this repo, but
worth knowing: every Practitioner / Organization in the NPD carries an NPI,
and NPPES is the authoritative identifier system:

```
system: http://hl7.org/fhir/sid/us-npi
value : <10-digit NPI>
```

## 4. Related bulk-FHIR endpoints

- **BCDA** (`bcda.cms.gov`) — claims data for Shared Savings Program ACOs
- **DPC** (`dpc.cms.gov`) — claims-at-point-of-care for fee-for-service
- **AB2D** (`ab2d.cms.gov`) — Part D sponsors

All three speak the same Bulk Data Access spec the NPD uses, so any code
you write against NPD NDJSON ports directly.

## Release cadence

The CMS announcement commits to _at least_ quarterly refreshes during the
beta and targets monthly during Phase 2. Treat every download as a
point-in-time snapshot — record the release date and the manifest hash.
