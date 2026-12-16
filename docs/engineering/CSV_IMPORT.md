# User-Authorized CSV Import

## Workflow

1. Download the eight-column template: business name, website, phone, address, city, country, category and source information.
2. Upload a UTF-8 CSV and map source columns to supported fields.
3. Review the preview, valid count, invalid rows, duplicate rows and error reasons.
4. Confirm that the user has permission to retain, analyze and export the submitted data.
5. The API creates an import job and provider-independent scan, then queues the same worker used for discovery.
6. Poll progress or cancel. On completion, leads appear in that scan and follow the same tenant, policy, enrichment, scoring and export checks.

The frontend preserves the existing design and shows the import's status and row counts. The template endpoint is `GET /v1/imports/template.csv`; upload/preview is `POST /v1/imports/preview`; confirmation, polling and cancellation use `/v1/imports/{import_id}` routes. All routes require a valid user token.

## Validation and limits

- Maximum upload size: 2 MB.
- Maximum rows: 500.
- Maximum columns: 32.
- Business name and source information are required.
- Invalid rows are reported by CSV row number with safe error codes.
- Repeated rows within the file are reported during preview. Cross-import identity uses a stable hash of normalized business name, address, city, country and category, scoped by tenant and `user_import` provider.
- Repeat imports reuse provider-qualified IDs and add a new scan membership rather than another provider record.
- Preview payloads expire after one hour. Imported/cancelled/expired row payloads are erased; job progress and status remain.
- Jobs and imported records are tenant-scoped with forced PostgreSQL RLS.

The user must provide a source declaration and permission attestation. Recognizable Google/GMB, Yelp and HERE labels are rejected; this does not independently verify the origin or legal rights of arbitrary files. Do not relabel restricted provider content as user-owned data. If permission or origin is uncertain, do not upload it.

Imported values are marked user-supplied and unverified. Missing fields remain unknown. Only supplied public-business website URLs enter the existing bounded website inspector; the system does not guess email addresses or send messages. CSV output escapes formula-like values even when leading whitespace precedes a formula character.

## Verification

The local PostgreSQL/Redis/Celery integration covered template retrieval, valid/invalid preview rows, within-file duplicates, missing-name validation, denied permission, cross-tenant job read, valid import, repeated import, scan memberships, restricted Google-derived source labeling, and export policy. The browser workflow also uploaded a CSV, mapped columns, reviewed the preview, confirmed permission and observed completion. See [`evidence/phase1c`](evidence/phase1c/).
