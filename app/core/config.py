import os
from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings

from dotenv import load_dotenv

load_dotenv()

class Settings(BaseSettings):
    # Auth
    SECRET_KEY: str = Field(default_factory=lambda: os.getenv("SECRET_KEY", "change-me"))
    JWT_ALGORITHM: str = "HS256"

    # DB
    DB_NAME: str = Field(default_factory=lambda: os.getenv("POSTGRES_NAME", "postgres"))
    DB_USER: str = Field(default_factory=lambda: os.getenv("POSTGRES_USER", "postgres"))
    DB_PASSWORD: str = Field(default_factory=lambda: os.getenv("POSTGRES_PASSWORD", "postgres"))
    DB_HOST: str = Field(default_factory=lambda: os.getenv("POSTGRES_HOST", "postgres"))
    DB_PORT: str = Field(default_factory=lambda: os.getenv("POSTGRES_PORT", "5432"))

    # LLM / Observability
    OLLAMA_HOST: str = Field(default_factory=lambda: os.getenv("OLLAMA_HOST", "http://localhost:11434"))
    OLLAMA_MODEL: str = Field(default_factory=lambda: os.getenv("OLLAMA_MODEL", "gemma3"))
    OPENAI_API_KEY: str = Field(default_factory=lambda: os.getenv("OPENAI_API_KEY", "ollama"))

    # Langfuse (optional)
    LANGFUSE_PUBLIC_KEY: str = Field(default_factory=lambda: os.getenv("LANGFUSE_PUBLIC_KEY", ""))
    LANGFUSE_SECRET_KEY: str = Field(default_factory=lambda: os.getenv("LANGFUSE_SECRET_KEY", ""))
    LANGFUSE_HOST: str = Field(default_factory=lambda: os.getenv("LANGFUSE_HOST", ""))

    class Config:
        case_sensitive = True

@lru_cache
def get_settings() -> Settings:
    return Settings()
