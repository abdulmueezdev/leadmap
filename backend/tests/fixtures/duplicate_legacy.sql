-- Two synthetic legacy records deliberately violate the later unique key.
INSERT INTO users (id, email)
VALUES ('20000000-0000-4000-8000-000000000001', 'legacy-duplicate@example.com');

INSERT INTO places (id, user_id, google_place_id, name)
VALUES
  ('20000000-0000-4000-8000-000000000002', '20000000-0000-4000-8000-000000000001', 'duplicate-legacy-place-001', 'Legacy Duplicate One'),
  ('20000000-0000-4000-8000-000000000003', '20000000-0000-4000-8000-000000000001', 'duplicate-legacy-place-001', 'Legacy Duplicate Two');
