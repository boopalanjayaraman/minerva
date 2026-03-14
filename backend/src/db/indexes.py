"""
Create all MongoDB indexes for the Minerva database.
Called automatically on application startup.
"""
import pymongo
from src.db.mongo import get_db


async def create_all_indexes() -> None:
    db = get_db()

    # sessions
    await db.sessions.create_index([("session_id", pymongo.ASCENDING)], unique=True)
    await db.sessions.create_index([("user_id", pymongo.ASCENDING), ("created_at", pymongo.DESCENDING)])
    await db.sessions.create_index([("status", pymongo.ASCENDING)])
    await db.sessions.create_index([("ehr_sync_status", pymongo.ASCENDING)])
    await db.sessions.create_index([
        ("user_id", pymongo.ASCENDING),
        ("status", pymongo.ASCENDING),
        ("created_at", pymongo.DESCENDING),
    ])

    # users
    await db.users.create_index([("google_uid", pymongo.ASCENDING)], unique=True)
    await db.users.create_index([("email", pymongo.ASCENDING)])

    # audit_logs
    await db.audit_logs.create_index([("user_id", pymongo.ASCENDING), ("timestamp", pymongo.DESCENDING)])
    await db.audit_logs.create_index([("event_type", pymongo.ASCENDING)])
    await db.audit_logs.create_index([("timestamp", pymongo.DESCENDING)])
    await db.audit_logs.create_index([("details.session_id", pymongo.ASCENDING)])

    # contacts
    await db.contacts.create_index([("name", pymongo.TEXT)])
    await db.contacts.create_index([("name", pymongo.ASCENDING)])
    await db.contacts.create_index([("role", pymongo.ASCENDING)])

    # api_keys
    await db.api_keys.create_index([("active", pymongo.ASCENDING)])

    # knowledge_chunks (vector search index must be created via Atlas UI)
    await db.knowledge_chunks.create_index([("category", pymongo.ASCENDING)])
    await db.knowledge_chunks.create_index([("source_file", pymongo.ASCENDING)])
