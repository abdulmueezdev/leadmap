"""Add durable scan membership and safe per-tenant idempotency constraints.

Revision ID: f84c3d9a1e20
Revises: 8cf9868b468c
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "f84c3d9a1e20"
down_revision = "8cf9868b468c"
branch_labels = None
depends_on = None


def _assert_no_duplicates(table: str, columns: tuple[str, ...], where: str = "") -> None:
    grouped = ", ".join(columns)
    duplicate = op.get_bind().execute(
        sa.text(f"SELECT 1 FROM {table} {where} GROUP BY {grouped} HAVING COUNT(*) > 1 LIMIT 1")
    ).first()
    if duplicate:
        names = ", ".join(columns)
        raise RuntimeError(
            f"Cannot add unique constraint to {table}({names}): duplicate rows exist. "
            "Review and reconcile those rows in a backed-up database, then retry the migration."
        )


def upgrade() -> None:
    # Fail without changing data when existing rows violate the new idempotency keys.
    _assert_no_duplicates("places", ("user_id", "google_place_id"))
    _assert_no_duplicates("rule_sets", ("user_id",), "WHERE is_default IS TRUE")
    _assert_no_duplicates("campaign_leads", ("campaign_id", "place_id"))
    _assert_no_duplicates("suppression_entries", ("user_id", "google_place_id"), "WHERE google_place_id IS NOT NULL")

    bind = op.get_bind()
    inspector = sa.inspect(bind)
    for item in inspector.get_unique_constraints("lead_scores"):
        if item.get("column_names") == ["place_id"]:
            op.drop_constraint(item["name"], "lead_scores", type_="unique")

    op.add_column("search_sessions", sa.Column("max_results", sa.Integer(), server_default="20", nullable=False))
    op.add_column("search_sessions", sa.Column("mock_data_mode", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.add_column("search_sessions", sa.Column("cancel_requested", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.add_column("search_sessions", sa.Column("error_code", sa.String(), nullable=True))
    op.add_column("search_sessions", sa.Column("rule_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    op.add_column("search_sessions", sa.Column("started_at", sa.DateTime(), nullable=True))
    op.add_column("places", sa.Column("status", sa.String(), server_default="new", nullable=False))
    op.add_column("lead_scores", sa.Column("max_possible", sa.Integer(), server_default="0", nullable=False))
    op.add_column("settings", sa.Column("default_max_results", sa.Integer(), server_default="20", nullable=False))
    op.add_column("settings", sa.Column("outreach_signature", sa.Text(), nullable=True))
    op.add_column("export_jobs", sa.Column("file_content", sa.LargeBinary(), nullable=True))
    op.add_column("export_jobs", sa.Column("record_count", sa.Integer(), nullable=True))
    op.execute("UPDATE settings SET mock_data_mode = FALSE WHERE mock_data_mode IS NULL")
    op.execute("UPDATE search_sessions SET status = 'pending' WHERE status IS NULL")
    op.execute("UPDATE search_sessions SET places_fetched = 0 WHERE places_fetched IS NULL")
    op.execute("UPDATE search_sessions SET places_enriched = 0 WHERE places_enriched IS NULL")
    op.execute("UPDATE search_sessions SET places_scored = 0 WHERE places_scored IS NULL")
    op.execute("UPDATE search_sessions SET status = 'gathering' WHERE status = 'running'")
    op.execute("UPDATE search_sessions SET status = 'completed' WHERE status = 'complete'")

    op.create_table(
        "search_session_places",
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("place_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["session_id"], ["search_sessions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["place_id"], ["places.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("session_id", "place_id"),
    )
    op.create_unique_constraint("uq_places_user_google_place", "places", ["user_id", "google_place_id"])
    op.create_unique_constraint("uq_lead_scores_place_rule_set", "lead_scores", ["place_id", "rule_set_id"])
    op.create_unique_constraint("uq_campaign_lead_campaign_place", "campaign_leads", ["campaign_id", "place_id"])
    op.create_unique_constraint("uq_suppression_user_place", "suppression_entries", ["user_id", "google_place_id"])
    op.create_index("uq_rule_sets_one_default_per_user", "rule_sets", ["user_id"], unique=True, postgresql_where=sa.text("is_default IS TRUE"))
    op.execute("UPDATE rules SET operator = 'equals', value = 'false' WHERE name = 'No Booking Form' AND field = 'has_booking_link' AND operator = 'is_null'")
    op.execute("UPDATE rules SET operator = 'equals', value = 'false' WHERE name = 'Outdated Site' AND field = 'has_viewport_meta' AND operator = 'is_null'")

    for table, columns in (
        ("search_sessions", ("max_results", "mock_data_mode", "cancel_requested")),
        ("places", ("status",)),
        ("lead_scores", ("max_possible",)),
        ("settings", ("default_max_results",)),
    ):
        for column in columns:
            op.alter_column(table, column, server_default=None)
    op.alter_column("settings", "mock_data_mode", nullable=False)
    for column in ("status", "places_fetched", "places_enriched", "places_scored"):
        op.alter_column("search_sessions", column, nullable=False)


def downgrade() -> None:
    _assert_no_duplicates("lead_scores", ("place_id",))
    op.drop_index("uq_rule_sets_one_default_per_user", table_name="rule_sets")
    op.drop_constraint("uq_suppression_user_place", "suppression_entries", type_="unique")
    op.drop_constraint("uq_campaign_lead_campaign_place", "campaign_leads", type_="unique")
    op.drop_constraint("uq_lead_scores_place_rule_set", "lead_scores", type_="unique")
    op.drop_constraint("uq_places_user_google_place", "places", type_="unique")
    op.drop_table("search_session_places")
    op.drop_column("lead_scores", "max_possible")
    op.drop_column("settings", "outreach_signature")
    op.drop_column("settings", "default_max_results")
    op.drop_column("export_jobs", "record_count")
    op.drop_column("export_jobs", "file_content")
    op.create_unique_constraint("uq_lead_scores_place_id_legacy", "lead_scores", ["place_id"])
    op.drop_column("places", "status")
    op.drop_column("search_sessions", "started_at")
    op.drop_column("search_sessions", "rule_snapshot")
    op.drop_column("search_sessions", "error_code")
    op.drop_column("search_sessions", "cancel_requested")
    op.drop_column("search_sessions", "mock_data_mode")
    op.drop_column("search_sessions", "max_results")
