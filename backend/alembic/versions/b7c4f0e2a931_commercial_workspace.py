"""Add tenant and pilot scoped commercial planning workspace.

Revision ID: b7c4f0e2a931
Revises: aa21b847c30d
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "b7c4f0e2a931"
down_revision = "aa21b847c30d"
branch_labels = None
depends_on = None


def _enable_owner_rls(table: str) -> None:
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY tenant_isolation ON {table} FOR ALL TO PUBLIC "
        "USING (user_id::text = current_setting('app.user_id', true)) "
        "WITH CHECK (user_id::text = current_setting('app.user_id', true))"
    )
    op.execute(f"REVOKE ALL ON TABLE {table} FROM PUBLIC")


def _enable_revision_rls() -> None:
    op.execute("ALTER TABLE proposal_revisions ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE proposal_revisions FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_read ON proposal_revisions FOR SELECT TO PUBLIC "
        "USING (user_id::text = current_setting('app.user_id', true))"
    )
    op.execute(
        "CREATE POLICY tenant_append ON proposal_revisions FOR INSERT TO PUBLIC "
        "WITH CHECK (user_id::text = current_setting('app.user_id', true))"
    )
    op.execute("REVOKE ALL ON TABLE proposal_revisions FROM PUBLIC")


def upgrade() -> None:
    op.add_column("prospects", sa.Column("dismissed_suggestions", postgresql.JSONB(), nullable=False,
                                         server_default=sa.text("'[]'::jsonb")))
    op.add_column("prospects", sa.Column("project_considerations", sa.Text(), nullable=False, server_default=""))
    op.drop_constraint("ck_prospect_activity_type", "prospect_activity", type_="check")
    op.create_check_constraint(
        "ck_prospect_activity_type", "prospect_activity",
        "event_type IN ('created', 'stage_changed', 'priority_changed', 'service_interests_changed', "
        "'next_action_changed', 'follow_up_changed', 'note_added', 'archived', 'restored', "
        "'commercial_preferences_changed')",
    )

    op.create_table(
        "project_plans",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("prospect_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("place_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("regional_pilot_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("content", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["prospect_id", "user_id", "place_id"],
                                ["prospects.id", "prospects.user_id", "prospects.place_id"],
                                ondelete="CASCADE", name="fk_project_plans_tenant_prospect"),
        sa.UniqueConstraint("id", "user_id", "prospect_id", "place_id", name="uq_project_plans_tenant_parent"),
        sa.CheckConstraint("version >= 1", name="ck_project_plans_version"),
        sa.CheckConstraint("jsonb_typeof(content) = 'object'", name="ck_project_plans_content_object"),
    )
    op.create_index("ix_project_plans_user_id", "project_plans", ["user_id"])
    op.create_index("ix_project_plans_tenant_updated", "project_plans", ["user_id", "prospect_id", "updated_at"])
    op.create_index("ix_project_plans_regional_pilot", "project_plans", ["regional_pilot_id"],
                    postgresql_where=sa.text("regional_pilot_id IS NOT NULL"))

    op.create_table(
        "proposals",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("prospect_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("place_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_plan_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("regional_pilot_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(180), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="draft"),
        sa.Column("content", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("pricing", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("evidence_digest", sa.String(64), nullable=False),
        sa.Column("evidence_refs", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["prospect_id", "user_id", "place_id"],
                                ["prospects.id", "prospects.user_id", "prospects.place_id"],
                                ondelete="CASCADE", name="fk_proposals_tenant_prospect"),
        sa.ForeignKeyConstraint(["project_plan_id", "user_id", "prospect_id", "place_id"],
                                ["project_plans.id", "project_plans.user_id", "project_plans.prospect_id",
                                 "project_plans.place_id"],
                                ondelete="RESTRICT", name="fk_proposals_same_tenant_plan"),
        sa.UniqueConstraint("id", "user_id", "prospect_id", "place_id", name="uq_proposals_tenant_parent"),
        sa.CheckConstraint("status IN ('draft', 'prepared')", name="ck_proposals_status"),
        sa.CheckConstraint("version >= 1", name="ck_proposals_version"),
        sa.CheckConstraint("jsonb_typeof(content) = 'object'", name="ck_proposals_content_object"),
        sa.CheckConstraint("jsonb_typeof(pricing) = 'object'", name="ck_proposals_pricing_object"),
        sa.CheckConstraint("jsonb_typeof(evidence_refs) = 'object'", name="ck_proposals_evidence_refs_object"),
    )
    op.create_index("ix_proposals_user_id", "proposals", ["user_id"])
    op.create_index("ix_proposals_tenant_updated", "proposals", ["user_id", "prospect_id", "updated_at"])
    op.create_index("ix_proposals_regional_pilot", "proposals", ["regional_pilot_id"],
                    postgresql_where=sa.text("regional_pilot_id IS NOT NULL"))

    op.create_table(
        "proposal_revisions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("proposal_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("prospect_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("place_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("regional_pilot_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("snapshot", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["proposal_id", "user_id", "prospect_id", "place_id"],
                                ["proposals.id", "proposals.user_id", "proposals.prospect_id", "proposals.place_id"],
                                ondelete="CASCADE", name="fk_proposal_revisions_tenant_proposal"),
        sa.UniqueConstraint("proposal_id", "version", name="uq_proposal_revisions_version"),
        sa.CheckConstraint("version >= 1", name="ck_proposal_revisions_version"),
        sa.CheckConstraint("jsonb_typeof(snapshot) = 'object'", name="ck_proposal_revisions_snapshot_object"),
    )
    op.create_index("ix_proposal_revisions_user_id", "proposal_revisions", ["user_id"])
    op.create_index("ix_proposal_revisions_tenant_parent", "proposal_revisions", ["user_id", "proposal_id", "version"])
    op.create_index("ix_proposal_revisions_regional_pilot", "proposal_revisions", ["regional_pilot_id"],
                    postgresql_where=sa.text("regional_pilot_id IS NOT NULL"))

    for table in ("project_plans", "proposals"):
        _enable_owner_rls(table)
        op.execute(f"""
            DO $$ BEGIN
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'leadmap_app') THEN
                    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE {table} TO leadmap_app;
                END IF;
            END $$
        """)
    _enable_revision_rls()
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'leadmap_app') THEN
                REVOKE ALL ON TABLE proposal_revisions FROM leadmap_app;
                GRANT SELECT, INSERT ON TABLE proposal_revisions TO leadmap_app;
            END IF;
        END $$
    """)
    op.execute("""
        CREATE FUNCTION leadmap_validate_commercial_pilot_scope() RETURNS trigger
        LANGUAGE plpgsql AS $$
        DECLARE parent_pilot uuid;
        BEGIN
            IF TG_TABLE_NAME = 'project_plans' THEN
                SELECT regional_pilot_id INTO parent_pilot FROM prospects
                WHERE id = NEW.prospect_id AND user_id = NEW.user_id AND place_id = NEW.place_id;
                IF NOT FOUND OR parent_pilot IS DISTINCT FROM NEW.regional_pilot_id THEN
                    RAISE EXCEPTION 'commercial_pilot_scope_mismatch';
                END IF;
            ELSIF TG_TABLE_NAME = 'proposals' THEN
                SELECT regional_pilot_id INTO parent_pilot FROM prospects
                WHERE id = NEW.prospect_id AND user_id = NEW.user_id AND place_id = NEW.place_id;
                IF NOT FOUND OR parent_pilot IS DISTINCT FROM NEW.regional_pilot_id THEN
                    RAISE EXCEPTION 'commercial_pilot_scope_mismatch';
                END IF;
                IF NEW.project_plan_id IS NOT NULL THEN
                    SELECT regional_pilot_id INTO parent_pilot FROM project_plans
                    WHERE id = NEW.project_plan_id AND user_id = NEW.user_id
                      AND prospect_id = NEW.prospect_id AND place_id = NEW.place_id;
                    IF NOT FOUND OR parent_pilot IS DISTINCT FROM NEW.regional_pilot_id THEN
                        RAISE EXCEPTION 'commercial_plan_pilot_scope_mismatch';
                    END IF;
                END IF;
            ELSIF TG_TABLE_NAME = 'proposal_revisions' THEN
                SELECT regional_pilot_id INTO parent_pilot FROM proposals
                WHERE id = NEW.proposal_id AND user_id = NEW.user_id
                  AND prospect_id = NEW.prospect_id AND place_id = NEW.place_id;
                IF NOT FOUND OR parent_pilot IS DISTINCT FROM NEW.regional_pilot_id THEN
                    RAISE EXCEPTION 'commercial_revision_pilot_scope_mismatch';
                END IF;
            END IF;
            RETURN NEW;
        END $$
    """)
    for table in ("project_plans", "proposals", "proposal_revisions"):
        op.execute(f"CREATE TRIGGER commercial_pilot_scope_guard BEFORE INSERT OR UPDATE ON {table} "
                   "FOR EACH ROW EXECUTE FUNCTION leadmap_validate_commercial_pilot_scope()")
    op.execute("""
        CREATE FUNCTION leadmap_detach_commercial_plan() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            -- The scoped pilot cleanup role may read and delete only its
            -- pilot-tagged proposals; it must not receive broad UPDATE access.
            -- Purge removes those proposals before their plans, so skip the
            -- UPDATE statement entirely when no visible reference remains.
            IF EXISTS (
                SELECT 1 FROM proposals
                WHERE project_plan_id = OLD.id AND user_id = OLD.user_id
                  AND prospect_id = OLD.prospect_id AND place_id = OLD.place_id
            ) THEN
                UPDATE proposals SET project_plan_id = NULL
                WHERE project_plan_id = OLD.id AND user_id = OLD.user_id
                  AND prospect_id = OLD.prospect_id AND place_id = OLD.place_id;
            END IF;
            RETURN OLD;
        END $$
    """)
    op.execute("CREATE TRIGGER commercial_plan_detach_proposals BEFORE DELETE ON project_plans "
               "FOR EACH ROW EXECUTE FUNCTION leadmap_detach_commercial_plan()")
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'leadmap_regional_index_ingestor') THEN
                GRANT SELECT, DELETE ON TABLE project_plans, proposals, proposal_revisions TO leadmap_regional_index_ingestor;
                CREATE POLICY regional_pilot_cleanup_read ON project_plans FOR SELECT TO leadmap_regional_index_ingestor
                    USING (regional_pilot_id::text = NULLIF(current_setting('app.regional_pilot_id', true), ''));
                CREATE POLICY regional_pilot_cleanup_delete ON project_plans FOR DELETE TO leadmap_regional_index_ingestor
                    USING (regional_pilot_id::text = NULLIF(current_setting('app.regional_pilot_id', true), ''));
                CREATE POLICY regional_pilot_cleanup_read ON proposals FOR SELECT TO leadmap_regional_index_ingestor
                    USING (regional_pilot_id::text = NULLIF(current_setting('app.regional_pilot_id', true), ''));
                CREATE POLICY regional_pilot_cleanup_delete ON proposals FOR DELETE TO leadmap_regional_index_ingestor
                    USING (regional_pilot_id::text = NULLIF(current_setting('app.regional_pilot_id', true), ''));
                CREATE POLICY regional_pilot_cleanup_read ON proposal_revisions FOR SELECT TO leadmap_regional_index_ingestor
                    USING (regional_pilot_id::text = NULLIF(current_setting('app.regional_pilot_id', true), ''));
                CREATE POLICY regional_pilot_cleanup_delete ON proposal_revisions FOR DELETE TO leadmap_regional_index_ingestor
                    USING (regional_pilot_id::text = NULLIF(current_setting('app.regional_pilot_id', true), ''));
            END IF;
        END $$
    """)


def downgrade() -> None:
    for table in ("proposal_revisions", "proposals", "project_plans"):
        op.execute(f"DROP TRIGGER IF EXISTS commercial_pilot_scope_guard ON {table}")
        op.execute(f"DROP POLICY IF EXISTS regional_pilot_cleanup_delete ON {table}")
        op.execute(f"DROP POLICY IF EXISTS regional_pilot_cleanup_read ON {table}")
    op.execute("DROP TRIGGER IF EXISTS commercial_plan_detach_proposals ON project_plans")
    op.execute("DROP FUNCTION IF EXISTS leadmap_validate_commercial_pilot_scope()")
    op.execute("DROP FUNCTION IF EXISTS leadmap_detach_commercial_plan()")
    op.drop_table("proposal_revisions")
    op.drop_table("proposals")
    op.drop_table("project_plans")
    op.drop_constraint("ck_prospect_activity_type", "prospect_activity", type_="check")
    op.create_check_constraint(
        "ck_prospect_activity_type", "prospect_activity",
        "event_type IN ('created', 'stage_changed', 'priority_changed', 'service_interests_changed', "
        "'next_action_changed', 'follow_up_changed', 'note_added', 'archived', 'restored')",
    )
    op.drop_column("prospects", "project_considerations")
    op.drop_column("prospects", "dismissed_suggestions")
