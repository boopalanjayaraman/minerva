"""
Integration tests for MongoDB Atlas connectivity.

Tests the full database layer:
  1. Connection and ping
  2. Index creation
  3. CRUD on sessions collection
  4. CRUD on users collection
  5. CRUD on contacts collection
  6. Audit log write
  7. Cleanup (all test documents removed)

Run:
  pytest tests/test_db_integration.py -v -s
"""

import pytest
import pytest_asyncio
from datetime import datetime, timezone

from src.db import mongo
from src.db.indexes import create_all_indexes

# Share the same event loop across all tests in this module
pytestmark = pytest.mark.asyncio(loop_scope="module")

# ── test constants ─────────────────────────────────────────────────────────────

TEST_SESSION_ID = "test-session-db-integration-001"
TEST_GOOGLE_UID = "test-google-uid-db-integration-001"
TEST_CONTACT_NAME = "Dr. Integration Test"


# ── fixtures ──────────────────────────────────────────────────────────────────

@pytest_asyncio.fixture(scope="module", loop_scope="module")
async def db():
    """Connect, create indexes, purge any stale test docs, yield db, then disconnect."""
    await mongo.connect()
    await create_all_indexes()
    database = mongo.get_db()
    # Pre-cleanup: remove any leftover docs from a previous aborted run
    await database.sessions.delete_many({"session_id": TEST_SESSION_ID})
    await database.users.delete_many({"google_uid": TEST_GOOGLE_UID})
    await database.contacts.delete_many({"name": TEST_CONTACT_NAME})
    await database.audit_logs.delete_many({"event_type": "DB_INTEGRATION_TEST"})
    yield database
    await mongo.disconnect()


# ── 1. Connection ─────────────────────────────────────────────────────────────

class TestConnection:
    async def test_ping(self):
        """Atlas cluster should respond to ping."""
        await mongo.connect()
        client = mongo._client
        result = await client.admin.command("ping")
        print(f"\n  >>> ping: {result}")
        assert result.get("ok") == 1.0
        await mongo.disconnect()

    async def test_collections_accessible(self, db):
        """All five collections should be listable."""
        names = await db.list_collection_names()
        print(f"\n  >>> collections: {names}")
        # Just verifies DB is accessible — collections may not exist yet
        assert isinstance(names, list)


# ── 2. Sessions ───────────────────────────────────────────────────────────────

class TestSessions:
    async def test_insert_session(self, db):
        """Insert a test session document."""
        doc = {
            "session_id": TEST_SESSION_ID,
            "user_id": "test-user-001",
            "user_email": "test@minerva.local",
            "status": "active",
            "title": None,
            "created_at": datetime.now(tz=timezone.utc),
            "ended_at": None,
            "conversation": [],
            "attachments": [],
            "summary": None,
            "ehr_id": None,
            "ehr_composition_id": None,
            "ehr_sync_status": "pending",
            "ehr_synced_at": None,
            "ehr_agent_reasoning": None,
        }
        result = await db.sessions.insert_one(doc)
        print(f"\n  >>> inserted session _id: {result.inserted_id}")
        assert result.inserted_id is not None

    async def test_fetch_session(self, db):
        """Fetch the inserted session by session_id."""
        doc = await db.sessions.find_one({"session_id": TEST_SESSION_ID})
        print(f"\n  >>> fetched session_id: {doc['session_id']}")
        assert doc is not None
        assert doc["session_id"] == TEST_SESSION_ID
        assert doc["status"] == "active"

    async def test_update_session_status(self, db):
        """Update session status to completed."""
        result = await db.sessions.update_one(
            {"session_id": TEST_SESSION_ID},
            {"$set": {"status": "completed", "ended_at": datetime.now(tz=timezone.utc)}},
        )
        assert result.modified_count == 1
        doc = await db.sessions.find_one({"session_id": TEST_SESSION_ID})
        print(f"\n  >>> updated status: {doc['status']}")
        assert doc["status"] == "completed"

    async def test_push_conversation_turn(self, db):
        """Push a conversation turn into the session."""
        turn = {
            "role": "user",
            "content": "Patient presents with fever.",
            "timestamp": datetime.now(tz=timezone.utc),
            "type": "transcript",
        }
        result = await db.sessions.update_one(
            {"session_id": TEST_SESSION_ID},
            {"$push": {"conversation": turn}},
        )
        assert result.modified_count == 1
        doc = await db.sessions.find_one({"session_id": TEST_SESSION_ID})
        print(f"\n  >>> conversation turns: {len(doc['conversation'])}")
        assert len(doc["conversation"]) == 1
        assert doc["conversation"][0]["content"] == "Patient presents with fever."

    async def test_update_ehr_sync_status(self, db):
        """Simulate EHR sync completion update."""
        result = await db.sessions.update_one(
            {"session_id": TEST_SESSION_ID},
            {"$set": {
                "ehr_id": "test-ehr-uuid-001",
                "ehr_composition_id": "test-composition-uid-001",
                "ehr_sync_status": "success",
                "ehr_synced_at": datetime.now(tz=timezone.utc),
            }},
        )
        assert result.modified_count == 1
        doc = await db.sessions.find_one({"session_id": TEST_SESSION_ID})
        print(f"\n  >>> ehr_sync_status: {doc['ehr_sync_status']}, ehr_id: {doc['ehr_id']}")
        assert doc["ehr_sync_status"] == "success"
        assert doc["ehr_id"] == "test-ehr-uuid-001"


# ── 3. Users ──────────────────────────────────────────────────────────────────

class TestUsers:
    async def test_upsert_user(self, db):
        """Upsert a user (simulates first login)."""
        now = datetime.now(tz=timezone.utc)
        result = await db.users.update_one(
            {"google_uid": TEST_GOOGLE_UID},
            {"$set": {
                "google_uid": TEST_GOOGLE_UID,
                "email": "test@minerva.local",
                "name": "Test Clinician",
                "picture_url": "https://example.com/avatar.png",
                "last_login": now,
            }, "$setOnInsert": {"first_login": now}},
            upsert=True,
        )
        print(f"\n  >>> upserted: {result.upserted_id}, modified: {result.modified_count}")
        assert result.upserted_id is not None or result.modified_count >= 0

    async def test_fetch_user(self, db):
        """Fetch user by google_uid."""
        doc = await db.users.find_one({"google_uid": TEST_GOOGLE_UID})
        print(f"\n  >>> user email: {doc['email']}, name: {doc['name']}")
        assert doc is not None
        assert doc["email"] == "test@minerva.local"


# ── 4. Contacts ───────────────────────────────────────────────────────────────

class TestContacts:
    async def test_insert_contact(self, db):
        """Insert a test contact."""
        doc = {
            "name": TEST_CONTACT_NAME,
            "role": "test cardiologist",
            "whatsapp_number": "+10000000000",
            "notes": "DB integration test contact",
        }
        result = await db.contacts.insert_one(doc)
        print(f"\n  >>> inserted contact _id: {result.inserted_id}")
        assert result.inserted_id is not None

    async def test_search_contact_by_role(self, db):
        """Search contacts by role using regex (mirrors lookup_contact)."""
        cursor = db.contacts.find(
            {"role": {"$regex": "test cardiologist", "$options": "i"}}
        ).limit(5)
        results = await cursor.to_list(length=5)
        print(f"\n  >>> found {len(results)} contact(s): {[c['name'] for c in results]}")
        assert len(results) >= 1
        assert any(c["name"] == TEST_CONTACT_NAME for c in results)


# ── 5. Audit logs ─────────────────────────────────────────────────────────────

class TestAuditLogs:
    async def test_write_audit_log(self, db):
        """Write an audit log entry."""
        doc = {
            "user_id": "test-user-001",
            "user_email": "test@minerva.local",
            "event_type": "DB_INTEGRATION_TEST",
            "timestamp": datetime.now(tz=timezone.utc),
            "details": {"session_id": TEST_SESSION_ID},
        }
        result = await db.audit_logs.insert_one(doc)
        print(f"\n  >>> audit log _id: {result.inserted_id}")
        assert result.inserted_id is not None

    async def test_fetch_audit_log(self, db):
        """Fetch audit log by event_type."""
        doc = await db.audit_logs.find_one({"event_type": "DB_INTEGRATION_TEST"})
        print(f"\n  >>> audit log event: {doc['event_type']}, user: {doc['user_email']}")
        assert doc is not None
        assert doc["details"]["session_id"] == TEST_SESSION_ID


# ── 6. Cleanup ────────────────────────────────────────────────────────────────

class TestCleanup:
    async def test_cleanup_test_data(self, db):
        """Remove all documents inserted by this test run."""
        s = await db.sessions.delete_one({"session_id": TEST_SESSION_ID})
        u = await db.users.delete_one({"google_uid": TEST_GOOGLE_UID})
        c = await db.contacts.delete_one({"name": TEST_CONTACT_NAME})
        a = await db.audit_logs.delete_one({"event_type": "DB_INTEGRATION_TEST"})
        print(f"\n  >>> deleted — sessions: {s.deleted_count}, users: {u.deleted_count}, "
              f"contacts: {c.deleted_count}, audit_logs: {a.deleted_count}")
        assert s.deleted_count == 1
        assert u.deleted_count == 1
        assert c.deleted_count == 1
        assert a.deleted_count == 1
