from datetime import datetime
from pydantic import BaseModel, Field


class User(BaseModel):
    google_uid: str
    email: str
    name: str
    picture_url: str
    first_login: datetime = Field(default_factory=datetime.utcnow)
    last_login: datetime = Field(default_factory=datetime.utcnow)
