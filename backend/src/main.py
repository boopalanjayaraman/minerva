import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.config import settings
from src.db import mongo, indexes, seed
from src.api import auth, sessions, attachments, audit, websocket
from src.services import session_manager, openehr_sync

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    logger.info("Connecting to MongoDB...")
    await mongo.connect()

    logger.info("Creating indexes...")
    await indexes.create_all_indexes()

    logger.info("Seeding initial data...")
    await seed.run_all_seeds()

    logger.info("Checking EHRbase template...")
    await openehr_sync.ensure_template_uploaded()

    yield

    # Shutdown
    logger.info("Closing active Gemini Live sessions...")
    await session_manager.close_all()

    logger.info("Disconnecting from MongoDB...")
    await mongo.disconnect()


app = FastAPI(
    title="Minerva API",
    description="Healthcare AI co-pilot backend",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS.split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api/auth")
app.include_router(sessions.router, prefix="/api/sessions")
app.include_router(attachments.router, prefix="/api/sessions")
app.include_router(audit.router, prefix="/api")
app.include_router(websocket.router)


@app.get("/health")
async def health():
    return {"status": "ok"}
