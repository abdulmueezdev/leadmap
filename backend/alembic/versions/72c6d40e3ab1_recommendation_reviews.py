"""Keep commercial decisions separate from owner assessments, under existing forced RLS."""
from alembic import op
import sqlalchemy as sa

revision = "72c6d40e3ab1"
down_revision = "4c6a82d91f30"
branch_labels = None
depends_on = None
TABLE = "website_recommendations"


def upgrade():
    # Legacy recommendations remain explicitly unclassified.
    for column in (
        sa.Column("classification", sa.String(32)),
        sa.Column("observation", sa.Text()),
        sa.Column("human_verification_required", sa.Boolean()),
        sa.Column("review_state", sa.String(12)),
        sa.Column("review_reason", sa.String(500)),
        sa.Column("reviewed_at", sa.DateTime()),
    ):
        op.add_column(TABLE, column)
    op.create_check_constraint("ck_recommendation_class", TABLE,
        "classification IS NULL OR classification IN ('evidence_supported', 'requires_verification', 'minor_improvement')")
    op.create_check_constraint("ck_recommendation_review", TABLE,
        "(review_state IS NULL AND review_reason IS NULL AND reviewed_at IS NULL) OR "
        "(review_state IS NOT NULL AND review_state IN ('confirmed','dismissed') AND review_reason IS NOT NULL "
        "AND length(btrim(review_reason)) > 0 AND reviewed_at IS NOT NULL)")


def downgrade():
    for constraint in ("ck_recommendation_review", "ck_recommendation_class"):
        op.drop_constraint(constraint, TABLE, type_="check")
    for column in ("reviewed_at", "review_reason", "review_state", "human_verification_required", "observation", "classification"):
        op.drop_column(TABLE, column)
