from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
import structlog
from app.models.all_models import RuleSet, Rule

logger = structlog.get_logger(__name__)

async def seed_default_rules(user_id: UUID, db: AsyncSession):
    # Idempotency check: see if a default rule set already exists for this user
    existing = await db.execute(
        select(RuleSet).where(RuleSet.user_id == user_id).where(RuleSet.is_default == True)
    )
    if existing.scalar_one_or_none():
        return  # Already seeded, do nothing
        
    try:
        # Create default rule set
        rule_set = RuleSet(user_id=user_id, name="Default", niche="restaurants", is_default=True)
        db.add(rule_set)
        await db.flush()  # To get rule_set.id
        
        # Define the 7 default rules per Foundation Doc 2 / prompt instructions
        rules_data = [
            Rule(rule_set_id=rule_set.id, name="No Website", type="boolean", field="website", operator="is_null", weight=40),
            Rule(rule_set_id=rule_set.id, name="Low Review Count", type="threshold", field="user_ratings_total", operator="less_than", value="25", weight=20),
            Rule(rule_set_id=rule_set.id, name="Low Rating", type="threshold", field="rating", operator="less_than", value="4.2", weight=15),
            Rule(rule_set_id=rule_set.id, name="Category Match", type="category", field="place_types", operator="contains_any", value="restaurant,food", weight=10),
            Rule(rule_set_id=rule_set.id, name="No Booking Form", type="boolean", field="has_booking_link", operator="equals", value="false", weight=10),
            Rule(rule_set_id=rule_set.id, name="Outdated Site", type="boolean", field="has_viewport_meta", operator="equals", value="false", weight=10),
            Rule(rule_set_id=rule_set.id, name="No Phone", type="boolean", field="phone", operator="is_null", weight=5),
        ]
        
        db.add_all(rules_data)
        await db.commit()
        
        logger.info("default_rules_seeded", user_id=str(user_id), rule_set_id=str(rule_set.id))
    except Exception as e:
        await db.rollback()
        logger.error("seed_default_rules_failed", user_id=str(user_id), error_type=type(e).__name__)
        raise e
