-- Deterministic, synthetic rows for the disposable pre-Phase-1B upgrade check.
INSERT INTO users (id, email)
VALUES ('10000000-0000-4000-8000-000000000001', 'legacy-upgrade@example.com');

INSERT INTO rule_sets (id, user_id, name, niche, is_default)
VALUES ('10000000-0000-4000-8000-000000000002', '10000000-0000-4000-8000-000000000001', 'Legacy fixture rules', 'dentists', TRUE);

INSERT INTO rules (id, rule_set_id, name, type, field, operator, value, weight, is_enabled)
VALUES ('10000000-0000-4000-8000-000000000003', '10000000-0000-4000-8000-000000000002', 'Legacy no website', 'boolean', 'website', 'is_null', NULL, 10, TRUE);

INSERT INTO search_sessions (id, user_id, rule_set_id, status, query, city, places_fetched, places_enriched, places_scored)
VALUES ('10000000-0000-4000-8000-000000000004', '10000000-0000-4000-8000-000000000001', '10000000-0000-4000-8000-000000000002', 'running', 'legacy fixture', 'Austin', 1, 1, 1);

INSERT INTO places (id, user_id, google_place_id, name, city, website, rating, user_ratings_total)
VALUES ('10000000-0000-4000-8000-000000000005', '10000000-0000-4000-8000-000000000001', 'legacy-fixture-place-001', 'Legacy Fixture Business', 'Austin', NULL, 4.5, 12);

INSERT INTO enrichment_results (id, place_id, success, error_message)
VALUES ('10000000-0000-4000-8000-000000000006', '10000000-0000-4000-8000-000000000005', FALSE, 'missing_website');

INSERT INTO lead_scores (id, place_id, rule_set_id, raw_score, normalized_score, fired_rules)
VALUES ('10000000-0000-4000-8000-000000000007', '10000000-0000-4000-8000-000000000005', '10000000-0000-4000-8000-000000000002', 10, 100, '[{"name":"Legacy no website","weight":10}]'::jsonb);
