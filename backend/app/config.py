# app/config.py

from pydantic_settings import BaseSettings
from pathlib import Path


class Settings(BaseSettings):
    # Paths
    model_path: str
    vectorstore_path: str

    # Chroma
    chroma_db_impl: str = "duckdb"

    # Backend server config
    backend_host: str = "127.0.0.1"
    backend_port: int = 8000

    class Config:
        env_file = str(Path.cwd().parent / ".env")
        env_file_encoding = "utf-8"
        extra = "ignore"   # <-- IMPORTANT


settings = Settings()
