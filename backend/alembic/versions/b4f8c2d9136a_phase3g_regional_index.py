"""Create a source-filtered Lahore index with a fixed pilot clock.

Revision ID: b4f8c2d9136a
Revises: c3a7f1d8b204
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "b4f8c2d9136a"
down_revision = "c3a7f1d8b204"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "regional_index_revisions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("location_id", sa.String(40), nullable=False),
        sa.Column("source_provider", sa.String(40), nullable=False, server_default="overture_places"),
        sa.Column("source_data_version", sa.String(40), nullable=False),
        sa.Column("source_schema_version", sa.String(40), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="building"),
        sa.Column("record_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("candidate_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("policy_rejected", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("duplicates_removed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("manifest_sha256", sa.String(64), nullable=True),
        sa.Column("manifest", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("activated_at", sa.DateTime(), nullable=True),
        sa.Column("rollback_expires_at", sa.DateTime(), nullable=True),
        sa.CheckConstraint("location_id = 'lahore_pk'", name="ck_regional_index_revision_lahore_only"),
        sa.CheckConstraint("status IN ('building', 'active', 'rollback', 'expired', 'failed')",
                           name="ck_regional_index_revision_status"),
        sa.CheckConstraint("record_count >= 0 AND candidate_count >= 0 AND policy_rejected >= 0 AND duplicates_removed >= 0",
                           name="ck_regional_index_revision_counts"),
    )
    op.create_index("ix_regional_index_revisions_location_status", "regional_index_revisions",
                    ["location_id", "status", "created_at"])

    op.create_table(
        "regional_index_controls",
        sa.Column("location_id", sa.String(40), primary_key=True),
        sa.Column("pilot_id", postgresql.UUID(as_uuid=True), nullable=False, unique=True),
        sa.Column("current_revision_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("previous_revision_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("pilot_started_at", sa.DateTime(), nullable=True),
        sa.Column("pilot_expires_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["current_revision_id"], ["regional_index_revisions.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["previous_revision_id"], ["regional_index_revisions.id"], ondelete="SET NULL"),
        sa.CheckConstraint("location_id = 'lahore_pk'", name="ck_regional_index_control_lahore_only"),
        sa.CheckConstraint("status IN ('active', 'expired', 'shutdown')", name="ck_regional_index_control_status"),
        sa.CheckConstraint("pilot_expires_at IS NULL OR pilot_started_at IS NOT NULL",
                           name="ck_regional_index_control_pilot_clock"),
    )

    op.create_table(
        "regional_index_entries",
        sa.Column("revision_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("external_provider_id", sa.String(255), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("formatted_address", sa.Text(), nullable=True),
        sa.Column("city", sa.String(120), nullable=False, server_default="Lahore"),
        sa.Column("country", sa.String(80), nullable=False, server_default="Pakistan"),
        sa.Column("phone", sa.String(80), nullable=True),
        sa.Column("phone_candidates", postgresql.ARRAY(sa.String()), nullable=False, server_default="{}"),
        sa.Column("phone_source_provenance", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("website", sa.Text(), nullable=True),
        sa.Column("website_candidates", postgresql.ARRAY(sa.Text()), nullable=False, server_default="{}"),
        sa.Column("website_source_provenance", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("website_status", sa.String(20), nullable=False, server_default="unknown"),
        sa.Column("primary_category", sa.String(120), nullable=False),
        sa.Column("secondary_categories", postgresql.ARRAY(sa.String()), nullable=False, server_default="{}"),
        sa.Column("category_terms", postgresql.ARRAY(sa.String()), nullable=False, server_default="{}"),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("provider_confidence", sa.Float(), nullable=True),
        sa.Column("operating_status", sa.String(30), nullable=False, server_default="unknown"),
        sa.Column("source_provenance", postgresql.JSONB(), nullable=False),
        sa.Column("applicable_licenses", postgresql.JSONB(), nullable=False),
        sa.Column("license_id", sa.String(255), nullable=False),
        sa.Column("attribution", sa.Text(), nullable=False),
        sa.Column("field_states", postgresql.JSONB(), nullable=False),
        sa.Column("collected_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("record_sha256", sa.String(64), nullable=False),
        sa.PrimaryKeyConstraint("revision_id", "external_provider_id"),
        sa.ForeignKeyConstraint(["revision_id"], ["regional_index_revisions.id"], ondelete="CASCADE"),
        sa.CheckConstraint("country = 'Pakistan'", name="ck_regional_index_entry_country"),
        sa.CheckConstraint("latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180",
                           name="ck_regional_index_entry_coordinates"),
        sa.CheckConstraint("website_status IN ('present', 'unknown')", name="ck_regional_index_entry_website_status"),
        sa.CheckConstraint("operating_status IN ('open', 'temporarily_closed', 'unknown')",
                           name="ck_regional_index_entry_operating_status"),
    )
    op.create_index("ix_regional_index_entries_scope", "regional_index_entries",
                    ["revision_id", "country", "city"])
    op.create_index("ix_regional_index_entries_location", "regional_index_entries",
                    ["revision_id", "latitude", "longitude"])
    op.create_index("ix_regional_index_entries_primary_category", "regional_index_entries",
                    ["revision_id", "primary_category"])
    op.create_index("ix_regional_index_entries_category_terms", "regional_index_entries",
                    ["category_terms"], postgresql_using="gin")

    op.add_column("search_sessions", sa.Column("regional_pilot_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("places", sa.Column("regional_pilot_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("qualification_profiles", sa.Column("regional_pilot_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("audit_logs", sa.Column("regional_pilot_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("export_jobs", sa.Column("regional_pilot_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.create_index("ix_places_regional_pilot", "places", ["regional_pilot_id"], postgresql_where=sa.text("regional_pilot_id IS NOT NULL"))
    op.create_index("ix_search_sessions_regional_pilot", "search_sessions", ["regional_pilot_id"], postgresql_where=sa.text("regional_pilot_id IS NOT NULL"))
    op.create_index("ix_qualification_profiles_regional_pilot", "qualification_profiles", ["regional_pilot_id"], postgresql_where=sa.text("regional_pilot_id IS NOT NULL"))
    op.create_index("ix_audit_logs_regional_pilot", "audit_logs", ["regional_pilot_id"], postgresql_where=sa.text("regional_pilot_id IS NOT NULL"))
    op.create_index("ix_export_jobs_regional_pilot", "export_jobs", ["regional_pilot_id"], postgresql_where=sa.text("regional_pilot_id IS NOT NULL"))

    # The app's migration role intentionally has no CREATEROLE. On a locally
    # provisioned pilot database an administrator may precreate the NOLOGIN
    # ingestor group; otherwise the regional write path remains unavailable.
    op.execute("""
        DO $$ BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'leadmap_regional_index_ingestor')
               AND EXISTS (SELECT 1 FROM pg_roles WHERE rolname = current_user
                           AND (rolsuper OR rolcreaterole)) THEN
                EXECUTE 'CREATE ROLE leadmap_regional_index_ingestor NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS';
            END IF;
        END $$;
    """)
    for table in ("regional_index_revisions", "regional_index_controls", "regional_index_entries"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY regional_index_authenticated_read ON {table} FOR SELECT TO PUBLIC "
            "USING (NULLIF(current_setting('app.user_id', true), '') IS NOT NULL)"
        )
        op.execute("""
            DO $$ BEGIN
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'leadmap_regional_index_ingestor') THEN
                    EXECUTE 'GRANT SELECT, INSERT, UPDATE, DELETE ON %s TO leadmap_regional_index_ingestor';
                    EXECUTE 'CREATE POLICY regional_index_ingestor_write ON %s '
                            'FOR ALL TO leadmap_regional_index_ingestor USING (true) WITH CHECK (true)';
                END IF;
            END $$;
        """ % (table, table))

    # Pilot retention needs a narrowly scoped delete path because tenant rows
    # still carry their normal RLS policies. The operator can see/delete rows
    # only after binding the one pilot UUID in a transaction-local GUC.
    for table in ("search_sessions", "places", "export_jobs", "audit_logs", "qualification_profiles"):
        op.execute("""
            DO $$ BEGIN
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'leadmap_regional_index_ingestor') THEN
                    EXECUTE 'GRANT SELECT, DELETE ON %s TO leadmap_regional_index_ingestor';
                    EXECUTE 'CREATE POLICY regional_pilot_cleanup_read ON %s '
                            'FOR SELECT TO leadmap_regional_index_ingestor '
                            'USING (regional_pilot_id::text = NULLIF(current_setting(''app.regional_pilot_id'', true), ''''))';
                    EXECUTE 'CREATE POLICY regional_pilot_cleanup_delete ON %s '
                            'FOR DELETE TO leadmap_regional_index_ingestor '
                            'USING (regional_pilot_id::text = NULLIF(current_setting(''app.regional_pilot_id'', true), ''''))';
                END IF;
            END $$;
        """ % (table, table, table))


def downgrade():
    for table in ("search_sessions", "places", "export_jobs", "audit_logs", "qualification_profiles"):
        op.execute(f"DROP POLICY IF EXISTS regional_pilot_cleanup_delete ON {table}")
        op.execute(f"DROP POLICY IF EXISTS regional_pilot_cleanup_read ON {table}")
    for table in ("regional_index_entries", "regional_index_controls", "regional_index_revisions"):
        op.execute(f"DROP POLICY IF EXISTS regional_index_ingestor_write ON {table}")
        op.execute(f"DROP POLICY IF EXISTS regional_index_authenticated_read ON {table}")
        op.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
    op.drop_index("ix_search_sessions_regional_pilot", table_name="search_sessions")
    op.drop_index("ix_places_regional_pilot", table_name="places")
    op.drop_index("ix_export_jobs_regional_pilot", table_name="export_jobs")
    op.drop_index("ix_audit_logs_regional_pilot", table_name="audit_logs")
    op.drop_index("ix_qualification_profiles_regional_pilot", table_name="qualification_profiles")
    op.drop_column("search_sessions", "regional_pilot_id")
    op.drop_column("places", "regional_pilot_id")
    op.drop_column("qualification_profiles", "regional_pilot_id")
    op.drop_column("audit_logs", "regional_pilot_id")
    op.drop_column("export_jobs", "regional_pilot_id")
    op.drop_index("ix_regional_index_entries_category_terms", table_name="regional_index_entries")
    op.drop_index("ix_regional_index_entries_primary_category", table_name="regional_index_entries")
    op.drop_index("ix_regional_index_entries_location", table_name="regional_index_entries")
    op.drop_index("ix_regional_index_entries_scope", table_name="regional_index_entries")
    op.drop_index("ix_regional_index_revisions_location_status", table_name="regional_index_revisions")
    op.drop_table("regional_index_entries")
    op.drop_table("regional_index_controls")
    op.drop_table("regional_index_revisions")
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'leadmap_regional_index_ingestor')
               AND NOT EXISTS (
                   SELECT 1 FROM pg_auth_members WHERE roleid = 'leadmap_regional_index_ingestor'::regrole
               ) THEN
                DROP ROLE leadmap_regional_index_ingestor;
            END IF;
        END $$;
    """)
