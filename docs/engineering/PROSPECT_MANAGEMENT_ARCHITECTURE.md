# Prospect Management Architecture

## Data ownership

`Place` remains the canonical tenant-owned business identity. A `Prospect` is a separate per-tenant workspace record with a composite tenant/place reference and a unique `(user_id, place_id)` constraint. Saving an existing lead is idempotent; it does not clone the business.

`Prospect` stores the user-selected priority, service interests, pipeline stage, next action, follow-up time, archive source stage and optimistic version. It stores no qualification score or inferred sales state. `ProspectActivity` stores append-only user actions and notes with `actor_kind=user`; payloads state that those entries are user-entered and not independent evidence.

Both records carry `regional_pilot_id`. The existing pilot expiry/shutdown cleanup deletes pilot-tagged prospect metadata, notes and activity with the rest of the tenant copy. Suppression remains a separate user-controlled safeguard; a temporary Phase 4D test suppression is deleted after its check. Audit rows created for suppression inherit the business record’s pilot ID.

## API and controls

The router in `backend/app/api/v1/prospects.py` exposes:

- `GET /v1/prospects` for search, filters, pagination and archive visibility.
- `POST /v1/prospects/from-place/{place_id}` for idempotent save.
- `GET /v1/prospects/{id}` and `/by-place/{place_id}` for workspace detail.
- `PATCH /v1/prospects/{id}` for priority, service interests, next action and timezone-aware follow-up.
- `POST /v1/prospects/{id}/stage` for explicit allowed stage transitions.
- `POST /v1/prospects/{id}/notes`, `/archive`, `/restore`, and `DELETE /v1/prospects/{id}`.
- `GET /v1/prospects/dashboard` for current tenant-scoped counts, follow-ups, activity and currently supported evidence-qualified count.

Every list/detail/mutation is scoped to the authenticated user and canonical `Place`, honors pilot access and source rights, and excludes suppressed records. Composite keys, forced RLS, constrained enums/checks and transactional writes protect tenant boundaries. Stage updates require the current version and only follow the explicit graph in the API. Reaching `contacted` requires the preceding user-recorded `contact_planned` action; no stage is inferred from research or qualification.

Qualification status is surfaced from existing qualification evidence and recalculated against its input digest where the dashboard counts evidence-qualified opportunities. User notes and stages are never fed back as independent commercial evidence. The nine service catalog entries and Phase 4C ranking are unchanged.

## Frontend

`/prospects` provides list and Kanban views with the same stage controls, filters, search, counts and archived toggle. Select menus provide a keyboard alternative to drag-and-drop. Mutations use optimistic display only where appropriate, restore the previous state on failure and show a useful error. Lead detail shows the prospect editor alongside existing research and qualification evidence.

The dashboard links stage counts and due follow-ups to filtered prospect views; it shows truthful empty states and no forecasts, revenue or conversion metrics. Website provider information, observed evidence and user entries remain visibly distinct; provider website identity remains uncertain until supported by existing evidence.

## Migration and verification

Additive Alembic revision `aa21b847c30d` follows `d9734f2b0a65`. It creates the two prospect tables, tenant references, checks, indexes, RLS policies and scoped cleanup grants. It does not rewrite the Phase 3I study or qualification thresholds. Fresh migration and upgrade from the previous supported revision passed the full verifier.
