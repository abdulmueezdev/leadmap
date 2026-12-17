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

-- PostgreSQL hides data_directory from ordinary application roles (SQLSTATE
-- 42501). Give a dedicated NOLOGIN role read-only settings visibility and
-- expose only a boolean internal-volume attestation through a fixed SQL
-- SECURITY DEFINER function. Never grant pg_read_all_settings to the app or
-- ingestor role, and never return the configured path to either role.
DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'leadmap_regional_storage_attestor') THEN
        EXECUTE 'CREATE ROLE leadmap_regional_storage_attestor NOLOGIN INHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS';
    END IF;
END $$;

ALTER ROLE leadmap_regional_storage_attestor NOLOGIN INHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
GRANT pg_read_all_settings TO leadmap_regional_storage_attestor;
GRANT CREATE ON SCHEMA public TO leadmap_regional_storage_attestor;
CREATE OR REPLACE FUNCTION public.leadmap_regional_storage_verified()
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog
AS $function$
    SELECT current_setting('data_directory') LIKE '/System/Volumes/Data/%'
        OR current_setting('data_directory') LIKE '/private/var/%'
        OR current_setting('data_directory') LIKE '/var/folders/%'
$function$;
ALTER FUNCTION public.leadmap_regional_storage_verified() OWNER TO leadmap_regional_storage_attestor;
REVOKE CREATE ON SCHEMA public FROM leadmap_regional_storage_attestor;
REVOKE ALL ON FUNCTION public.leadmap_regional_storage_verified() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.leadmap_regional_storage_verified() TO leadmap_regional_index_ingestor;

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
        'search_sessions', 'places', 'export_jobs', 'audit_logs', 'qualification_profiles'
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
