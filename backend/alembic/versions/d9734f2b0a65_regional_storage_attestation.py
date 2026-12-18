"""Store admin-only resolved-volume evidence for the regional index writer.

Revision ID: d9734f2b0a65
Revises: b4f8c2d9136a
"""

from alembic import op
import sqlalchemy as sa


revision = "d9734f2b0a65"
down_revision = "b4f8c2d9136a"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "regional_storage_attestations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("data_directory", sa.Text(), nullable=False),
        sa.Column("volume_uuid", sa.String(80), nullable=False),
        sa.Column("device_identifier", sa.String(80), nullable=False),
        sa.Column("device_number", sa.BigInteger(), nullable=False),
        sa.Column("filevault_enabled", sa.Boolean(), nullable=False),
        sa.Column("internal_apfs", sa.Boolean(), nullable=False),
        sa.Column("paths_verified", sa.Boolean(), nullable=False),
        sa.Column("retention_copy_verified", sa.Boolean(), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("id = 1", name="ck_regional_storage_attestation_singleton"),
    )
    op.execute("REVOKE ALL ON TABLE regional_storage_attestations FROM PUBLIC")
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'leadmap_regional_storage_attestor') THEN
                GRANT SELECT ON TABLE regional_storage_attestations TO leadmap_regional_storage_attestor;
            END IF;
        END $$;
    """)


def downgrade():
    op.execute("DROP FUNCTION IF EXISTS public.leadmap_regional_storage_verified()")
    op.drop_table("regional_storage_attestations")
