

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):

    # ── Auth ───────────────────────────────────────────────────────────────────
    secret_key: str
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    # ── Storage ────────────────────────────────────────────────────────────────
    data_dir: str = "./data/projects"
    upload_root: str = "./data/projects"   # ← alias used by database.py
    max_upload_mb: int = 50

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    # ── ChromaDB ───────────────────────────────────────────────────────────────
    chroma_persist_dir: str = "./data/chroma"

    # ── Embeddings ─────────────────────────────────────────────────────────────
    embedding_model: str = "BAAI/bge-small-en-v1.5"

    # ── Chunking ───────────────────────────────────────────────────────────────
    chunk_size: int = 1400
    chunk_overlap: int = 200

    SQLITE_DB_PATH: str = "./data/agent_factory.db"
    CHROMA_PERSIST_DIR: str = "./data/chroma"

    # ── Database ───────────────────────────────────────────────────────────────
    database_url: str = "sqlite+aiosqlite:///./data/app.db"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()

