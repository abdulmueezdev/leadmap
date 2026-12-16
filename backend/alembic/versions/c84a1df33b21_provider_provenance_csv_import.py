"""Provider-qualified identities, enforceable provenance, and CSV import jobs.

Revision ID: c84a1df33b21
Revises: f2571c8d0a31
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "c84a1df33b21"
down_revision = "f2571c8d0a31"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("search_sessions", sa.Column("provider", sa.String(), nullable=False, server_default="google_places"))
    op.add_column("search_sessions", sa.Column("category", sa.String(), nullable=True))
    op.add_column("search_sessions", sa.Column("location_id", sa.String(), nullable=True))
    op.add_column("search_sessions", sa.Column("provider_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True))

    op.execute("ALTER TABLE places NO FORCE ROW LEVEL SECURITY")
    op.alter_column("places", "google_place_id", existing_type=sa.String(), nullable=True)
    columns = [
        sa.Column("external_provider_id", sa.String(), nullable=True),
        sa.Column("country", sa.String(), nullable=True),
        sa.Column("primary_category", sa.String(), nullable=True),
        sa.Column("secondary_categories", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("provider_confidence", sa.Float(), nullable=True),
        sa.Column("operating_status", sa.String(), nullable=False, server_default="unknown"),
        sa.Column("source_data_version", sa.String(), nullable=True),
        sa.Column("source_provenance", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("applicable_licenses", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("license_id", sa.String(), nullable=True),
        sa.Column("attribution", sa.Text(), nullable=True),
        sa.Column("retention_allowed", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("analysis_allowed", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("export_allowed", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("field_states", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("collected_at", sa.DateTime(), nullable=True),
        sa.Column("website_inspected_at", sa.DateTime(), nullable=True),
    ]
    for column in columns:
        op.add_column("places", column)
    op.execute(
        "UPDATE places SET external_provider_id = google_place_id, "
        "source_provenance = jsonb_build_object('provider', source_provider, 'legacy', true), "
        "license_id = CASE WHEN source_provider = 'fixture' THEN 'fixture-internal' ELSE 'unknown' END, "
        "retention_allowed = (source_provider = 'fixture'), "
        "analysis_allowed = (source_provider = 'fixture'), "
        "export_allowed = (source_provider = 'fixture'), "
        "collected_at = created_at"
    )
    op.execute("ALTER TABLE places FORCE ROW LEVEL SECURITY")
    op.create_index(
        "uq_places_user_provider_external", "places",
        ["user_id", "source_provider", "external_provider_id"], unique=True,
        postgresql_where=sa.text("external_provider_id IS NOT NULL"),
    )

    op.add_column("suppression_entries", sa.Column("source_provider", sa.String(), nullable=True))
    op.add_column("suppression_entries", sa.Column("external_provider_id", sa.String(), nullable=True))
    op.execute(
        "UPDATE suppression_entries s SET source_provider = p.source_provider, "
        "external_provider_id = p.external_provider_id FROM places p "
        "WHERE p.user_id = s.user_id AND p.google_place_id = s.google_place_id"
    )
    op.create_index(
        "uq_suppression_user_provider_external", "suppression_entries",
        ["user_id", "source_provider", "external_provider_id"], unique=True,
        postgresql_where=sa.text("external_provider_id IS NOT NULL"),
    )

    op.create_table(
        "import_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("status", sa.String(), nullable=False, server_default="preview"),
        sa.Column("rows_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("invalid_rows", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("total_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("processed_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("duplicate_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_code", sa.String(), nullable=True),
        sa.Column("permission_confirmed", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("expires_at", sa.DateTime(), nullable=True),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.CheckConstraint("status IN ('preview', 'pending', 'running', 'completed', 'failed', 'cancelled', 'expired')", name="ck_import_jobs_status"),
        sa.ForeignKeyConstraint(["session_id"], ["search_sessions.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_import_jobs_user_created", "import_jobs", ["user_id", "created_at"])
    op.execute("ALTER TABLE import_jobs ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE import_jobs FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON import_jobs FOR ALL TO PUBLIC "
        "USING (user_id::text = current_setting('app.user_id', true)) "
        "WITH CHECK (user_id::text = current_setting('app.user_id', true))"
    )


def downgrade() -> None:
    op.execute(
        "DO $$ BEGIN IF EXISTS (SELECT 1 FROM places WHERE source_provider IN ('overture_places','user_import')) "
        "THEN RAISE EXCEPTION 'cannot downgrade provider provenance while provider records exist'; END IF; END $$"
    )
    op.execute(
        "DO $$ BEGIN IF EXISTS (SELECT 1 FROM import_jobs) "
        "THEN RAISE EXCEPTION 'cannot downgrade while import jobs exist'; END IF; END $$"
    )
    op.execute("DROP POLICY tenant_isolation ON import_jobs")
    op.execute("ALTER TABLE import_jobs NO FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE import_jobs DISABLE ROW LEVEL SECURITY")
    op.drop_index("ix_import_jobs_user_created", table_name="import_jobs")
    op.drop_table("import_jobs")
    op.drop_index("uq_suppression_user_provider_external", table_name="suppression_entries")
    op.drop_column("suppression_entries", "external_provider_id")
    op.drop_column("suppression_entries", "source_provider")
    op.drop_index("uq_places_user_provider_external", table_name="places")
    op.execute("ALTER TABLE places NO FORCE ROW LEVEL SECURITY")
    for name in (
        "website_inspected_at", "collected_at", "field_states", "export_allowed",
        "analysis_allowed", "retention_allowed", "attribution", "license_id",
        "applicable_licenses", "source_provenance", "source_data_version",
        "operating_status", "provider_confidence", "secondary_categories",
        "primary_category", "country", "external_provider_id",
    ):
        op.drop_column("places", name)
    op.alter_column("places", "google_place_id", existing_type=sa.String(), nullable=False)
    op.execute("ALTER TABLE places FORCE ROW LEVEL SECURITY")
    for name in ("provider_metadata", "location_id", "category", "provider"):
        op.drop_column("search_sessions", name)
