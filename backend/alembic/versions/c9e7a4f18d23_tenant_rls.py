"""Enforce tenant ownership in PostgreSQL with row-level security.

Revision ID: c9e7a4f18d23
Revises: f84c3d9a1e20
"""

from alembic import op

revision = "c9e7a4f18d23"
down_revision = "f84c3d9a1e20"
branch_labels = None
depends_on = None

IDENTITY = "current_setting('app.user_id', true)"

POLICIES = {
    "users": f"id::text = {IDENTITY}",
    "settings": f"user_id::text = {IDENTITY}",
    "rule_sets": f"user_id::text = {IDENTITY}",
    "search_sessions": f"user_id::text = {IDENTITY}",
    "places": f"user_id::text = {IDENTITY}",
    "campaigns": f"user_id::text = {IDENTITY}",
    "suppression_entries": f"user_id::text = {IDENTITY}",
    "export_jobs": f"user_id::text = {IDENTITY}",
    "audit_logs": f"user_id::text = {IDENTITY}",
    "outreach_drafts": (
        f"user_id::text = {IDENTITY} AND EXISTS ("
        "SELECT 1 FROM places p WHERE p.id = outreach_drafts.place_id "
        f"AND p.user_id::text = {IDENTITY})"
    ),
    "rules": (
        "EXISTS (SELECT 1 FROM rule_sets rs WHERE rs.id = rules.rule_set_id "
        f"AND rs.user_id::text = {IDENTITY})"
    ),
    "enrichment_results": (
        "EXISTS (SELECT 1 FROM places p WHERE p.id = enrichment_results.place_id "
        f"AND p.user_id::text = {IDENTITY})"
    ),
    "lead_scores": (
        "EXISTS (SELECT 1 FROM places p WHERE p.id = lead_scores.place_id "
        f"AND p.user_id::text = {IDENTITY}) AND (lead_scores.rule_set_id IS NULL OR "
        "EXISTS (SELECT 1 FROM rule_sets rs WHERE rs.id = lead_scores.rule_set_id "
        f"AND rs.user_id::text = {IDENTITY}))"
    ),
    "campaign_leads": (
        "EXISTS (SELECT 1 FROM campaigns c WHERE c.id = campaign_leads.campaign_id "
        f"AND c.user_id::text = {IDENTITY}) AND EXISTS (SELECT 1 FROM places p "
        "WHERE p.id = campaign_leads.place_id "
        f"AND p.user_id::text = {IDENTITY})"
    ),
    "search_session_places": (
        "EXISTS (SELECT 1 FROM search_sessions s WHERE s.id = search_session_places.session_id "
        f"AND s.user_id::text = {IDENTITY}) AND EXISTS (SELECT 1 FROM places p "
        "WHERE p.id = search_session_places.place_id "
        f"AND p.user_id::text = {IDENTITY})"
    ),
}


def upgrade() -> None:
    for table, predicate in POLICIES.items():
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY tenant_isolation ON {table} "
            f"FOR ALL TO PUBLIC USING ({predicate}) WITH CHECK ({predicate})"
        )


def downgrade() -> None:
    for table in reversed(tuple(POLICIES)):
        op.execute(f"DROP POLICY tenant_isolation ON {table}")
        op.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
