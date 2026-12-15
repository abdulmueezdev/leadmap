"""Distinguish a verified missing website from provider unknowns.

Revision ID: f2571c8d0a31
Revises: e7ac1b60d29f
"""

from alembic import op
import sqlalchemy as sa

revision = "f2571c8d0a31"
down_revision = "e7ac1b60d29f"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "places",
        sa.Column("website_status", sa.String(), nullable=True),
    )
    # This revision follows forced tenant RLS. The table owner can perform
    # this data migration only while FORCE is disabled; transactional DDL keeps
    # that brief migration state invisible until the whole revision commits.
    op.execute("ALTER TABLE places NO FORCE ROW LEVEL SECURITY")
    op.execute(
        "UPDATE places SET website_status = CASE "
        "WHEN website IS NOT NULL AND website <> '' THEN 'present' "
        "ELSE 'unknown' END"
    )
    op.alter_column(
        "places",
        "website_status",
        existing_type=sa.String(),
        nullable=False,
        server_default="unknown",
    )
    op.execute("ALTER TABLE places FORCE ROW LEVEL SECURITY")
    op.create_check_constraint(
        "ck_places_website_status",
        "places",
        "website_status IN ('absent', 'present', 'unknown')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_places_website_status", "places", type_="check")
    op.drop_column("places", "website_status")
