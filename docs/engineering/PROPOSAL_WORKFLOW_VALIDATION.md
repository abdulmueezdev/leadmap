# Proposal Workflow Validation

## Synthetic end-to-end workflow

The browser verifier exercised the existing local application with synthetic fixture data:

1. Run fixture discovery and open a synthetic lead.
2. Save it to the prospect pipeline and inspect current research.
3. Select new website development as a user research choice and save it.
4. Create an editable project plan from the selected service template and save it.
5. Create a proposal draft linked to that plan, enter clearly marked synthetic overview text, add a user-entered PKR estimate, preview it and verify the displayed total.
6. Restart the frontend, reload the prospect, select the saved proposal, verify its title and linked content, and open the preview with keyboard activation.
7. Check the workspace at 390 px viewport width for horizontal overflow.

The plan and proposal were synthetic and local. The test made no external contact, export, payment or delivery call. Browser evidence is stored in the sanitized [Phase 4E regression bundle](evidence/phase4e/regression/verification-summary.txt); it contains only synthetic screenshots and normalized API paths.

## Persistence and concurrency

- Fresh-install and previous-revision migrations passed, with no Alembic drift. Existing synthetic legacy rows survived the upgrade.
- API integration verified plan and proposal creation, edits, version increments, append-only proposal revisions, archive/restore, duplicate-to-draft behavior, deletion, and linked-plan deletion while retaining the proposal draft.
- Proposal revisions are immutable to the application role. Every successful proposal edit creates its next revision within the same database transaction.
- Plan and proposal writes use the caller's expected version and return a conflict if another edit has advanced the row. Failed validation/transaction paths leave the previous saved version intact.
- Cross-tenant reads and updates of plans, proposals and history were denied. Pilot expiry tests verified cleanup of plans, proposals and proposal revisions.
- The saved proposal was reloaded after a frontend restart. The synthetic UI confirmed the editor does not remain blank when a saved draft is selected.

## Evidence integrity

- User-authored proposal content rejects the `verified_observations` field. Verified observations are returned separately from current, completed, identity-verified website evidence.
- A changed/stale evidence reference requires review. A reviewed digest must equal the current snapshot or the update is rejected. Historical revisions warn that their evidence may be stale.
- User-entered overview text is labeled unverified in preview. Project templates and deliverables are explicitly framed as possible work.
- Existing website evidence, qualification thresholds and commercial study manifests/predictions were not edited.

## Pricing checks

Pricing uses Python `Decimal` arithmetic and rounds line totals into minor units with `ROUND_HALF_UP`. The preview supports PKR and USD, fixed and hourly line items, optional recurring lines, amount/percentage discounts and taxes, and optional payment milestones. No default price, tax, currency conversion, market rate or client budget is supplied.

Focused tests passed for decimal line math, subtotal, percentage discount, amount tax, recurring totals, empty pricing, PKR/USD currency selection, over-discount rejection, negative values, recurrence compatibility and payment milestone limits. An exact test case produced:

- Fixed estimate: `1000.25 × 1.5 = 150038` minor units.
- Percentage discount: `15004` minor units.
- User-entered amount tax: `10001` minor units.
- One-time total: `145035` minor units.
- Recurring charges were totaled separately.

The browser flow produced one expected HTTP 422 preview while the new pricing line was incomplete, then a successful valid preview and saved quotation. Invalid drafts are not silently normalized into a quote.

## Local pilot boundary

The Phase 4E pilot migration was applied through the guarded local pilot workflow after a no-query authorization/storage preflight. The resulting readiness check passed. The subsequent 10-run Lahore Discover check exercised only local index-backed discovery; it created no commercial plan, proposal or quotation. No commercial accuracy or proposal performance was measured on a real business.

## Acceptance and limits

The final full verifier reported 189 backend tests, 33 frontend tests across 12 files, 19/19 integration scenarios, successful browser checks, the offline review flow, clean migrations and lint, and a successful build. The entry JavaScript remains above the 500 kB advisory at 716.18 kB minified / 201.23 kB gzip.

The historical audit/discovery scheduling failure remains unresolved. One recent full run observed a pending scan beyond the unchanged 10-second start window; the subsequent run passed with three deterministic barrier repetitions. A passing rerun is not proof of a timing fix. See [sanitized timing note](evidence/phase4e/timing-sensitive-regression.json).
