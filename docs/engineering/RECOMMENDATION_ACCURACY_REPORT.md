# Phase 2C commercial recommendation accuracy

The developer self-review covered 180 preselected decisions across nine services and 20 cases. Twelve real businesses contribute 108 decisions. Eight edge fixtures contribute 72. The live labels were frozen before comparison to automated output, using an earlier public HTML diagnostic. Fixture expectations come from literal test content. The review has no independent human adjudication.

| Segment | Decisions | Determinate | Ambiguous | Supported TP | Supported FP | Supported FN | Precision | Recall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Pinned businesses | 108 | 96 | 12 | 0 | 0 | 0 | Undefined | Undefined |
| Edge fixtures | 72 | 72 | 0 | 1 | 0 | 0 | 100% of 1 | 100% of 1 |
| Combined | 180 | 168 | 12 | 1 | 0 | 0 | 100% of 1 | 100% of 1 |

Determinate coverage was 93.3%. All 168 determinate labels agreed. Every emitted decision had supporting finding references, including 10 live emissions and 3 fixture emissions. Live outputs were four metadata improvements and six performance investigations. Timing materiality was ambiguous for all twelve businesses. The live sample supports no precision or recall estimate for material evidence-supported opportunities. Zero observed false positives and false negatives are specific to the determinate rows. The 90% live precision target remains unevaluated.

The fixed decision set included suppressions, healthy websites, missing provider website, uncertain identity, incomplete inspection, existing telephone and digital channels, and rendered questions requiring later investigation. The developer found no confirmed missing-website claim, ranking, revenue or demand claim, or fabricated contact in the reviewed outputs. The single evidence-supported fixture recommendation concerns a missing homepage title. The distinct `minor_improvement` and `requires_verification` labels constrain the other emitted observations.

## Identity

All twelve expected identity determinations agreed with the persisted results. Nine associated websites had corroborating name and local or published-phone signals. Three remained uncertain. The uncertain entries were a related plumbing brand, an abbreviated trade brand with limited corroboration, and a sparse domain. No recommendations were attached to those candidates. The fixture set also covered an exact name, suffix variation, multiple locations, an unrelated branch, redirect destination, secondary contact page, similar unrelated name and provider-only evidence. A deterministic redirect transport test also exercises the redirect handling path.

Per-business reasons, service classifications, evidence IDs, limits and per-service metrics are in the [commercial decisions](evidence/phase2c/commercial-accuracy.json). See the [frozen live labels](cohorts/commercial-review-v1.json) and the [commercial policy](COMMERCIAL_RECOMMENDATION_POLICY.md).
