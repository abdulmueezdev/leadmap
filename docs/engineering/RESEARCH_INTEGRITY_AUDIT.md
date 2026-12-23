# Phase 3C research integrity audit

## Findings reproduced

- The Phase 3B investigation endpoint accepted `independently_corroborated` and `absence_confirmed` as caller-selected statuses. A signed-in user could therefore use self-reported URLs and source descriptions to promote a Place association to `verified_official` or declare absence.
- `unknown`, `not_found_within_scope` and social-only research could clear a stronger canonical website. Client timestamps could be backdated or future dated and were used to influence current state.
- Manual investigation history was allowed to satisfy qualification identity. The latest website audit could also be exposed alongside a different current URL.
- The website edit endpoint could replace an existing provider or verified URL without a reason or an append-only replacement record.
- Owner confirmation was conflated with confirmed buying intent in some explanatory UI. Published contact channels do not establish outreach consent.

## Phase 3C controls

- Investigation input now accepts user-attested statuses only. The authenticated actor, method, cited source URLs, rationale, uncertainty and observation time are retained separately from automated audit evidence.
- Only an automated audit that independently establishes the candidate identity can populate `verified_official`. User-submitted candidate links remain `user_supplied`; a user's corroboration or direct business statement remains user-attested.
- Investigation rows are append-only at the database layer. Weak or old observations cannot erase a strong association. Conflict records are retained. Replacing a strong association requires an explicit checkbox or documented rationale and records the prior association and actor.
- Observation times must be timezone-aware, cannot be future-dated beyond a five-minute clock tolerance, and old/replayed observations are history-only. Server `created_at` determines history order.
- A website change clears inspected-at state. Qualification only consumes an audit for the current normalized URL and only grants identity when the Place and audit both retain verified identity. Previous result rows remain history and the changed input digest makes them stale.
- Direct business confirmation remains `user_attested_absence`; it does not become an automated absence or a verified service opportunity.
- Qualification output identifies evidence classes, human assessment authority, and `buying_interest: not_assessed`. User-attested absence cannot yield a positive opportunity by itself.
- `qualification-v2` invalidates cached v1 results so the revised evidence rules are recalculated.

## Evidence and limits

Migration and PostgreSQL/RLS integration checks, including stale domain and audit-history behavior, are required in the final verification run. The Phase 3C deployment has not been production tested. Existing owner-entered assessment remains a user attestation; no independent reviewer labels are present. See the [Phase 3C report](PHASE_3C_REPORT.md) for final gate results.
