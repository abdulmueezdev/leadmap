"""Persist tenant-owned Phase 3 qualification history, review and batch work."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "64e052a19c3b"
down_revision = "33f9ac12b8e0"
branch_labels = None
depends_on = None


def identity():
    return (
        sa.Column("id", UUID(), primary_key=True),
        sa.Column("user_id", UUID(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
    )


def upgrade():
    op.create_table(
        "qualification_profiles", *identity(),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("config", JSONB(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("id", "user_id", name="uq_qualification_profiles_tenant"),
    )
    op.create_index("ix_qualification_profiles_user_id", "qualification_profiles", ["user_id"])
    op.create_table(
        "qualification_results", *identity(),
        sa.Column("profile_id", UUID(), nullable=False),
        sa.Column("place_id", UUID(), sa.ForeignKey("places.id", ondelete="CASCADE"), nullable=False),
        sa.Column("audit_id", UUID()),
        sa.Column("model_version", sa.String(30), nullable=False),
        sa.Column("profile_revision", sa.Integer(), nullable=False),
        sa.Column("input_digest", sa.String(64), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("priority", sa.Integer()),
        sa.Column("result", JSONB(), nullable=False),
        sa.Column("calculated_at", sa.DateTime(), nullable=False),
        sa.Column("expires_at", sa.DateTime()),
        sa.ForeignKeyConstraint(["profile_id", "user_id"], ["qualification_profiles.id", "qualification_profiles.user_id"],
                                ondelete="CASCADE", name="fk_qualification_results_profile"),
        sa.UniqueConstraint("id", "user_id", name="uq_qualification_results_tenant"),
        sa.UniqueConstraint("user_id", "profile_id", "place_id", "input_digest", name="uq_qualification_result_input"),
        sa.CheckConstraint("priority BETWEEN 0 AND 100 AND status = 'qualified' OR priority IS NULL",
                           name="ck_qualification_priority_eligible"),
    )
    op.create_index("ix_qualification_profile_place_history", "qualification_results",
                    ["user_id", "profile_id", "place_id", "calculated_at"])
    op.create_table(
        "qualification_reviews", *identity(),
        sa.Column("result_id", UUID(), nullable=False),
        sa.Column("service", sa.String(80), nullable=False),
        sa.Column("state", sa.String(20), nullable=False),
        sa.Column("reason", sa.String(500), nullable=False),
        sa.Column("observation", sa.String(500)),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["result_id", "user_id"], ["qualification_results.id", "qualification_results.user_id"],
                                ondelete="CASCADE", name="fk_qualification_reviews_result"),
        sa.CheckConstraint("state IN ('confirmed', 'dismissed', 'research')", name="ck_qualification_review_state"),
    )
    op.create_index("ix_qualification_review_lookup", "qualification_reviews", ["user_id", "result_id", "created_at"])
    op.create_table(
        "qualification_batches", *identity(),
        sa.Column("profile_id", UUID(), nullable=False),
        sa.Column("profile_revision", sa.Integer(), nullable=False),
        sa.Column("request_key", UUID(), nullable=False),
        sa.Column("place_ids", JSONB(), nullable=False),
        sa.Column("items", JSONB(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("cancel_requested", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("started_at", sa.DateTime()),
        sa.Column("completed_at", sa.DateTime()),
        sa.Column("error_code", sa.String(50)),
        sa.ForeignKeyConstraint(["profile_id", "user_id"], ["qualification_profiles.id", "qualification_profiles.user_id"],
                                ondelete="CASCADE", name="fk_qualification_batches_profile"),
        sa.UniqueConstraint("user_id", "request_key", name="uq_qualification_batch_request"),
        sa.CheckConstraint("status IN ('pending', 'running', 'completed', 'failed', 'cancelled')",
                           name="ck_qualification_batch_status"),
    )
    op.create_index("ix_qualification_batches_user_id", "qualification_batches", ["user_id"])
    for table in ("qualification_profiles", "qualification_results", "qualification_reviews", "qualification_batches"):
        predicate = "user_id = NULLIF(current_setting('app.user_id', true), '')::uuid"
        if table == "qualification_results":
            predicate += " AND EXISTS (SELECT 1 FROM places p WHERE p.id = place_id AND p.user_id = qualification_results.user_id)"
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY tenant_isolation ON {table} FOR ALL TO PUBLIC "
                   f"USING ({predicate}) WITH CHECK ({predicate})")


def downgrade():
    for table in ("qualification_batches", "qualification_reviews", "qualification_results", "qualification_profiles"):
        op.drop_table(table)
