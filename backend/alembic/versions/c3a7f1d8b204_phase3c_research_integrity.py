"""Reclassify user attestations and preserve canonical website evidence."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "c3a7f1d8b204"
down_revision = "8b73e0a4c1d9"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_constraint("ck_website_investigation_status", "website_investigations", type_="check")
    op.add_column("website_investigations", sa.Column(
        "canonical_effect", sa.String(40), nullable=False, server_default="legacy_reclassified"))
    op.add_column("website_investigations", sa.Column("prior_website_url", sa.Text(), nullable=True))
    op.add_column("website_investigations", sa.Column("prior_association_status", sa.String(40), nullable=True))
    op.add_column("website_investigations", sa.Column(
        "prior_identity_evidence", postgresql.JSONB(), nullable=True))
    op.add_column("website_investigations", sa.Column(
        "replacement_authorized_by_actor", sa.Boolean(), nullable=False, server_default=sa.false()))

    # Phase 3B allowed a single authenticated user to call their own evidence
    # independently corroborated. Preserve the history while correcting its
    # authority label; it must not confer official identity on the Place row.
    op.execute("""
        UPDATE website_investigations
        SET status = CASE status
            WHEN 'independently_corroborated' THEN 'user_attested_corroboration'
            WHEN 'absence_confirmed' THEN 'user_attested_absence'
            ELSE status END,
            canonical_effect = 'legacy_reclassified'
    """)
    op.execute("""
        UPDATE places
        SET website_association_status = 'user_supplied',
            website_identity_evidence = '{"authority":"legacy_user_attestation"}'::jsonb
        WHERE website_identity_evidence->>'source' = 'user_recorded_corroboration'
    """)
    op.execute("""
        UPDATE places
        SET website = NULL, website_status = 'unknown', website_source = NULL,
            website_association_status = 'unavailable',
            website_identity_evidence = '{"authority":"legacy_user_attested_absence"}'::jsonb
        WHERE website_identity_evidence->>'source' = 'direct_business_confirmation'
    """)

    op.create_check_constraint(
        "ck_website_investigation_status", "website_investigations",
        "status IN ('user_attested_corroboration', 'user_supplied', 'awaiting_verification', "
        "'not_found_within_scope', 'unknown', 'user_attested_absence', 'social_profile_only', 'contradicted')",
    )
    op.create_check_constraint(
        "ck_website_investigation_canonical_effect", "website_investigations",
        "canonical_effect IN ('legacy_reclassified', 'no_canonical_change', 'candidate_attached', "
        "'replacement_applied', 'conflict_recorded', 'historical_only')",
    )

    op.execute("""
        CREATE FUNCTION reject_website_investigation_mutation() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            -- Preserve explicit deletion semantics of a parent Place/User for
            -- retention cleanup while rejecting direct history-row deletion.
            IF TG_OP = 'DELETE' AND pg_trigger_depth() > 1 THEN
                RETURN OLD;
            END IF;
            RAISE EXCEPTION 'website investigation history is append-only';
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER website_investigations_append_only
        BEFORE UPDATE OR DELETE ON website_investigations
        FOR EACH ROW EXECUTE FUNCTION reject_website_investigation_mutation()
    """)


def downgrade():
    op.execute("DROP TRIGGER IF EXISTS website_investigations_append_only ON website_investigations")
    op.execute("DROP FUNCTION IF EXISTS reject_website_investigation_mutation()")
    op.drop_constraint("ck_website_investigation_canonical_effect", "website_investigations", type_="check")
    op.drop_constraint("ck_website_investigation_status", "website_investigations", type_="check")
    op.execute("""
        UPDATE website_investigations
        SET status = CASE status
            WHEN 'user_attested_corroboration' THEN 'independently_corroborated'
            WHEN 'user_attested_absence' THEN 'absence_confirmed'
            ELSE status END
    """)
    op.create_check_constraint(
        "ck_website_investigation_status", "website_investigations",
        "status IN ('source_provided', 'independently_corroborated', 'user_supplied', "
        "'awaiting_verification', 'not_found_within_scope', 'unknown', 'absence_confirmed', 'social_profile_only')",
    )
    op.drop_column("website_investigations", "replacement_authorized_by_actor")
    op.drop_column("website_investigations", "prior_identity_evidence")
    op.drop_column("website_investigations", "prior_association_status")
    op.drop_column("website_investigations", "prior_website_url")
    op.drop_column("website_investigations", "canonical_effect")
