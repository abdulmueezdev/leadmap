"""Persist opportunity search intent and append-only website research."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "8b73e0a4c1d9"
down_revision = "64e052a19c3b"
branch_labels = None
depends_on = None


def upgrade():
    op.create_unique_constraint("uq_places_id_user", "places", ["id", "user_id"])
    op.add_column("search_sessions", sa.Column("opportunity_intent", postgresql.JSONB(), nullable=True))
    op.add_column("search_sessions", sa.Column("opportunity_profile_id", postgresql.UUID(), nullable=True))
    op.create_foreign_key(
        "fk_search_sessions_opportunity_profile", "search_sessions", "qualification_profiles",
        ["opportunity_profile_id", "user_id"], ["id", "user_id"], ondelete="RESTRICT",
    )
    op.create_table(
        "website_investigations",
        sa.Column("id", postgresql.UUID(), nullable=False),
        sa.Column("user_id", postgresql.UUID(), nullable=False),
        sa.Column("place_id", postgresql.UUID(), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("candidate_website_url", sa.Text(), nullable=True),
        sa.Column("search_scope", sa.Text(), nullable=False),
        sa.Column("sources_checked", postgresql.JSONB(), server_default="[]", nullable=False),
        sa.Column("verification_method", sa.String(length=40), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("remaining_uncertainty", sa.Text(), nullable=False),
        sa.Column("checked_at", sa.DateTime(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["place_id", "user_id"], ["places.id", "places.user_id"],
                                ondelete="CASCADE", name="fk_website_investigation_tenant_place"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "user_id", name="uq_website_investigations_tenant"),
        sa.CheckConstraint(
            "status IN ('source_provided', 'independently_corroborated', 'user_supplied', "
            "'awaiting_verification', 'not_found_within_scope', 'unknown', "
            "'absence_confirmed', 'social_profile_only')",
            name="ck_website_investigation_status",
        ),
    )
    op.create_index("ix_website_investigations_user_id", "website_investigations", ["user_id"])
    op.create_index("ix_website_investigation_place_time", "website_investigations",
                    ["user_id", "place_id", "created_at"])
    predicate = "user_id = NULLIF(current_setting('app.user_id', true), '')::uuid"
    op.execute("ALTER TABLE website_investigations ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE website_investigations FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON website_investigations FOR ALL TO PUBLIC "
        f"USING ({predicate}) WITH CHECK ({predicate})"
    )


def downgrade():
    op.drop_table("website_investigations")
    op.drop_constraint("fk_search_sessions_opportunity_profile", "search_sessions", type_="foreignkey")
    op.drop_column("search_sessions", "opportunity_profile_id")
    op.drop_column("search_sessions", "opportunity_intent")
    op.drop_constraint("uq_places_id_user", "places", type_="unique")
