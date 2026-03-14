from typing import Optional

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from src.config import settings

_client: Optional[AsyncIOMotorClient] = None


async def connect() -> None:
    global _client
    _client = AsyncIOMotorClient(settings.MONGODB_URI)
    await _client.admin.command("ping")


async def disconnect() -> None:
    global _client
    if _client:
        _client.close()
        _client = None


def get_db() -> AsyncIOMotorDatabase:
    if _client is None:
        raise RuntimeError("MongoDB client not initialised. Call connect() first.")
    return _client[settings.MONGODB_DB_NAME]


# Shorthand collection accessors
def sessions():
    return get_db().sessions


def users():
    return get_db().users


def audit_logs():
    return get_db().audit_logs


def contacts():
    return get_db().contacts


def api_keys():
    return get_db().api_keys


def knowledge_chunks():
    return get_db().knowledge_chunks
