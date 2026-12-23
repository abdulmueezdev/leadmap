# Phase 3H — Validation Protocol and Observations

## Scope

This protocol tested one real user-facing workflow against the already active,
authorized local Lahore Overture index. It used disposable local authentication
and two tenant identities. It did not ingest, refresh, export, or expose the
index. The only business-level data was handled transiently by the running
application and browser. The committed evidence contains aggregate counts and
sanitized measurements only.

## Run sequence

1. Confirm the Phase 3H branch starts at the verified Phase 3G checkpoint.
2. Refresh the isolated storage attestation and run `refresh` without
   `--execute`, which is the complete no-query authorization preflight.
3. Check the active index release, schema and record count; do not re-ingest.
4. Launch the existing frontend and pilot PostgreSQL/Redis services. The focused
   runner starts/restarts the actual API and worker, launches headless Chrome,
   signs into disposable local auth, and uses the Discover page.
5. Select the service hypothesis `new_website_development`, supported location
   Lahore, target category restaurants and 20 results; verify live mode,
   completion, persisted API readback, and 20 visible lead links.
6. Repeat five times with a fresh API, worker and browser process, then five
   times with warm API/worker/browser processes. Record API submission, queue,
   worker, browser rendering, end-to-end visibility and authenticated readback
   times separately.
7. Open a lead detail, inspect website intelligence and attribution, request the
   allowed website investigation, and inspect qualification without creating
   human-review labels.
8. Restart API/worker and reload the persisted scan in the browser. Exercise
   ownership, cross-tenant reads, tenant-specific suppression, replenishment,
   cancellation and queue drain.
9. Remove disposable test-owned records, then verify zero test rows and that
   all 1,995 index rows remain active.

The exact sanitized observations are in
[live_validation.json](evidence/phase3h/live_validation.json). No screenshot was
written. The browser and application logs were kept in a private temporary
runtime and are not part of the repository.

## Acceptance rules

- Each of ten UI runs must be a live scan against `overture_places`, return 20
  eligible results, persist them, display them, retain source release/license/
  attribution, and finish within 10 seconds from the Discover submit action.
- API submission, queue delay, worker execution, render-after-navigation, and
  authenticated readback are reported separately. Direct database or service
  timing does not substitute for end-to-end UI timing.
- A website candidate remains uncertain absent corroboration. A failed DNS
  lookup cannot establish that a site is absent or that the business has a need.
- Lead and scan reads must be tenant-bound; suppression must affect only its
  owner; cancellation must stop work and drain active/reserved queue entries.
- The enrollment manifest and prediction manifest must be immutable and frozen
  before independent assessment, as required by existing Phase 3F controls.

## Measured observations

- Ten scans completed with 20 persisted and displayed leads each. Request-to-20
  visible medians were 1,863 ms (fresh) and 1,800 ms (warm), with every run under
  10 seconds.
- API submission, worker queue delay, worker execution, browser rendering, and
  post-completion authenticated readback timings are preserved as five-value
  arrays in the sanitized JSON evidence.
- On restart recovery, the completed scan and 20 results remained readable
  through the API and browser reload.
- The lead detail showed the provider attribution and that the website
  association was still a candidate. The permitted audit attempt ended in
  `dns_failure`; it fetched no website content.
- Qualification returned `research_needed`; buying interest remained
  unassessed. No independent labels, qualified opportunities, or commercial
  accuracy figures were generated.
- One tenant's suppression caused that tenant's result set to replenish to 20;
  another tenant retained independent access. Cross-tenant lead and scan reads
  returned HTTP 404.
- Active worker cancellation ended with zero partial results and zero queued or
  active worker tasks.

The persisted-write timing is represented by an authenticated read after task
completion, not by a separately instrumented database commit timestamp. The API
and worker were restarted; PostgreSQL and Redis remained running. Prior Phase 3G
evidence covers a PostgreSQL restart for the regional index. Live authorization
expiry and revocation were not induced by editing the private pilot authorization;
they remain covered by regression tests and must not be interpreted as a live
authorization-clock test in Phase 3H.

## Aggregate frame for owner review

The active index has 1,995 records. Restaurants are the largest category with
841; 241 have website fields and 600 have unknown website status, while 730 have
phone fields. Across the index, 682 website fields and 1,772 phone fields have
field-level provenance; 1,313 website statuses are unknown. Every operating
status is unknown. The source schema does not collect email or establish consent
from a public channel.

Recommended hypothesis for review: `new_website_development` targeting
restaurants. Before selecting records, ask the owner to approve (a) that service
and target category, (b) representative sample strata across website status/
confidence and phone presence, and (c) challenge cases that oversample uncertain
website association and sparse provider data. The proposed cohort sizes are
approximately 30 representative and 15–20 challenge records. Reviewers should
first determine whether a candidate is current and eligible, then assess
independent evidence. Do not treat provider unknowns as business deficiencies.
Only after the frame is approved should authorized reviewers select the cohort,
freeze immutable enrollment and prediction manifests, collect independent
labels, and run separate conditional recall, end-to-end qualification recall,
abstention, and positive-reference coverage analyses.

No cohort selection, owner labels, scoring, CRM action, outreach, or purchase
intent assessment took place in Phase 3H.
