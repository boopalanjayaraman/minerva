from typing import Optional

import bcrypt
import firebase_admin
from firebase_admin import auth as firebase_auth, credentials
from fastapi import Header, HTTPException

from src.config import settings
from src.db import mongo

# Initialise Firebase Admin once (uses Application Default Credentials on
# Cloud Run; locally run: gcloud auth application-default login)
if not firebase_admin._apps:
    firebase_admin.initialize_app(credentials.ApplicationDefault())


async def get_current_user(authorization: str = Header(...)) -> dict:
    """Verify Firebase ID token. Returns decoded payload (uid, email, name, picture)."""
    token = authorization.removeprefix("Bearer ").strip()
    try:
        decoded = firebase_auth.verify_id_token(token)
        # Normalise to the same shape the rest of the code expects
        decoded.setdefault("sub", decoded.get("uid", ""))
        return decoded
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired token")


async def verify_api_key(x_api_key: str = Header(...)) -> str:
    """Verify hardware device API key against stored bcrypt hash."""
    doc = await mongo.api_keys().find_one({"active": True})
    if not doc:
        raise HTTPException(status_code=403, detail="Forbidden")
    stored_hash = doc["key_hash"].encode()
    if not bcrypt.checkpw(x_api_key.encode(), stored_hash):
        raise HTTPException(status_code=403, detail="Forbidden")
    return x_api_key


async def get_auth(
    authorization: Optional[str] = Header(None),
    x_api_key: Optional[str] = Header(None),
) -> dict:
    """Accept either Google token or hardware API key. Used for shared endpoints."""
    if authorization:
        return await get_current_user(authorization)
    if x_api_key:
        await verify_api_key.__wrapped__(x_api_key) if hasattr(verify_api_key, "__wrapped__") else None
        doc = await mongo.api_keys().find_one({"active": True})
        if not doc or not bcrypt.checkpw(x_api_key.encode(), doc["key_hash"].encode()):
            raise HTTPException(status_code=403, detail="Forbidden")
        return {"sub": "hardware", "email": "device@minerva.local", "name": "Hardware Device"}
    raise HTTPException(status_code=401, detail="Authentication required")
