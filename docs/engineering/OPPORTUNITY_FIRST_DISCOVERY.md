# Opportunity-first discovery

Phase 3B extends the existing Overture scan and qualification profile. A request may specify one offered service, 1–3 supported business categories, a supported city/country, investigation indicators, preferred contact channels, and a maximum of 20 candidates. The scan records the intent and profile ID, unions the requested Overture taxonomy in a bounded provider query, then qualifies persisted results with the existing service model.

Candidate discovery, investigation and evidence-supported qualification remain distinct. `GET /v1/scans/{id}/opportunity-results` returns separate status/audit counts, provenance, evidence references, missing evidence, next action, website status, contact channel types, and possible-duplicate flags. It does not count research candidates as qualified prospects. Previously persisted leads remain usable if the provider fails.

The current UI exposes the service intent, categories, indicators, channels and candidate review links. Results appear after a completed scan. The implementation uses the existing provider; no paid provider or browser search was introduced. Run `scripts/verify_local.sh` for the integrated regression gate.
