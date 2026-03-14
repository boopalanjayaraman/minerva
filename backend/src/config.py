import os

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Google Cloud / Vertex AI
    GCP_PROJECT: str
    GCP_LOCATION: str = "global"          # Standard generate API / ADK agents
    GCP_LIVE_LOCATION: str = "us-central1" # Gemini Live WebSocket API (requires regional endpoint)
    GOOGLE_CLIENT_ID: str
    GEMINI_LIVE_MODEL: str = "gemini-live-2.5-flash-native-audio"
    GEMINI_FLASH_MODEL: str = "gemini-2.5-flash"

    # MongoDB
    MONGODB_URI: str
    MONGODB_DB_NAME: str = "minerva"

    # Google Cloud Storage
    GCS_BUCKET_NAME: str

    # Twilio
    TWILIO_ACCOUNT_SID: str
    TWILIO_AUTH_TOKEN: str
    TWILIO_WHATSAPP_FROM: str  # e.g. "whatsapp:+14155238886"
    TWILIO_PHONE_FROM: str = ""  # E.164 Twilio number for SMS and voice calls, e.g. "+14155238886"

    # Hardware API key (bcrypt hash)
    DEVICE_API_KEY_HASH: str

    # EHRbase (sandbox)
    EHRBASE_URL: str = "https://sandkiste.ehrbase.org/ehrbase/rest/openehr/v1"
    EHRBASE_TEMPLATE_ID: str = "minerva_encounter"
    EHRBASE_USERNAME: str = ""
    EHRBASE_PASSWORD: str = ""

    # RAG / Knowledge Base
    EMBEDDING_MODEL: str = "text-embedding-004"
    RAG_MAX_CHUNKS: int = 5
    RAG_INJECTION_COOLDOWN_SECS: int = 30
    RAG_MAX_DYNAMIC_INJECTIONS: int = 5
    VECTOR_SEARCH_INDEX_NAME: str = "knowledge_vector_index"

    # CORS
    ALLOWED_ORIGINS: str = "http://localhost:3000"

    class Config:
        env_file = ".env"


settings = Settings()

# Configure google-genai SDK and google-adk to use Vertex AI.
# These must be set before any genai.Client or Agent is instantiated.
os.environ.setdefault("GOOGLE_GENAI_USE_VERTEXAI", "TRUE")
os.environ.setdefault("GOOGLE_CLOUD_PROJECT", settings.GCP_PROJECT)
os.environ.setdefault("GOOGLE_CLOUD_LOCATION", settings.GCP_LOCATION)
