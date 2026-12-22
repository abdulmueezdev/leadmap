import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Boolean, DateTime, Index, Integer, BigInteger, Float, ForeignKey, ForeignKeyConstraint, LargeBinary, Text, Table, UniqueConstraint, CheckConstraint, text
from sqlalchemy.dialects.postgresql import ARRAY, UUID, JSONB
from sqlalchemy.orm import relationship
from app.core.database import Base

search_session_places = Table(
    "search_session_places",
    Base.metadata,
    Column("session_id", UUID(as_uuid=True), ForeignKey("search_sessions.id", ondelete="CASCADE"), primary_key=True),
    Column("place_id", UUID(as_uuid=True), ForeignKey("places.id", ondelete="CASCADE"), primary_key=True),
    Column("created_at", DateTime, default=datetime.utcnow, nullable=False),
)


class RegionalStorageAttestation(Base):
    """Admin-only evidence used by the local operator's boolean SQL gate."""
    __tablename__ = "regional_storage_attestations"
    __table_args__ = (
        CheckConstraint("id = 1", name="ck_regional_storage_attestation_singleton"),
    )

    id = Column(Integer, primary_key=True, default=1)
    data_directory = Column(Text, nullable=False)
    volume_uuid = Column(String(80), nullable=False)
    device_identifier = Column(String(80), nullable=False)
    device_number = Column(BigInteger, nullable=False)
    filevault_enabled = Column(Boolean, nullable=False)
    internal_apfs = Column(Boolean, nullable=False)
    paths_verified = Column(Boolean, nullable=False)
    retention_copy_verified = Column(Boolean, nullable=False)
    verified_at = Column(DateTime(timezone=True), nullable=False)


class RegionalIndexRevision(Base):
    """A source-filtered, immutable regional provider index revision."""
    __tablename__ = "regional_index_revisions"
    __table_args__ = (
        CheckConstraint("location_id = 'lahore_pk'", name="ck_regional_index_revision_lahore_only"),
        CheckConstraint("status IN ('building', 'active', 'rollback', 'expired', 'failed')",
                        name="ck_regional_index_revision_status"),
        CheckConstraint("record_count >= 0 AND candidate_count >= 0 AND policy_rejected >= 0 AND duplicates_removed >= 0",
                        name="ck_regional_index_revision_counts"),
        Index("ix_regional_index_revisions_location_status", "location_id", "status", "created_at"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    location_id = Column(String(40), nullable=False)
    source_provider = Column(String(40), nullable=False, default="overture_places", server_default="overture_places")
    source_data_version = Column(String(40), nullable=False)
    source_schema_version = Column(String(40), nullable=False)
    status = Column(String(20), nullable=False, default="building", server_default="building")
    record_count = Column(Integer, nullable=False, default=0, server_default="0")
    candidate_count = Column(Integer, nullable=False, default=0, server_default="0")
    policy_rejected = Column(Integer, nullable=False, default=0, server_default="0")
    duplicates_removed = Column(Integer, nullable=False, default=0, server_default="0")
    manifest_sha256 = Column(String(64), nullable=True)
    manifest = Column(JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb"))
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow, server_default=text("now()"))
    activated_at = Column(DateTime, nullable=True)
    rollback_expires_at = Column(DateTime, nullable=True)


class RegionalIndexControl(Base):
    """Single pilot clock and active/rollback pointers for each approved area."""
    __tablename__ = "regional_index_controls"
    __table_args__ = (
        CheckConstraint("location_id = 'lahore_pk'", name="ck_regional_index_control_lahore_only"),
        CheckConstraint("status IN ('active', 'expired', 'shutdown')", name="ck_regional_index_control_status"),
        CheckConstraint("pilot_expires_at IS NULL OR pilot_started_at IS NOT NULL",
                        name="ck_regional_index_control_pilot_clock"),
    )

    location_id = Column(String(40), primary_key=True)
    pilot_id = Column(UUID(as_uuid=True), nullable=False, unique=True, default=uuid.uuid4)
    current_revision_id = Column(UUID(as_uuid=True), ForeignKey("regional_index_revisions.id", ondelete="SET NULL"), nullable=True)
    previous_revision_id = Column(UUID(as_uuid=True), ForeignKey("regional_index_revisions.id", ondelete="SET NULL"), nullable=True)
    status = Column(String(20), nullable=False, default="active", server_default="active")
    pilot_started_at = Column(DateTime, nullable=True)
    pilot_expires_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow, server_default=text("now()"))
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow,
                        server_default=text("now()"))


class RegionalIndexEntry(Base):
    """Shared provider fields only; tenant research remains in tenant tables."""
    __tablename__ = "regional_index_entries"
    __table_args__ = (
        CheckConstraint("country = 'Pakistan'", name="ck_regional_index_entry_country"),
        CheckConstraint("latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180",
                        name="ck_regional_index_entry_coordinates"),
        CheckConstraint("website_status IN ('present', 'unknown')", name="ck_regional_index_entry_website_status"),
        CheckConstraint("operating_status IN ('open', 'temporarily_closed', 'unknown')",
                        name="ck_regional_index_entry_operating_status"),
        Index("ix_regional_index_entries_scope", "revision_id", "country", "city"),
        Index("ix_regional_index_entries_location", "revision_id", "latitude", "longitude"),
        Index("ix_regional_index_entries_primary_category", "revision_id", "primary_category"),
        Index("ix_regional_index_entries_category_terms", "category_terms", postgresql_using="gin"),
    )

    revision_id = Column(UUID(as_uuid=True), ForeignKey("regional_index_revisions.id", ondelete="CASCADE"), primary_key=True)
    external_provider_id = Column(String(255), primary_key=True)
    name = Column(Text, nullable=False)
    formatted_address = Column(Text, nullable=True)
    city = Column(String(120), nullable=False, default="Lahore", server_default="Lahore")
    country = Column(String(80), nullable=False, default="Pakistan", server_default="Pakistan")
    phone = Column(String(80), nullable=True)
    phone_candidates = Column(ARRAY(String), nullable=False, default=list, server_default="{}")
    phone_source_provenance = Column(JSONB, nullable=False, default=list, server_default="[]")
    website = Column(Text, nullable=True)
    website_candidates = Column(ARRAY(Text), nullable=False, default=list, server_default="{}")
    website_source_provenance = Column(JSONB, nullable=False, default=list, server_default="[]")
    website_status = Column(String(20), nullable=False, default="unknown", server_default="unknown")
    primary_category = Column(String(120), nullable=False)
    secondary_categories = Column(ARRAY(String), nullable=False, default=list, server_default="{}")
    category_terms = Column(ARRAY(String), nullable=False, default=list, server_default="{}")
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    provider_confidence = Column(Float, nullable=True)
    operating_status = Column(String(30), nullable=False, default="unknown", server_default="unknown")
    source_provenance = Column(JSONB, nullable=False)
    applicable_licenses = Column(JSONB, nullable=False)
    license_id = Column(String(255), nullable=False)
    attribution = Column(Text, nullable=False)
    field_states = Column(JSONB, nullable=False)
    collected_at = Column(DateTime, nullable=False, default=datetime.utcnow, server_default=text("now()"))
    record_sha256 = Column(String(64), nullable=False)

class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String, unique=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    settings = relationship("Settings", back_populates="user", uselist=False)
    rule_sets = relationship("RuleSet", back_populates="user")
    search_sessions = relationship("SearchSession", back_populates="user")
    places = relationship("Place", back_populates="user")
    campaigns = relationship("Campaign", back_populates="user")


class Settings(Base):
    __tablename__ = "settings"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    google_api_key_encrypted = Column(String, nullable=True)
    niche = Column(String, nullable=True)
    target_city = Column(String, nullable=True)
    mock_data_mode = Column(Boolean, default=False, nullable=False)
    score_display_minimum = Column(Integer, default=40)
    high_intent_threshold = Column(Integer, default=70)
    default_max_results = Column(Integer, default=20, nullable=False)
    outreach_tone = Column(String, default="friendly_professional")
    outreach_signature = Column(Text, nullable=True)
    user_first_name = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", back_populates="settings")


class RuleSet(Base):
    __tablename__ = "rule_sets"
    __table_args__ = (Index("uq_rule_sets_one_default_per_user", "user_id", unique=True, postgresql_where=text("is_default IS TRUE")),)

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    name = Column(String, nullable=False)
    niche = Column(String, nullable=True)
    is_default = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", back_populates="rule_sets")
    rules = relationship("Rule", back_populates="rule_set", cascade="all, delete-orphan")


class SearchSession(Base):
    __tablename__ = "search_sessions"
    __table_args__ = (
        ForeignKeyConstraint(["opportunity_profile_id", "user_id"],
                             ["qualification_profiles.id", "qualification_profiles.user_id"],
                             ondelete="RESTRICT", name="fk_search_sessions_opportunity_profile"),
        Index("ix_search_sessions_regional_pilot", "regional_pilot_id",
              postgresql_where=text("regional_pilot_id IS NOT NULL")),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    rule_set_id = Column(UUID(as_uuid=True), ForeignKey("rule_sets.id", ondelete="SET NULL"), nullable=True)
    status = Column(String, default="pending", nullable=False)
    query = Column(String, nullable=False)
    city = Column(String, nullable=False)
    max_results = Column(Integer, default=20, nullable=False)
    mock_data_mode = Column(Boolean, default=False, nullable=False)
    provider = Column(String, default="google_places", nullable=False)
    category = Column(String, nullable=True)
    location_id = Column(String, nullable=True)
    opportunity_intent = Column(JSONB, nullable=True)
    opportunity_profile_id = Column(UUID(as_uuid=True), nullable=True)
    provider_metadata = Column(JSONB, nullable=True)
    regional_pilot_id = Column(UUID(as_uuid=True), nullable=True)
    cancel_requested = Column(Boolean, default=False, nullable=False)
    error_code = Column(String, nullable=True)
    rule_snapshot = Column(JSONB, nullable=True)
    places_fetched = Column(Integer, default=0, nullable=False)
    places_enriched = Column(Integer, default=0, nullable=False)
    places_scored = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)

    user = relationship("User", back_populates="search_sessions")
    places = relationship("Place", secondary=search_session_places, back_populates="search_sessions")


class Rule(Base):
    __tablename__ = "rules"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    rule_set_id = Column(UUID(as_uuid=True), ForeignKey("rule_sets.id", ondelete="CASCADE"), nullable=False)
    name = Column(String, nullable=False)
    type = Column(String, nullable=False)  # boolean, threshold, keyword, category
    field = Column(String, nullable=False)
    operator = Column(String, nullable=False)
    value = Column(String, nullable=True)
    weight = Column(Integer, default=0)
    is_enabled = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    rule_set = relationship("RuleSet", back_populates="rules")


class Place(Base):
    __tablename__ = "places"
    __table_args__ = (
        UniqueConstraint("user_id", "source_provider", "google_place_id", name="uq_places_user_provider_record"),
        Index("uq_places_user_provider_external", "user_id", "source_provider", "external_provider_id", unique=True, postgresql_where=text("external_provider_id IS NOT NULL")),
        UniqueConstraint("id", "user_id", name="uq_places_id_user"),
        CheckConstraint("website_status IN ('absent', 'present', 'unknown')", name="ck_places_website_status"),
        Index("ix_places_regional_pilot", "regional_pilot_id",
              postgresql_where=text("regional_pilot_id IS NOT NULL")),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    # Kept as a nullable compatibility field for legacy clients. New identities
    # use provider-qualified external_provider_id.
    google_place_id = Column(String, nullable=True, index=True)
    source_provider = Column(String, nullable=False, default="google_places")
    external_provider_id = Column(String, nullable=True)
    regional_pilot_id = Column(UUID(as_uuid=True), nullable=True)
    name = Column(String, nullable=False)
    formatted_address = Column(String, nullable=True)
    city = Column(String, nullable=True)
    country = Column(String, nullable=True)
    phone = Column(String, nullable=True)
    website = Column(String, nullable=True)
    website_status = Column(String, nullable=False, default="unknown", server_default="unknown")
    website_source = Column(String, nullable=True)
    website_association_status = Column(String, nullable=False, default="unavailable", server_default="unavailable")
    website_identity_evidence = Column(JSONB, nullable=False, default=dict, server_default="{}")
    website_associated_at = Column(DateTime, nullable=True)
    rating = Column(Float, nullable=True)
    user_ratings_total = Column(Integer, nullable=True)
    place_types = Column(JSONB, nullable=True)
    primary_category = Column(String, nullable=True)
    secondary_categories = Column(JSONB, nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    provider_confidence = Column(Float, nullable=True)
    operating_status = Column(String, nullable=False, default="unknown", server_default="unknown")
    source_data_version = Column(String, nullable=True)
    source_provenance = Column(JSONB, nullable=True)
    applicable_licenses = Column(JSONB, nullable=True)
    license_id = Column(String, nullable=True)
    attribution = Column(Text, nullable=True)
    retention_allowed = Column(Boolean, nullable=False, default=False, server_default=text("false"))
    analysis_allowed = Column(Boolean, nullable=False, default=False, server_default=text("false"))
    export_allowed = Column(Boolean, nullable=False, default=False, server_default=text("false"))
    field_states = Column(JSONB, nullable=True)
    collected_at = Column(DateTime, nullable=True)
    website_inspected_at = Column(DateTime, nullable=True)
    status = Column(String, default="new", nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="places")
    enrichment = relationship("EnrichmentResult", back_populates="place", uselist=False, cascade="all, delete-orphan")
    scores = relationship("LeadScore", back_populates="place", cascade="all, delete-orphan")
    outreach_drafts = relationship("OutreachDraft", back_populates="place")
    campaign_leads = relationship("CampaignLead", back_populates="place")
    search_sessions = relationship("SearchSession", secondary=search_session_places, back_populates="places")
    website_audits = relationship("WebsiteAudit", back_populates="place", cascade="all, delete-orphan")


class WebsiteInvestigation(Base):
    __tablename__ = "website_investigations"
    __table_args__ = (
        ForeignKeyConstraint(["place_id", "user_id"], ["places.id", "places.user_id"],
                             ondelete="CASCADE", name="fk_website_investigation_tenant_place"),
        CheckConstraint(
            "status IN ('user_attested_corroboration', 'user_supplied', 'awaiting_verification', "
            "'not_found_within_scope', 'unknown', 'user_attested_absence', 'social_profile_only', 'contradicted')",
            name="ck_website_investigation_status",
        ),
        CheckConstraint(
            "canonical_effect IN ('legacy_reclassified', 'no_canonical_change', 'candidate_attached', "
            "'replacement_applied', 'conflict_recorded', 'historical_only')",
            name="ck_website_investigation_canonical_effect",
        ),
        UniqueConstraint("id", "user_id", name="uq_website_investigations_tenant"),
        Index("ix_website_investigation_place_time", "user_id", "place_id", "created_at"),
    )
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    place_id = Column(UUID(as_uuid=True), nullable=False)
    status = Column(String(40), nullable=False)
    canonical_effect = Column(String(40), nullable=False, default="no_canonical_change",
                              server_default="no_canonical_change")
    candidate_website_url = Column(Text, nullable=True)
    prior_website_url = Column(Text, nullable=True)
    prior_association_status = Column(String(40), nullable=True)
    prior_identity_evidence = Column(JSONB, nullable=True)
    replacement_authorized_by_actor = Column(Boolean, nullable=False, default=False, server_default=text("false"))
    search_scope = Column(Text, nullable=False)
    sources_checked = Column(JSONB, nullable=False, default=list, server_default="[]")
    verification_method = Column(String(40), nullable=False)
    rationale = Column(Text, nullable=False)
    remaining_uncertainty = Column(Text, nullable=False)
    checked_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class WebsiteAudit(Base):
    __tablename__ = "website_audits"
    __table_args__ = (
        CheckConstraint("status IN ('pending', 'running', 'completed', 'partial', 'failed', 'cancelled')", name="ck_website_audits_status"),
        CheckConstraint("identity_status IN ('verified_official', 'candidate_uncertain')", name="ck_website_audits_identity_status"),
        CheckConstraint("identity_confidence IN ('high', 'medium', 'low')", name="ck_website_audits_identity_confidence"),
        UniqueConstraint("id", "user_id", name="uq_website_audits_id_user"),
        UniqueConstraint("id", "user_id", "place_id", name="uq_website_audits_id_user_place"),
        Index("ix_website_audits_user_created", "user_id", "created_at"),
        Index("ix_website_audits_place_created", "place_id", "created_at"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    place_id = Column(UUID(as_uuid=True), ForeignKey("places.id", ondelete="CASCADE"), nullable=False)
    previous_audit_id = Column(UUID(as_uuid=True), ForeignKey("website_audits.id", ondelete="SET NULL"), nullable=True)
    status = Column(String, nullable=False, default="pending", server_default="pending")
    cancel_requested = Column(Boolean, nullable=False, default=False, server_default="false")
    progress_current = Column(Integer, nullable=False, default=0, server_default="0")
    progress_total = Column(Integer, nullable=False, default=0, server_default="0")
    task_id = Column(String, nullable=True)
    dispatched_at = Column(DateTime, nullable=True)
    received_at = Column(DateTime, nullable=True)
    heartbeat_at = Column(DateTime, nullable=True)
    attempt_id = Column(UUID(as_uuid=True), nullable=True)
    website_url = Column(String, nullable=True)
    website_source = Column(String, nullable=True)
    identity_status = Column(String, nullable=False, default="candidate_uncertain", server_default="candidate_uncertain")
    identity_confidence = Column(String, nullable=False, default="low", server_default="low")
    identity_evidence = Column(JSONB, nullable=False, default=list, server_default="[]")
    analyzer_versions = Column(JSONB, nullable=False, default=dict, server_default="{}")
    analyzer_status = Column(JSONB, nullable=False, default=dict, server_default="{}")
    metrics = Column(JSONB, nullable=False, default=dict, server_default="{}")
    error_code = Column(String, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)

    place = relationship("Place", back_populates="website_audits")
    pages = relationship("WebsiteAuditPage", back_populates="audit", cascade="all, delete-orphan", order_by="WebsiteAuditPage.ordinal")
    findings = relationship("WebsiteFinding", back_populates="audit", cascade="all, delete-orphan", order_by="WebsiteFinding.created_at")
    contacts = relationship("WebsiteContact", back_populates="audit", cascade="all, delete-orphan", order_by="WebsiteContact.contact_type")
    recommendations = relationship("WebsiteRecommendation", back_populates="audit", cascade="all, delete-orphan", order_by="WebsiteRecommendation.service_category")


class WebsiteAuditPage(Base):
    __tablename__ = "website_audit_pages"
    __table_args__ = (
        ForeignKeyConstraint(["audit_id", "user_id"], ["website_audits.id", "website_audits.user_id"], ondelete="CASCADE", name="fk_website_audit_pages_tenant_audit"),
        UniqueConstraint("audit_id", "page_url", name="uq_website_audit_page_url"),
        Index("ix_website_audit_pages_audit_ordinal", "audit_id", "ordinal"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    audit_id = Column(UUID(as_uuid=True), nullable=False)
    ordinal = Column(Integer, nullable=False)
    page_role = Column(String, nullable=False)
    page_url = Column(String, nullable=False)
    final_url = Column(String, nullable=True)
    outcome = Column(String, nullable=False)
    http_status = Column(Integer, nullable=True)
    redirect_count = Column(Integer, nullable=False, default=0)
    content_type = Column(String, nullable=True)
    response_time_ms = Column(Integer, nullable=True)
    response_bytes = Column(Integer, nullable=True)
    tls_verified = Column(Boolean, nullable=True)
    robots_allowed = Column(Boolean, nullable=True)
    inspected_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    audit = relationship("WebsiteAudit", back_populates="pages")


class WebsiteFinding(Base):
    __tablename__ = "website_findings"
    __table_args__ = (
        ForeignKeyConstraint(["audit_id", "user_id", "place_id"], ["website_audits.id", "website_audits.user_id", "website_audits.place_id"], ondelete="CASCADE", name="fk_website_findings_tenant_audit_place"),
        UniqueConstraint("audit_id", "finding_key", name="uq_website_findings_audit_key"),
        CheckConstraint("observation_status IN ('observed_present', 'observed_absent', 'unknown', 'inspection_failed', 'not_applicable')", name="ck_website_findings_observation_status"),
        CheckConstraint("severity IN ('info', 'low', 'medium', 'high', 'critical')", name="ck_website_findings_severity"),
        CheckConstraint("evidence_confidence IN ('high', 'medium', 'low')", name="ck_website_findings_evidence_confidence"),
        Index("ix_website_findings_audit_category", "audit_id", "category"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    audit_id = Column(UUID(as_uuid=True), nullable=False)
    place_id = Column(UUID(as_uuid=True), ForeignKey("places.id", ondelete="CASCADE"), nullable=False)
    finding_key = Column(String(160), nullable=False)
    finding_code = Column(String(100), nullable=False)
    category = Column(String(80), nullable=False)
    title = Column(String(240), nullable=False)
    observation = Column(Text, nullable=False)
    observation_status = Column(String(40), nullable=False)
    severity = Column(String(20), nullable=False)
    evidence_confidence = Column(String(20), nullable=False)
    source_url = Column(String, nullable=True)
    inspection_method = Column(String(60), nullable=False)
    measurement_values = Column(JSONB, nullable=False, default=dict, server_default="{}")
    scope_limitations = Column(Text, nullable=True)
    suggested_next_action = Column(Text, nullable=True)
    analyzer_name = Column(String(80), nullable=False)
    analyzer_version = Column(String(40), nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    audit = relationship("WebsiteAudit", back_populates="findings")


class WebsiteContact(Base):
    __tablename__ = "website_contacts"
    __table_args__ = (
        ForeignKeyConstraint(["audit_id", "user_id", "place_id"], ["website_audits.id", "website_audits.user_id", "website_audits.place_id"], ondelete="CASCADE", name="fk_website_contacts_tenant_audit_place"),
        UniqueConstraint("audit_id", "contact_type", "normalized_value", name="uq_website_contacts_audit_identity"),
        Index("ix_website_contacts_audit_type", "audit_id", "contact_type"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    audit_id = Column(UUID(as_uuid=True), nullable=False)
    place_id = Column(UUID(as_uuid=True), ForeignKey("places.id", ondelete="CASCADE"), nullable=False)
    contact_type = Column(String(40), nullable=False)
    value = Column(String(500), nullable=False)
    normalized_value = Column(String(500), nullable=False)
    source_url = Column(String, nullable=False)
    discovery_method = Column(String(80), nullable=False)
    published = Column(Boolean, nullable=False, default=True, server_default="true")
    deliverability_verified = Column(Boolean, nullable=True)
    provider_provenance = Column(JSONB, nullable=False, default=dict, server_default="{}")
    discovered_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    audit = relationship("WebsiteAudit", back_populates="contacts")


class WebsiteRecommendation(Base):
    __tablename__ = "website_recommendations"
    __table_args__ = (
        ForeignKeyConstraint(["audit_id", "user_id", "place_id"], ["website_audits.id", "website_audits.user_id", "website_audits.place_id"], ondelete="CASCADE", name="fk_website_recommendations_tenant_audit_place"),
        UniqueConstraint("audit_id", "service_category", name="uq_website_recommendations_audit_service"),
        CheckConstraint("evidence_confidence IN ('high', 'medium', 'low')", name="ck_website_recommendations_evidence_confidence"),
        CheckConstraint("classification IS NULL OR classification IN ('evidence_supported', 'requires_verification', 'minor_improvement')", name="ck_recommendation_class"),
        CheckConstraint(
            "(review_state IS NULL AND review_reason IS NULL AND reviewed_at IS NULL) OR "
            "(review_state IS NOT NULL AND review_state IN ('confirmed','dismissed') AND review_reason IS NOT NULL "
            "AND length(btrim(review_reason)) > 0 AND reviewed_at IS NOT NULL)", name="ck_recommendation_review"),
        Index("ix_website_recommendations_audit", "audit_id"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    audit_id = Column(UUID(as_uuid=True), nullable=False)
    place_id = Column(UUID(as_uuid=True), ForeignKey("places.id", ondelete="CASCADE"), nullable=False)
    service_category = Column(String(80), nullable=False)
    classification = Column(String(32))
    observation = Column(Text)
    human_verification_required = Column(Boolean)
    review_state = Column(String(12))
    review_reason = Column(String(500))
    reviewed_at = Column(DateTime)
    rationale = Column(Text, nullable=False)
    evidence_finding_ids = Column(JSONB, nullable=False, default=list, server_default="[]")
    evidence_confidence = Column(String(20), nullable=False)
    inspection_limitations = Column(JSONB, nullable=False, default=list, server_default="[]")
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    audit = relationship("WebsiteAudit", back_populates="recommendations")


class EnrichmentResult(Base):
    __tablename__ = "enrichment_results"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    place_id = Column(UUID(as_uuid=True), ForeignKey("places.id", ondelete="CASCADE"), unique=True, nullable=False)
    is_live = Column(Boolean, nullable=True)
    http_status = Column(Integer, nullable=True)
    has_contact_form = Column(Boolean, nullable=True)
    has_booking_link = Column(Boolean, nullable=True)
    cta_button_text = Column(String, nullable=True)
    has_viewport_meta = Column(Boolean, nullable=True)
    cms_detected = Column(String, nullable=True)
    success = Column(Boolean, nullable=True)
    error_message = Column(String, nullable=True)
    emails_found = Column(JSONB, nullable=True)
    social_links = Column(JSONB, nullable=True)
    tech_stack = Column(JSONB, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    place = relationship("Place", back_populates="enrichment")


class LeadScore(Base):
    __tablename__ = "lead_scores"
    __table_args__ = (UniqueConstraint("place_id", "rule_set_id", name="uq_lead_scores_place_rule_set"),)

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    place_id = Column(UUID(as_uuid=True), ForeignKey("places.id", ondelete="CASCADE"), nullable=False)
    rule_set_id = Column(UUID(as_uuid=True), ForeignKey("rule_sets.id", ondelete="SET NULL"), nullable=True)
    raw_score = Column(Integer, default=0)
    normalized_score = Column(Integer, default=0)
    max_possible = Column(Integer, default=0, nullable=False)
    fired_rules = Column(JSONB, nullable=True)  # List of fired rule info
    created_at = Column(DateTime, default=datetime.utcnow)

    place = relationship("Place", back_populates="scores")


class OutreachDraft(Base):
    __tablename__ = "outreach_drafts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    place_id = Column(UUID(as_uuid=True), ForeignKey("places.id", ondelete="CASCADE"), nullable=False)
    content = Column(Text, nullable=False)
    tone = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User")
    place = relationship("Place", back_populates="outreach_drafts")


class Campaign(Base):
    __tablename__ = "campaigns"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    name = Column(String, nullable=False)
    niche = Column(String, nullable=True)
    status = Column(String, default="active")
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="campaigns")
    leads = relationship("CampaignLead", back_populates="campaign", cascade="all, delete-orphan")


class CampaignLead(Base):
    __tablename__ = "campaign_leads"
    __table_args__ = (UniqueConstraint("campaign_id", "place_id", name="uq_campaign_lead_campaign_place"),)

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    campaign_id = Column(UUID(as_uuid=True), ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False)
    place_id = Column(UUID(as_uuid=True), ForeignKey("places.id", ondelete="CASCADE"), nullable=False)
    status = Column(String, default="new")  # new, contacted, responded, closed_won, closed_lost
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    campaign = relationship("Campaign", back_populates="leads")
    place = relationship("Place", back_populates="campaign_leads")


class SuppressionEntry(Base):
    __tablename__ = "suppression_entries"
    __table_args__ = (
        UniqueConstraint("user_id", "google_place_id", name="uq_suppression_user_place"),
        Index("uq_suppression_user_provider_external", "user_id", "source_provider", "external_provider_id", unique=True, postgresql_where=text("external_provider_id IS NOT NULL")),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    google_place_id = Column(String, nullable=True)  # Can suppress by ID
    source_provider = Column(String, nullable=True)
    external_provider_id = Column(String, nullable=True)
    business_name = Column(String, nullable=True)    # Or by name
    reason = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class ExportJob(Base):
    __tablename__ = "export_jobs"
    __table_args__ = (Index("ix_export_jobs_regional_pilot", "regional_pilot_id",
                            postgresql_where=text("regional_pilot_id IS NOT NULL")),)

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    status = Column(String, default="pending")  # pending, running, completed, failed
    file_url = Column(String, nullable=True)
    file_content = Column(LargeBinary, nullable=True)
    record_count = Column(Integer, nullable=True)
    filter_criteria = Column(JSONB, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
    regional_pilot_id = Column(UUID(as_uuid=True), nullable=True)


class ImportJob(Base):
    __tablename__ = "import_jobs"
    __table_args__ = (
        CheckConstraint("status IN ('preview', 'pending', 'running', 'completed', 'failed', 'cancelled', 'expired')", name="ck_import_jobs_status"),
        Index("ix_import_jobs_user_created", "user_id", "created_at"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    session_id = Column(UUID(as_uuid=True), ForeignKey("search_sessions.id", ondelete="SET NULL"), nullable=True)
    status = Column(String, nullable=False, default="preview")
    rows_json = Column(JSONB, nullable=False, default=list)
    invalid_rows = Column(JSONB, nullable=False, default=list)
    total_rows = Column(Integer, nullable=False, default=0)
    processed_rows = Column(Integer, nullable=False, default=0)
    duplicate_rows = Column(Integer, nullable=False, default=0)
    error_code = Column(String, nullable=True)
    permission_confirmed = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    expires_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_logs_regional_pilot", "regional_pilot_id",
                            postgresql_where=text("regional_pilot_id IS NOT NULL")),)

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    action = Column(String, nullable=False)
    details = Column(JSONB, nullable=True)
    regional_pilot_id = Column(UUID(as_uuid=True), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class QualificationProfile(Base):
    __tablename__ = "qualification_profiles"
    __table_args__ = (
        UniqueConstraint("id", "user_id", name="uq_qualification_profiles_tenant"),
        Index("ix_qualification_profiles_regional_pilot", "regional_pilot_id",
              postgresql_where=text("regional_pilot_id IS NOT NULL")),
    )
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(120), nullable=False)
    config = Column(JSONB, nullable=False)
    regional_pilot_id = Column(UUID(as_uuid=True), nullable=True)
    revision = Column(Integer, nullable=False, default=1)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class QualificationResult(Base):
    __tablename__ = "qualification_results"
    __table_args__ = (
        ForeignKeyConstraint(["profile_id", "user_id"], ["qualification_profiles.id", "qualification_profiles.user_id"],
                             ondelete="CASCADE", name="fk_qualification_results_profile"),
        UniqueConstraint("id", "user_id", name="uq_qualification_results_tenant"),
        UniqueConstraint("user_id", "profile_id", "place_id", "input_digest", name="uq_qualification_result_input"),
        CheckConstraint("priority BETWEEN 0 AND 100 AND status = 'qualified' OR priority IS NULL",
                        name="ck_qualification_priority_eligible"),
        Index("ix_qualification_profile_place_history", "user_id", "profile_id", "place_id", "calculated_at"),
    )
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    profile_id = Column(UUID(as_uuid=True), nullable=False)
    place_id = Column(UUID(as_uuid=True), ForeignKey("places.id", ondelete="CASCADE"), nullable=False)
    # Historical reference remains printable if normal audit retention prunes the source.
    audit_id = Column(UUID(as_uuid=True), nullable=True)
    model_version = Column(String(30), nullable=False)
    profile_revision = Column(Integer, nullable=False)
    input_digest = Column(String(64), nullable=False)
    status = Column(String(30), nullable=False)
    priority = Column(Integer, nullable=True)
    result = Column(JSONB, nullable=False)
    calculated_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    expires_at = Column(DateTime, nullable=True)


class QualificationReview(Base):
    __tablename__ = "qualification_reviews"
    __table_args__ = (
        ForeignKeyConstraint(["result_id", "user_id"], ["qualification_results.id", "qualification_results.user_id"],
                             ondelete="CASCADE", name="fk_qualification_reviews_result"),
        CheckConstraint("state IN ('confirmed', 'dismissed', 'research')", name="ck_qualification_review_state"),
        Index("ix_qualification_review_lookup", "user_id", "result_id", "created_at"),
    )
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    result_id = Column(UUID(as_uuid=True), nullable=False)
    service = Column(String(80), nullable=False)
    state = Column(String(20), nullable=False)
    reason = Column(String(500), nullable=False)
    observation = Column(String(500), nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class QualificationBatch(Base):
    __tablename__ = "qualification_batches"
    __table_args__ = (
        ForeignKeyConstraint(["profile_id", "user_id"], ["qualification_profiles.id", "qualification_profiles.user_id"],
                             ondelete="CASCADE", name="fk_qualification_batches_profile"),
        UniqueConstraint("user_id", "request_key", name="uq_qualification_batch_request"),
        CheckConstraint("status IN ('pending', 'running', 'completed', 'failed', 'cancelled')",
                        name="ck_qualification_batch_status"),
    )
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    profile_id = Column(UUID(as_uuid=True), nullable=False)
    profile_revision = Column(Integer, nullable=False)
    request_key = Column(UUID(as_uuid=True), nullable=False)
    place_ids = Column(JSONB, nullable=False)
    items = Column(JSONB, nullable=False, default=list)
    status = Column(String(20), nullable=False, default="pending")
    cancel_requested = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    error_code = Column(String(50), nullable=True)


class Prospect(Base):
    """User-managed pipeline metadata attached to an existing canonical Place."""
    __tablename__ = "prospects"
    __table_args__ = (
        ForeignKeyConstraint(["place_id", "user_id"], ["places.id", "places.user_id"],
                             ondelete="CASCADE", name="fk_prospects_tenant_place"),
        UniqueConstraint("user_id", "place_id", name="uq_prospects_tenant_place"),
        UniqueConstraint("id", "user_id", "place_id", name="uq_prospects_id_tenant_place"),
        CheckConstraint("stage IN ('saved_for_research', 'research_in_progress', 'research_reviewed', "
                        "'contact_planned', 'contacted', 'in_discussion', 'proposal_prepared', 'won', 'lost', 'archived')",
                        name="ck_prospects_stage"),
        CheckConstraint("priority IN ('low', 'normal', 'high')", name="ck_prospects_user_priority"),
        CheckConstraint("version >= 1", name="ck_prospects_version"),
        Index("ix_prospects_tenant_stage_updated", "user_id", "stage", "updated_at"),
        Index("ix_prospects_regional_pilot", "regional_pilot_id",
              postgresql_where=text("regional_pilot_id IS NOT NULL")),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    place_id = Column(UUID(as_uuid=True), nullable=False)
    regional_pilot_id = Column(UUID(as_uuid=True), nullable=True)
    stage = Column(String(32), nullable=False, default="saved_for_research", server_default="saved_for_research")
    priority = Column(String(16), nullable=False, default="normal", server_default="normal")
    service_interests = Column(JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb"))
    dismissed_suggestions = Column(JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb"))
    project_considerations = Column(Text, nullable=False, default="", server_default="")
    next_action = Column(String(500), nullable=True)
    follow_up_at = Column(DateTime(timezone=True), nullable=True)
    archived_from_stage = Column(String(32), nullable=True)
    version = Column(Integer, nullable=False, default=1, server_default="1")
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), nullable=False,
                         default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))


class ProspectActivity(Base):
    """Append-only, explicitly user-entered prospect notes and change history."""
    __tablename__ = "prospect_activity"
    __table_args__ = (
        ForeignKeyConstraint(["prospect_id", "user_id", "place_id"],
                             ["prospects.id", "prospects.user_id", "prospects.place_id"],
                             ondelete="CASCADE", name="fk_prospect_activity_tenant_prospect"),
        CheckConstraint("event_type IN ('created', 'stage_changed', 'priority_changed', "
                        "'service_interests_changed', 'next_action_changed', 'follow_up_changed', "
                        "'note_added', 'archived', 'restored', 'commercial_preferences_changed')",
                        name="ck_prospect_activity_type"),
        CheckConstraint("actor_kind = 'user'", name="ck_prospect_activity_user_entered"),
        Index("ix_prospect_activity_tenant_recent", "user_id", "created_at"),
        Index("ix_prospect_activity_prospect_recent", "prospect_id", "created_at"),
        Index("ix_prospect_activity_regional_pilot", "regional_pilot_id",
              postgresql_where=text("regional_pilot_id IS NOT NULL")),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    prospect_id = Column(UUID(as_uuid=True), nullable=False)
    place_id = Column(UUID(as_uuid=True), nullable=False)
    regional_pilot_id = Column(UUID(as_uuid=True), nullable=True)
    event_type = Column(String(32), nullable=False)
    payload = Column(JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb"))
    actor_kind = Column(String(16), nullable=False, default="user", server_default="user")
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))


class ProjectPlan(Base):
    """User-authored scope proposal linked to a canonical, tenant-owned prospect."""
    __tablename__ = "project_plans"
    __table_args__ = (
        ForeignKeyConstraint(
            ["prospect_id", "user_id", "place_id"],
            ["prospects.id", "prospects.user_id", "prospects.place_id"],
            ondelete="CASCADE", name="fk_project_plans_tenant_prospect",
        ),
        UniqueConstraint("id", "user_id", "prospect_id", "place_id",
                         name="uq_project_plans_tenant_parent"),
        CheckConstraint("version >= 1", name="ck_project_plans_version"),
        CheckConstraint("jsonb_typeof(content) = 'object'", name="ck_project_plans_content_object"),
        Index("ix_project_plans_tenant_updated", "user_id", "prospect_id", "updated_at"),
        Index("ix_project_plans_regional_pilot", "regional_pilot_id",
              postgresql_where=text("regional_pilot_id IS NOT NULL")),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    prospect_id = Column(UUID(as_uuid=True), nullable=False)
    place_id = Column(UUID(as_uuid=True), nullable=False)
    regional_pilot_id = Column(UUID(as_uuid=True), nullable=True)
    title = Column(String(160), nullable=False)
    content = Column(JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb"))
    version = Column(Integer, nullable=False, default=1, server_default="1")
    archived_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), nullable=False,
                         default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))


class Proposal(Base):
    """Editable, unsent proposal draft with a sealed evidence-reference snapshot."""
    __tablename__ = "proposals"
    __table_args__ = (
        ForeignKeyConstraint(
            ["prospect_id", "user_id", "place_id"],
            ["prospects.id", "prospects.user_id", "prospects.place_id"],
            ondelete="CASCADE", name="fk_proposals_tenant_prospect",
        ),
        ForeignKeyConstraint(
            ["project_plan_id", "user_id", "prospect_id", "place_id"],
            ["project_plans.id", "project_plans.user_id", "project_plans.prospect_id",
             "project_plans.place_id"],
            ondelete="RESTRICT", name="fk_proposals_same_tenant_plan",
        ),
        UniqueConstraint("id", "user_id", "prospect_id", "place_id",
                         name="uq_proposals_tenant_parent"),
        CheckConstraint("status IN ('draft', 'prepared')", name="ck_proposals_status"),
        CheckConstraint("version >= 1", name="ck_proposals_version"),
        CheckConstraint("jsonb_typeof(content) = 'object'", name="ck_proposals_content_object"),
        CheckConstraint("jsonb_typeof(pricing) = 'object'", name="ck_proposals_pricing_object"),
        CheckConstraint("jsonb_typeof(evidence_refs) = 'object'", name="ck_proposals_evidence_refs_object"),
        Index("ix_proposals_tenant_updated", "user_id", "prospect_id", "updated_at"),
        Index("ix_proposals_regional_pilot", "regional_pilot_id",
              postgresql_where=text("regional_pilot_id IS NOT NULL")),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    prospect_id = Column(UUID(as_uuid=True), nullable=False)
    place_id = Column(UUID(as_uuid=True), nullable=False)
    project_plan_id = Column(UUID(as_uuid=True), nullable=True)
    regional_pilot_id = Column(UUID(as_uuid=True), nullable=True)
    title = Column(String(180), nullable=False)
    status = Column(String(16), nullable=False, default="draft", server_default="draft")
    content = Column(JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb"))
    pricing = Column(JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb"))
    evidence_digest = Column(String(64), nullable=False)
    evidence_refs = Column(JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb"))
    version = Column(Integer, nullable=False, default=1, server_default="1")
    archived_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), nullable=False,
                         default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))


class ProposalRevision(Base):
    """Append-only proposal version; evidence is referenced, not copied as a business record."""
    __tablename__ = "proposal_revisions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["proposal_id", "user_id", "prospect_id", "place_id"],
            ["proposals.id", "proposals.user_id", "proposals.prospect_id",
             "proposals.place_id"],
            ondelete="CASCADE", name="fk_proposal_revisions_tenant_proposal",
        ),
        UniqueConstraint("proposal_id", "version", name="uq_proposal_revisions_version"),
        CheckConstraint("version >= 1", name="ck_proposal_revisions_version"),
        CheckConstraint("jsonb_typeof(snapshot) = 'object'", name="ck_proposal_revisions_snapshot_object"),
        Index("ix_proposal_revisions_tenant_parent", "user_id", "proposal_id", "version"),
        Index("ix_proposal_revisions_regional_pilot", "regional_pilot_id",
              postgresql_where=text("regional_pilot_id IS NOT NULL")),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    proposal_id = Column(UUID(as_uuid=True), nullable=False)
    prospect_id = Column(UUID(as_uuid=True), nullable=False)
    place_id = Column(UUID(as_uuid=True), nullable=False)
    regional_pilot_id = Column(UUID(as_uuid=True), nullable=True)
    version = Column(Integer, nullable=False)
    snapshot = Column(JSONB, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
