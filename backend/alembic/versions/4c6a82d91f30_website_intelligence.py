"""Persist tenant-scoped website audits, findings and public contacts.

Revision ID: 4c6a82d91f30
Revises: c84a1df33b21
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "4c6a82d91f30"
down_revision = "c84a1df33b21"
branch_labels = None
depends_on = None

IDENTITY = "current_setting('app.user_id', true)"


def _enable_tenant_rls(table: str, predicate: str) -> None:
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY tenant_isolation ON {table} FOR ALL TO PUBLIC "
        f"USING ({predicate}) WITH CHECK ({predicate})"
    )


def upgrade() -> None:
    op.add_column("places", sa.Column("website_source", sa.String(), nullable=True))
    op.add_column(
        "places",
        sa.Column("website_association_status", sa.String(), nullable=False, server_default="unavailable"),
    )
    op.add_column(
        "places",
        sa.Column("website_identity_evidence", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
    )
    op.add_column("places", sa.Column("website_associated_at", sa.DateTime(), nullable=True))
    op.execute(
        "UPDATE places SET website_source = CASE "
        "WHEN website IS NULL OR website = '' THEN NULL "
        "WHEN source_provider = 'user_import' THEN 'user' ELSE 'provider' END, "
        "website_association_status = CASE "
        "WHEN website IS NULL OR website = '' THEN 'unavailable' ELSE 'provider_supplied' END, "
        "website_associated_at = CASE WHEN website IS NULL OR website = '' THEN NULL ELSE collected_at END"
    )
    op.create_check_constraint(
        "ck_places_website_source",
        "places",
        "website_source IS NULL OR website_source IN ('provider', 'user')",
    )
    op.create_check_constraint(
        "ck_places_website_association_status",
        "places",
        "website_association_status IN ('provider_supplied', 'user_supplied', 'verified_official', 'candidate_uncertain', 'unavailable', 'inspection_failed')",
    )

    op.create_table(
        "website_audits",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("place_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("places.id", ondelete="CASCADE"), nullable=False),
        sa.Column("previous_audit_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("website_audits.id", ondelete="SET NULL"), nullable=True),
        sa.Column("status", sa.String(), nullable=False, server_default="pending"),
        sa.Column("cancel_requested", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("progress_current", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("progress_total", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("task_id", sa.String(), nullable=True),
        sa.Column("website_url", sa.String(), nullable=True),
        sa.Column("website_source", sa.String(), nullable=True),
        sa.Column("identity_status", sa.String(), nullable=False, server_default="candidate_uncertain"),
        sa.Column("identity_confidence", sa.String(), nullable=False, server_default="low"),
        sa.Column("identity_evidence", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("analyzer_versions", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("analyzer_status", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("metrics", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("error_code", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.CheckConstraint("status IN ('pending', 'running', 'completed', 'partial', 'failed', 'cancelled')", name="ck_website_audits_status"),
        sa.CheckConstraint("identity_status IN ('verified_official', 'candidate_uncertain')", name="ck_website_audits_identity_status"),
        sa.CheckConstraint("identity_confidence IN ('high', 'medium', 'low')", name="ck_website_audits_identity_confidence"),
        sa.UniqueConstraint("id", "user_id", name="uq_website_audits_id_user"),
        sa.UniqueConstraint("id", "user_id", "place_id", name="uq_website_audits_id_user_place"),
    )
    op.create_index("ix_website_audits_user_created", "website_audits", ["user_id", "created_at"])
    op.create_index("ix_website_audits_place_created", "website_audits", ["place_id", "created_at"])

    op.create_table(
        "website_audit_pages",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("audit_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("page_role", sa.String(), nullable=False),
        sa.Column("page_url", sa.String(), nullable=False),
        sa.Column("final_url", sa.String(), nullable=True),
        sa.Column("outcome", sa.String(), nullable=False),
        sa.Column("http_status", sa.Integer(), nullable=True),
        sa.Column("redirect_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("content_type", sa.String(), nullable=True),
        sa.Column("response_time_ms", sa.Integer(), nullable=True),
        sa.Column("response_bytes", sa.Integer(), nullable=True),
        sa.Column("tls_verified", sa.Boolean(), nullable=True),
        sa.Column("robots_allowed", sa.Boolean(), nullable=True),
        sa.Column("inspected_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["audit_id", "user_id"], ["website_audits.id", "website_audits.user_id"], ondelete="CASCADE", name="fk_website_audit_pages_tenant_audit"),
        sa.UniqueConstraint("audit_id", "page_url", name="uq_website_audit_page_url"),
    )
    op.create_index("ix_website_audit_pages_audit_ordinal", "website_audit_pages", ["audit_id", "ordinal"])

    op.create_table(
        "website_findings",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("audit_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("place_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("places.id", ondelete="CASCADE"), nullable=False),
        sa.Column("finding_key", sa.String(length=160), nullable=False),
        sa.Column("finding_code", sa.String(length=100), nullable=False),
        sa.Column("category", sa.String(length=80), nullable=False),
        sa.Column("title", sa.String(length=240), nullable=False),
        sa.Column("observation", sa.Text(), nullable=False),
        sa.Column("observation_status", sa.String(length=40), nullable=False),
        sa.Column("severity", sa.String(length=20), nullable=False),
        sa.Column("evidence_confidence", sa.String(length=20), nullable=False),
        sa.Column("source_url", sa.String(), nullable=True),
        sa.Column("inspection_method", sa.String(length=60), nullable=False),
        sa.Column("measurement_values", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("scope_limitations", sa.Text(), nullable=True),
        sa.Column("suggested_next_action", sa.Text(), nullable=True),
        sa.Column("analyzer_name", sa.String(length=80), nullable=False),
        sa.Column("analyzer_version", sa.String(length=40), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["audit_id", "user_id", "place_id"], ["website_audits.id", "website_audits.user_id", "website_audits.place_id"], ondelete="CASCADE", name="fk_website_findings_tenant_audit_place"),
        sa.UniqueConstraint("audit_id", "finding_key", name="uq_website_findings_audit_key"),
        sa.CheckConstraint("observation_status IN ('observed_present', 'observed_absent', 'unknown', 'inspection_failed', 'not_applicable')", name="ck_website_findings_observation_status"),
        sa.CheckConstraint("severity IN ('info', 'low', 'medium', 'high', 'critical')", name="ck_website_findings_severity"),
        sa.CheckConstraint("evidence_confidence IN ('high', 'medium', 'low')", name="ck_website_findings_evidence_confidence"),
    )
    op.create_index("ix_website_findings_audit_category", "website_findings", ["audit_id", "category"])

    op.create_table(
        "website_contacts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("audit_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("place_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("places.id", ondelete="CASCADE"), nullable=False),
        sa.Column("contact_type", sa.String(length=40), nullable=False),
        sa.Column("value", sa.String(length=500), nullable=False),
        sa.Column("normalized_value", sa.String(length=500), nullable=False),
        sa.Column("source_url", sa.String(), nullable=False),
        sa.Column("discovery_method", sa.String(length=80), nullable=False),
        sa.Column("published", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("deliverability_verified", sa.Boolean(), nullable=True),
        sa.Column("provider_provenance", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("discovered_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["audit_id", "user_id", "place_id"], ["website_audits.id", "website_audits.user_id", "website_audits.place_id"], ondelete="CASCADE", name="fk_website_contacts_tenant_audit_place"),
        sa.UniqueConstraint("audit_id", "contact_type", "normalized_value", name="uq_website_contacts_audit_identity"),
    )
    op.create_index("ix_website_contacts_audit_type", "website_contacts", ["audit_id", "contact_type"])

    op.create_table(
        "website_recommendations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("audit_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("place_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("places.id", ondelete="CASCADE"), nullable=False),
        sa.Column("service_category", sa.String(length=80), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("evidence_finding_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("evidence_confidence", sa.String(length=20), nullable=False),
        sa.Column("inspection_limitations", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["audit_id", "user_id", "place_id"], ["website_audits.id", "website_audits.user_id", "website_audits.place_id"], ondelete="CASCADE", name="fk_website_recommendations_tenant_audit_place"),
        sa.UniqueConstraint("audit_id", "service_category", name="uq_website_recommendations_audit_service"),
        sa.CheckConstraint("evidence_confidence IN ('high', 'medium', 'low')", name="ck_website_recommendations_evidence_confidence"),
    )
    op.create_index("ix_website_recommendations_audit", "website_recommendations", ["audit_id"])

    audit_policy = (
        f"user_id::text = {IDENTITY} AND EXISTS (SELECT 1 FROM places p "
        f"WHERE p.id = website_audits.place_id AND p.user_id::text = {IDENTITY})"
    )
    _enable_tenant_rls("website_audits", audit_policy)
    for table in ("website_audit_pages", "website_findings", "website_contacts", "website_recommendations"):
        place_match = f" AND wa.place_id = {table}.place_id" if table != "website_audit_pages" else ""
        predicate = (
            f"user_id::text = {IDENTITY} AND EXISTS (SELECT 1 FROM website_audits wa "
            f"WHERE wa.id = {table}.audit_id AND wa.user_id::text = {IDENTITY}{place_match})"
        )
        _enable_tenant_rls(table, predicate)


def downgrade() -> None:
    for table in ("website_recommendations", "website_contacts", "website_findings", "website_audit_pages", "website_audits"):
        op.execute(f"DROP POLICY tenant_isolation ON {table}")
        op.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
    op.drop_table("website_recommendations")
    op.drop_table("website_contacts")
    op.drop_table("website_findings")
    op.drop_table("website_audit_pages")
    op.drop_table("website_audits")
    op.drop_constraint("ck_places_website_association_status", "places", type_="check")
    op.drop_constraint("ck_places_website_source", "places", type_="check")
    op.drop_column("places", "website_associated_at")
    op.drop_column("places", "website_identity_evidence")
    op.drop_column("places", "website_association_status")
    op.drop_column("places", "website_source")
