# Schema reference — FHIR R4 / NDH IG

The NPD publishes FHIR R4 resources, profiled per the HL7 **National
Directory of Healthcare Providers & Services (NDH)** Implementation Guide
(built on US Core 6.1.0). Each line in an NDJSON file is one complete
resource. This document captures the fields a prototype actually needs.

## Common patterns

- **Identifiers.** Every resource has `identifier[]`; NPIs live at:
  ```
  identifier[*].system == "http://hl7.org/fhir/sid/us-npi"
  identifier[*].value  == "<10-digit NPI>"
  ```
- **Cross-references.** Resources link to each other via
  `Reference` objects: `{"reference": "Practitioner/abc123"}`.
- **Coded values.** Specialties, qualifications, service types, and
  languages all use `CodeableConcept` ->
  `coding[].{system, code, display}`. The NDH profiles NUCC taxonomy for
  specialty codes and SNOMED / HL7 code systems for service types.
- **Active flag.** Retired providers are marked `active: false` but are
  still present in the file. Always filter on `active` in user-facing
  views.
- **Address shape.** US Core `Address`:
  ```
  { "use": "work", "line": ["..."], "city": "...",
    "state": "NY", "postalCode": "10001", "country": "US" }
  ```

## Practitioner

An individual clinician. Usually the largest file (~2M+ rows at full scale).

| Path | Meaning | Typical cardinality |
| --- | --- | --- |
| `id` | opaque resource id | 1..1 |
| `identifier[]` | NPI(s), state licenses, DEA | 1..* |
| `active` | boolean | 1..1 |
| `name[0].family` | surname | 1..1 |
| `name[0].given[]` | given name(s) | 1..* |
| `name[0].prefix[]` | honorific (Dr., etc.) | 0..* |
| `name[0].suffix[]` | MD, DO, NP, ... | 0..* |
| `telecom[]` | phone/email/fax | 0..* |
| `address[]` | practice addresses | 0..* |
| `gender` | administrative-gender | 0..1 |
| `qualification[]` | degrees, licenses, board certs | 0..* |
| `communication[]` | languages spoken | 0..* |

**Important caveat:** `Practitioner.address` is the _individual's_ work
address; the _practice locations_ where they actually see patients live on
`PractitionerRole` + `Location`. Don't conflate them.

## PractitionerRole

The most analytically rich resource — it's the join between Practitioner,
Organization, Location, and HealthcareService. One practitioner working in
three clinics for two organizations produces six PractitionerRole rows.

| Path | Meaning |
| --- | --- |
| `practitioner` | ref to Practitioner |
| `organization` | ref to Organization |
| `location[]` | refs to Location |
| `healthcareService[]` | refs to HealthcareService |
| `code[]` | role codes (e.g., "attending") |
| `specialty[]` | NUCC specialty codes |
| `period.start / period.end` | effective dates |
| `active` | boolean |
| `telecom[]` | contact at this role |
| `availableTime[]` | hours of operation |
| `network[]` | (NDH extension) payer networks |

## Organization

Hospitals, group practices, health systems, payers.

| Path | Meaning |
| --- | --- |
| `identifier[]` | NPI, tax ID, CCN (Medicare Certification Number) |
| `name` | legal name |
| `alias[]` | DBAs / former names |
| `type[]` | facility type (e.g., hospital, clinic) |
| `partOf` | parent org (for systems) |
| `contact[]` | named points of contact |
| `address[]` | legal & mailing addresses |
| `telecom[]` | phone/fax/URL |

## OrganizationAffiliation

Captures org-to-org relationships: a physician group affiliated with a
hospital, a payer network containing providers, etc.

| Path | Meaning |
| --- | --- |
| `organization` | ref (the affiliate) |
| `participatingOrganization` | ref (the partner) |
| `network[]` | refs to Network/Organization |
| `code[]` | nature of affiliation |
| `specialty[]` | scope of affiliation |
| `location[]` | where the affiliation operates |
| `healthcareService[]` | services offered under it |
| `endpoint[]` | technical connectivity |

## Location

A physical place.

| Path | Meaning |
| --- | --- |
| `name` | display name |
| `address` | single address (not an array) |
| `position.latitude / .longitude` | geocode |
| `managingOrganization` | ref to Organization |
| `type[]` | SNOMED facility type |
| `telecom[]` | phone/fax/URL |
| `hoursOfOperation[]` | when open |

## HealthcareService

A clinical service offered at a location (cardiology clinic, telehealth
visit, urgent care triage line).

| Path | Meaning |
| --- | --- |
| `providedBy` | ref to Organization |
| `location[]` | refs to Location |
| `category[]` | SNOMED service category |
| `type[]` | SNOMED service type |
| `specialty[]` | NUCC specialty |
| `telecom[]` | contact |
| `appointmentRequired` | boolean |

## Endpoint

Technical connectivity — Direct addresses, FHIR base URLs, X12/HL7v2
channels. Important for HIE integrations but rarely user-facing.

| Path | Meaning |
| --- | --- |
| `connectionType` | FHIR Rest, HL7 v2, Direct Project, ... |
| `payloadType[]` | what flows through |
| `payloadMimeType[]` | `application/fhir+json`, etc. |
| `address` | the actual URL/address |

## Network (profiled Organization)

A payer's in-network provider group. Referenced from OrganizationAffiliation
and PractitionerRole.

## InsurancePlan

A specific product/plan offered by a payer, including the networks and
coverage benefits. Rarely present in the initial beta releases but called
out by the NDH IG.

## Denormalization cheat sheet

For a "find me in-network cardiologists in Queens" query you need at minimum:

```
PractitionerRole
  .practitioner   -> Practitioner   (name, NPI)
  .location[]     -> Location       (address, geo)
  .organization   -> Organization   (group name)
  .specialty[]                       (== cardiology code)
  .network[]      -> Organization   (== plan's network ref)
```

The prototype in `prototype/app.py` pre-joins these into a sqlite index for
fast lookup; see `scripts/build_index.py`.
