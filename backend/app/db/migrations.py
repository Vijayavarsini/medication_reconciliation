"""
Database migration script for DDI Workflow v2 + Performance Indexes.
Initializes collections and creates necessary indexes.
Run once on startup or manually to set up new collections.
"""

import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from backend.app.config import MONGO_URL, MONGO_DB_NAME
import logging

logger = logging.getLogger(__name__)


async def initialize_ddi_collections():
    """
    Initialize DDI workflow v2 collections with proper indexes
    """
    client = AsyncIOMotorClient(MONGO_URL)
    db = client[MONGO_DB_NAME]

    try:
        # Create ddi_alerts collection and indexes
        ddi_alerts = db["ddi_alerts"]
        await ddi_alerts.create_index([("subject_id", 1), ("hadm_id", 1)])
        await ddi_alerts.create_index([("status", 1)])
        await ddi_alerts.create_index([("detected_at", 1)])
        await ddi_alerts.create_index([("drug_a", 1), ("drug_b", 1)])
        logger.info("✓ ddi_alerts collection and indexes created")

        # Create ddi_notifications collection and indexes
        ddi_notifications = db["ddi_notifications"]
        await ddi_notifications.create_index([("hadm_id", 1), ("action_status", 1)])
        await ddi_notifications.create_index([("escalated_by", 1)])
        await ddi_notifications.create_index([("escalated_at", 1)])
        await ddi_notifications.create_index([("alert_id", 1)])
        await ddi_notifications.create_index([("subject_id", 1)])
        logger.info("✓ ddi_notifications collection and indexes created")

        # Create ddi_overrides_v2 collection and indexes
        ddi_overrides = db["ddi_overrides_v2"]
        await ddi_overrides.create_index([("subject_id", 1), ("doctor_id", 1)])
        await ddi_overrides.create_index([("override_at", 1)])
        await ddi_overrides.create_index([("alert_id", 1)])
        await ddi_overrides.create_index([("notification_id", 1)])
        logger.info("✓ ddi_overrides_v2 collection and indexes created")

        # Optional: Mark existing DDIs as legacy in reconciliations collection
        reconciliations = db["reconciliations"]
        result = await reconciliations.update_many(
            {"ddi_alerts": {"$exists": True}},
            {"$set": {"ddi_alert_version": "legacy"}}
        )
        logger.info(f"✓ Marked {result.modified_count} existing reconciliations as legacy")

        logger.info("✓ DDI Workflow v2 collections initialized successfully")
        return True

    except Exception as e:
        logger.error(f"✗ Error initializing DDI collections: {e}")
        raise
    finally:
        client.close()


async def initialize_reconciliation_indexes():
    """
    Create performance indexes on the reconciliations collection
    for fast dashboard aggregation queries.

    Indexes created:
    - (risk.level, risk.score)   — /dashboard/high-risk filter+sort
    - (subject_id, hadm_id)      — patient lookup
    - (subject_id, current_hadm_id) — admission-level dedup
    - (created_at desc)          — latest-first sort
    """
    client = AsyncIOMotorClient(MONGO_URL)
    db = client[MONGO_DB_NAME]

    try:
        reconciliations = db["reconciliations"]

        await reconciliations.create_index(
            [("risk.level", 1), ("risk.score", -1)],
            name="idx_risk_level_score",
        )
        await reconciliations.create_index(
            [("subject_id", 1), ("hadm_id", 1)],
            name="idx_subject_hadm",
        )
        await reconciliations.create_index(
            [("subject_id", 1), ("current_hadm_id", 1)],
            name="idx_subject_current_hadm",
        )
        await reconciliations.create_index(
            [("created_at", -1)],
            name="idx_created_at_desc",
        )
        logger.info("✓ Reconciliation performance indexes created")

    except Exception as e:
        logger.error(f"✗ Error creating reconciliation indexes: {e}")
        raise
    finally:
        client.close()


async def initialize_admin_indexes():
    """
    Create indexes for admin user management queries.

    Indexes created:
    - unique username
    - role
    - status
    - created_at desc
    """
    client = AsyncIOMotorClient(MONGO_URL)
    db = client[MONGO_DB_NAME]

    try:
        users = db["users"]

        await users.create_index(
            [("username", 1)],
            unique=True,
            name="idx_users_username_unique",
        )
        await users.create_index(
            [("role", 1)],
            name="idx_users_role",
        )
        await users.create_index(
            [("status", 1)],
            name="idx_users_status",
        )
        await users.create_index(
            [("created_at", -1)],
            name="idx_users_created_at_desc",
        )
        logger.info("✓ Admin user indexes created")

    except Exception as e:
        logger.error(f"✗ Error creating admin user indexes: {e}")
        raise
    finally:
        client.close()


def run_migrations():
    """
    Entry point for running migrations
    """
    try:
        asyncio.run(initialize_ddi_collections())
        asyncio.run(initialize_reconciliation_indexes())
        asyncio.run(initialize_admin_indexes())
        logger.info("✓ All migrations completed successfully")
    except Exception as e:
        logger.error(f"✗ Migration failed: {e}")
        raise


if __name__ == "__main__":
    run_migrations()
