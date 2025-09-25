import os
from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings
from dotenv import load_dotenv

load_dotenv()

class Settings(BaseSettings):
    OPENAI_API_KEY: str = Field(default_factory=lambda: os.getenv("OPENAI_API_KEY", ""))
    SECRET_KEY: str = Field(default_factory=lambda: os.getenv("SECRET_KEY", "super-secret-change-me"))
    JWT_ALGORITHM: str = "HS256"

    DB_NAME: str = Field(default_factory=lambda: os.getenv("DB_NAME", "postgres"))
    DB_USER: str = Field(default_factory=lambda: os.getenv("DB_USER", "postgres"))
    DB_PASSWORD: str = Field(default_factory=lambda: os.getenv("DB_PASSWORD", "postgres"))
    DB_HOST: str = Field(default_factory=lambda: os.getenv("DB_HOST", "localhost"))
    DB_PORT: str = Field(default_factory=lambda: os.getenv("DB_PORT", "5432"))

    class Config:
        case_sensitive = True

@lru_cache
def get_settings() -> Settings:
    return Settings()
