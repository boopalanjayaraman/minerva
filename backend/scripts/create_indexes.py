"""
Standalone script to create all MongoDB indexes.
Run once against a fresh database or after schema changes.

Usage:
    cd backend
    python scripts/create_indexes.py
"""
import asyncio
import sys
from pathlib import Path

# Allow imports from backend/src
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.db import mongo, indexes


async def main() -> None:
    print("Connecting to MongoDB...")
    await mongo.connect()

    print("Creating indexes...")
    await indexes.create_all_indexes()

    print("All indexes created successfully.")
    await mongo.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
