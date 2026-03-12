"""
Seed data helpers run during application startup.
- Contacts: loaded from backend/contacts.json into the contacts collection (if empty).
- API keys: the DEVICE_API_KEY_HASH env var is ensured to exist in api_keys (if empty).
"""
import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from src.config import settings
from src.db import mongo

logger = logging.getLogger(__name__)

_CONTACTS_FILE = Path(__file__).resolve().parents[2] / "contacts.json"

Sync_Contacts_Always = True

async def seed_contacts_if_empty() -> None:
    count = await mongo.contacts().count_documents({})
    if Sync_Contacts_Always == False and count > 0:
        logger.info("Contacts collection already has %d documents — skipping seed.", count)
        return

    if not _CONTACTS_FILE.exists():
        logger.warning("contacts.json not found at %s — skipping contact seed.", _CONTACTS_FILE)
        return

    with open(_CONTACTS_FILE, encoding="utf-8") as f:
        data = json.load(f)

    contacts = data if isinstance(data, list) else data.get("contacts", [])
    if not contacts:
        logger.warning("contacts.json is empty — skipping contact seed.")
        return

    await mongo.contacts().insert_many(contacts)
    logger.info("Seeded %d contacts from contacts.json.", len(contacts))


async def seed_api_keys_if_empty() -> None:
    count = await mongo.api_keys().count_documents({})
    if count > 0:
        logger.info("api_keys collection already has %d documents — skipping seed.", count)
        return

    key_hash = settings.DEVICE_API_KEY_HASH
    if not key_hash or key_hash.startswith("$2b$12$PLACEHOLDER"):
        logger.warning("DEVICE_API_KEY_HASH is not set or is a placeholder — skipping api_key seed.")
        return

    await mongo.api_keys().insert_one({
        "key_hash": key_hash,
        "label": "pi-zero-device-1",
        "created_at": datetime.now(tz=timezone.utc),
        "active": True,
    })
    logger.info("Seeded hardware API key from DEVICE_API_KEY_HASH.")


async def run_all_seeds() -> None:
    await seed_contacts_if_empty()
    await seed_api_keys_if_empty()
