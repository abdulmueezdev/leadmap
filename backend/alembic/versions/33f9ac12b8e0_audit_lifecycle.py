"""Record website-audit delivery and ownership timestamps."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision = "33f9ac12b8e0"
down_revision = "72c6d40e3ab1"
branch_labels = None
depends_on = None


def upgrade():
    for name in ("dispatched_at", "received_at", "heartbeat_at"):
        op.add_column("website_audits", sa.Column(name, sa.DateTime(), nullable=True))
    op.add_column("website_audits", sa.Column("attempt_id", UUID(as_uuid=True), nullable=True))


def downgrade():
    for name in ("attempt_id", "heartbeat_at", "received_at", "dispatched_at"):
        op.drop_column("website_audits", name)
