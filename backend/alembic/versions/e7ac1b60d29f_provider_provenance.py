"""Track provider provenance for place records.

Revision ID: e7ac1b60d29f
Revises: c9e7a4f18d23
"""

from alembic import op
import sqlalchemy as sa

revision = "e7ac1b60d29f"
down_revision = "c9e7a4f18d23"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "places",
        sa.Column("source_provider", sa.String(), server_default="google_places", nullable=False),
    )
    op.drop_constraint("uq_places_user_google_place", "places", type_="unique")
    op.create_unique_constraint(
        "uq_places_user_provider_record",
        "places",
        ["user_id", "source_provider", "google_place_id"],
    )
    op.alter_column("places", "source_provider", server_default=None)


def downgrade() -> None:
    op.drop_constraint("uq_places_user_provider_record", "places", type_="unique")
    op.create_unique_constraint(
        "uq_places_user_google_place", "places", ["user_id", "google_place_id"]
    )
    op.drop_column("places", "source_provider")
