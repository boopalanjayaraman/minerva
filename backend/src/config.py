from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Google / Gemini
    GEMINI_API_KEY: str
    GOOGLE_CLIENT_ID: str
    GEMINI_LIVE_MODEL: str = "gemini-2.0-flash-live-001"
    GEMINI_FLASH_MODEL: str = "gemini-2.0-flash"

    # MongoDB
    MONGODB_URI: str
    MONGODB_DB_NAME: str = "minerva"

    # Google Cloud Storage
    GCS_BUCKET_NAME: str

    # Twilio
    TWILIO_ACCOUNT_SID: str
    TWILIO_AUTH_TOKEN: str
    TWILIO_WHATSAPP_FROM: str  # e.g. "whatsapp:+14155238886"

    # Hardware API key (bcrypt hash)
    DEVICE_API_KEY_HASH: str

    # EHRbase
    EHRBASE_URL: str = "http://localhost:8083/ehrbase/rest/openehr/v1"
    EHRBASE_TEMPLATE_ID: str = "minerva_encounter"

    # CORS
    ALLOWED_ORIGINS: str = "http://localhost:3000"

    class Config:
        env_file = ".env"


settings = Settings()
