import uuid
from datetime import datetime
from sqlalchemy import Column, String, Boolean, DateTime, Integer, Float, ForeignKey, JSON, Text, Table
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from app.core.database import Base

auth_users = Table('users', Base.metadata, Column('id', UUID(as_uuid=True), primary_key=True), schema='auth')


class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), ForeignKey(auth_users.c.id, ondelete="CASCADE"), primary_key=True, default=uuid.uuid4)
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
    mock_data_mode = Column(Boolean, default=False)
    score_display_minimum = Column(Integer, default=40)
    high_intent_threshold = Column(Integer, default=70)
    outreach_tone = Column(String, default="friendly_professional")
    user_first_name = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", back_populates="settings")


class RuleSet(Base):
    __tablename__ = "rule_sets"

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

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    rule_set_id = Column(UUID(as_uuid=True), ForeignKey("rule_sets.id", ondelete="SET NULL"), nullable=True)
    status = Column(String, default="pending")  # pending, running, completed, failed
    query = Column(String, nullable=False)
    city = Column(String, nullable=False)
    places_fetched = Column(Integer, default=0)
    places_enriched = Column(Integer, default=0)
    places_scored = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)

    user = relationship("User", back_populates="search_sessions")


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

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    google_place_id = Column(String, nullable=False, index=True)
    name = Column(String, nullable=False)
    formatted_address = Column(String, nullable=True)
    city = Column(String, nullable=True)
    phone = Column(String, nullable=True)
    website = Column(String, nullable=True)
    rating = Column(Float, nullable=True)
    user_ratings_total = Column(Integer, nullable=True)
    place_types = Column(JSONB, nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="places")
    enrichment = relationship("EnrichmentResult", back_populates="place", uselist=False, cascade="all, delete-orphan")
    score = relationship("LeadScore", back_populates="place", uselist=False, cascade="all, delete-orphan")
    outreach_drafts = relationship("OutreachDraft", back_populates="place")
    campaign_leads = relationship("CampaignLead", back_populates="place")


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

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    place_id = Column(UUID(as_uuid=True), ForeignKey("places.id", ondelete="CASCADE"), unique=True, nullable=False)
    rule_set_id = Column(UUID(as_uuid=True), ForeignKey("rule_sets.id", ondelete="SET NULL"), nullable=True)
    raw_score = Column(Integer, default=0)
    normalized_score = Column(Integer, default=0)
    fired_rules = Column(JSONB, nullable=True)  # List of fired rule info
    created_at = Column(DateTime, default=datetime.utcnow)

    place = relationship("Place", back_populates="score")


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

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    google_place_id = Column(String, nullable=True)  # Can suppress by ID
    business_name = Column(String, nullable=True)    # Or by name
    reason = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class ExportJob(Base):
    __tablename__ = "export_jobs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    status = Column(String, default="pending")  # pending, running, completed, failed
    file_url = Column(String, nullable=True)
    filter_criteria = Column(JSONB, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    action = Column(String, nullable=False)
    details = Column(JSONB, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
