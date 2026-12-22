-- Run only as a local database administrator after reviewing the Phase 3G
-- pilot approval file and FileVault state. This creates a NOLOGIN capability
-- role; a separate restricted local operator login must be explicitly granted
-- membership. Do not grant membership to the normal application login.
DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'leadmap_regional_index_ingestor') THEN
        EXECUTE 'CREATE ROLE leadmap_regional_index_ingestor NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS';
    END IF;
END $$;

ALTER ROLE leadmap_regional_index_ingestor NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;

DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'leadmap_regional_operator') THEN
        EXECUTE 'CREATE ROLE leadmap_regional_operator LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS';
    END IF;
END $$;

ALTER ROLE leadmap_regional_operator LOGIN INHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
GRANT USAGE ON SCHEMA public TO leadmap_regional_operator;
REVOKE CREATE ON SCHEMA public FROM leadmap_regional_operator;
DO $$ BEGIN
    EXECUTE format('GRANT CONNECT ON DATABASE %I TO leadmap_regional_operator', current_database());
END $$;
GRANT leadmap_regional_index_ingestor TO leadmap_regional_operator;

-- PostgreSQL hides data_directory from ordinary application roles (SQLSTATE
-- 42501). Give a dedicated NOLOGIN role read-only settings visibility and
-- expose only a boolean result for a fresh OS-generated attestation matching
-- the exact PostgreSQL data_directory. Never grant pg_read_all_settings to
-- the app or ingestor role, and never return the configured path to either.
DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'leadmap_regional_storage_attestor') THEN
        EXECUTE 'CREATE ROLE leadmap_regional_storage_attestor NOLOGIN INHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS';
    END IF;
END $$;

ALTER ROLE leadmap_regional_storage_attestor NOLOGIN INHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
GRANT pg_read_all_settings TO leadmap_regional_storage_attestor;
GRANT CREATE ON SCHEMA public TO leadmap_regional_storage_attestor;
GRANT SELECT ON TABLE public.regional_storage_attestations TO leadmap_regional_storage_attestor;
CREATE OR REPLACE FUNCTION public.leadmap_regional_storage_verified()
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog
AS $function$
    SELECT EXISTS (
        SELECT 1
        FROM public.regional_storage_attestations AS attestation
        WHERE attestation.id = 1
          AND attestation.data_directory = current_setting('data_directory')
          AND attestation.filevault_enabled
          AND attestation.internal_apfs
          AND attestation.paths_verified
          AND attestation.retention_copy_verified
          AND attestation.verified_at > now() - interval '15 minutes'
    )
$function$;
ALTER FUNCTION public.leadmap_regional_storage_verified() OWNER TO leadmap_regional_storage_attestor;
REVOKE CREATE ON SCHEMA public FROM leadmap_regional_storage_attestor;
REVOKE ALL ON FUNCTION public.leadmap_regional_storage_verified() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.leadmap_regional_storage_verified() TO leadmap_regional_index_ingestor;
GRANT EXECUTE ON FUNCTION public.leadmap_regional_storage_verified() TO leadmap_app;

DO $$ DECLARE table_name text; policy_exists boolean; BEGIN
    FOREACH table_name IN ARRAY ARRAY[
        'regional_index_revisions', 'regional_index_controls', 'regional_index_entries'
    ] LOOP
        EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON %I TO leadmap_regional_index_ingestor', table_name);
        SELECT EXISTS (SELECT 1 FROM pg_policies p WHERE p.schemaname = current_schema()
                       AND p.tablename = table_name AND p.policyname = 'regional_index_ingestor_write')
        INTO policy_exists;
        IF NOT policy_exists THEN
            EXECUTE format('CREATE POLICY regional_index_ingestor_write ON %I '
                           'FOR ALL TO leadmap_regional_index_ingestor USING (true) WITH CHECK (true)', table_name);
        END IF;
    END LOOP;

    FOREACH table_name IN ARRAY ARRAY[
        'search_sessions', 'places', 'export_jobs', 'audit_logs', 'qualification_profiles',
        'prospects', 'prospect_activity', 'project_plans', 'proposals', 'proposal_revisions'
    ] LOOP
        EXECUTE format('GRANT SELECT, DELETE ON %I TO leadmap_regional_index_ingestor', table_name);
        SELECT EXISTS (SELECT 1 FROM pg_policies p WHERE p.schemaname = current_schema()
                       AND p.tablename = table_name AND p.policyname = 'regional_pilot_cleanup_read')
        INTO policy_exists;
        IF NOT policy_exists THEN
            EXECUTE format('CREATE POLICY regional_pilot_cleanup_read ON %I '
                           'FOR SELECT TO leadmap_regional_index_ingestor '
                           'USING (regional_pilot_id::text = NULLIF(current_setting(''app.regional_pilot_id'', true), ''''))', table_name);
        END IF;
        SELECT EXISTS (SELECT 1 FROM pg_policies p WHERE p.schemaname = current_schema()
                       AND p.tablename = table_name AND p.policyname = 'regional_pilot_cleanup_delete')
        INTO policy_exists;
        IF NOT policy_exists THEN
            EXECUTE format('CREATE POLICY regional_pilot_cleanup_delete ON %I '
                           'FOR DELETE TO leadmap_regional_index_ingestor '
                           'USING (regional_pilot_id::text = NULLIF(current_setting(''app.regional_pilot_id'', true), ''''))', table_name);
        END IF;
    END LOOP;
END $$;

-- The operator uses the scoped NOLOGIN ingestor capability; the normal app
-- role must remain outside that membership and cannot read the attestation.
REVOKE ALL ON TABLE public.regional_storage_attestations FROM PUBLIC;
REVOKE ALL ON TABLE public.regional_storage_attestations FROM leadmap_app;

DO $$ BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'leadmap_app') THEN
        ALTER ROLE leadmap_app NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
        IF pg_has_role('leadmap_app', 'leadmap_regional_index_ingestor', 'MEMBER') THEN
            RAISE EXCEPTION 'leadmap_app_must_not_be_regional_index_ingestor_member';
        END IF;
    ELSE
        RAISE EXCEPTION 'leadmap_app_role_missing';
    END IF;
END $$;
