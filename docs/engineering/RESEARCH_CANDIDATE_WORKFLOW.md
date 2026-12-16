# Research candidate workflow

A research-needed candidate is a business requiring verification, not a qualified prospect. Candidate results explain selection intent, evidence available, missing evidence, audit status, permitted provenance, contact channel types, and a next review action. An owner can open the lead and record append-only website research.

The website investigation API is tenant-scoped: `GET/POST /v1/leads/{place_id}/website-investigations`. Records contain one of the supported source/user/corroboration/unknown/not-found/absence/social states, candidate URL, search scope, sources checked, check time, method, rationale and remaining uncertainty. URLs pass the existing public HTTP(S) normalization. Active audits block URL/status updates. Only direct business confirmation may set `absence_confirmed`; missing provider data and limited searches remain unknown/not-found-within-scope. A later verified URL is linked as manual corroboration in qualification input, and qualification history remains append-only.

The Lead detail view displays the investigation form and saved history. Recalculate qualification from the existing qualification panel after recording evidence. Browser-dependent rendering and outreach consent remain outside this workflow.
