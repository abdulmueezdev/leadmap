"""Persist tenant-scoped prospect pipeline data on canonical places.

Revision ID: aa21b847c30d
Revises: d9734f2b0a65
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "aa21b847c30d"
down_revision = "d9734f2b0a65"
branch_labels = None
depends_on = None


def _enable_rls(table: str) -> None:
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY tenant_isolation ON {table} FOR ALL TO PUBLIC "
        "USING (user_id::text = current_setting('app.user_id', true)) "
        "WITH CHECK (user_id::text = current_setting('app.user_id', true))"
    )
    op.execute(f"REVOKE ALL ON TABLE {table} FROM PUBLIC")


def upgrade() -> None:
    op.create_table(
        "prospects",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("place_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("regional_pilot_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("stage", sa.String(32), nullable=False, server_default="saved_for_research"),
        sa.Column("priority", sa.String(16), nullable=False, server_default="normal"),
        sa.Column("service_interests", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("next_action", sa.String(500), nullable=True),
        sa.Column("follow_up_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("archived_from_stage", sa.String(32), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["place_id", "user_id"], ["places.id", "places.user_id"],
                                ondelete="CASCADE", name="fk_prospects_tenant_place"),
        sa.UniqueConstraint("user_id", "place_id", name="uq_prospects_tenant_place"),
        sa.UniqueConstraint("id", "user_id", "place_id", name="uq_prospects_id_tenant_place"),
        sa.CheckConstraint(
            "stage IN ('saved_for_research', 'research_in_progress', 'research_reviewed', "
            "'contact_planned', 'contacted', 'in_discussion', 'proposal_prepared', 'won', 'lost', 'archived')",
            name="ck_prospects_stage",
        ),
        sa.CheckConstraint("priority IN ('low', 'normal', 'high')", name="ck_prospects_user_priority"),
        sa.CheckConstraint("version >= 1", name="ck_prospects_version"),
    )
    op.create_index("ix_prospects_user_id", "prospects", ["user_id"])
    op.create_index("ix_prospects_tenant_stage_updated", "prospects", ["user_id", "stage", "updated_at"])
    op.create_index("ix_prospects_regional_pilot", "prospects", ["regional_pilot_id"],
                    postgresql_where=sa.text("regional_pilot_id IS NOT NULL"))

    op.create_table(
        "prospect_activity",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("prospect_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("place_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("regional_pilot_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("event_type", sa.String(32), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("actor_kind", sa.String(16), nullable=False, server_default="user"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["prospect_id", "user_id", "place_id"],
                                ["prospects.id", "prospects.user_id", "prospects.place_id"],
                                ondelete="CASCADE", name="fk_prospect_activity_tenant_prospect"),
        sa.CheckConstraint(
            "event_type IN ('created', 'stage_changed', 'priority_changed', 'service_interests_changed', "
            "'next_action_changed', 'follow_up_changed', 'note_added', 'archived', 'restored')",
            name="ck_prospect_activity_type",
        ),
        sa.CheckConstraint("actor_kind = 'user'", name="ck_prospect_activity_user_entered"),
    )
    op.create_index("ix_prospect_activity_user_id", "prospect_activity", ["user_id"])
    op.create_index("ix_prospect_activity_tenant_recent", "prospect_activity", ["user_id", "created_at"])
    op.create_index("ix_prospect_activity_prospect_recent", "prospect_activity", ["prospect_id", "created_at"])
    op.create_index("ix_prospect_activity_regional_pilot", "prospect_activity", ["regional_pilot_id"],
                    postgresql_where=sa.text("regional_pilot_id IS NOT NULL"))

    _enable_rls("prospects")
    _enable_rls("prospect_activity")
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'leadmap_app') THEN
                GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE prospects, prospect_activity TO leadmap_app;
            END IF;
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'leadmap_regional_index_ingestor') THEN
                GRANT SELECT, DELETE ON TABLE prospects, prospect_activity TO leadmap_regional_index_ingestor;
                CREATE POLICY regional_pilot_cleanup_read ON prospects FOR SELECT TO leadmap_regional_index_ingestor
                    USING (regional_pilot_id::text = NULLIF(current_setting('app.regional_pilot_id', true), ''));
                CREATE POLICY regional_pilot_cleanup_delete ON prospects FOR DELETE TO leadmap_regional_index_ingestor
                    USING (regional_pilot_id::text = NULLIF(current_setting('app.regional_pilot_id', true), ''));
                CREATE POLICY regional_pilot_cleanup_read ON prospect_activity FOR SELECT TO leadmap_regional_index_ingestor
                    USING (regional_pilot_id::text = NULLIF(current_setting('app.regional_pilot_id', true), ''));
                CREATE POLICY regional_pilot_cleanup_delete ON prospect_activity FOR DELETE TO leadmap_regional_index_ingestor
                    USING (regional_pilot_id::text = NULLIF(current_setting('app.regional_pilot_id', true), ''));
            END IF;
        END $$;
    """)


def downgrade() -> None:
    op.drop_table("prospect_activity")
    op.drop_table("prospects")
