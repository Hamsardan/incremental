"""Central settings. Values come from .env, with safe defaults. Never hard-code secrets."""
import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[3]
load_dotenv(ROOT / ".env")


def path(env_name, default):
    return ROOT / os.getenv(env_name, default)


@dataclass
class Settings:
    chat_model: str = os.getenv("CHAT_MODEL", "gemini-3.5-flash-lite")
    embedding_model: str = os.getenv("EMBEDDING_MODEL", "models/gemini-embedding-001")

    chroma_directory: Path = path("CHROMA_DIRECTORY", "storage/chroma_db")
    chroma_collection: str = os.getenv("CHROMA_COLLECTION", "knowledgehub_claims")
    memory_db: Path = path("MEMORY_DB", "storage/memory.db")

    raw_data_dir: Path = path("RAW_DATA_DIR", "data/raw")
    structured_data_dir: Path = path("STRUCTURED_DATA_DIR", "data/structured_data")
    metadata_file: Path = path("METADATA_FILE", "data/metadata/document_metadata.json")
    checkpoint_db: Path = path("CHECKPOINT_DB", "storage/checkpoints.db")
    review_db: Path = path("REVIEW_DB", "storage/reviews.db")
    
    chunk_size: int = int(os.getenv("CHUNK_SIZE", "500"))
    chunk_overlap: int = int(os.getenv("CHUNK_OVERLAP", "100"))
    retrieval_k: int = int(os.getenv("RETRIEVAL_K", "8"))
    history_window: int = int(os.getenv("HISTORY_WINDOW", "6"))
    users_db: Path = path("USERS_DB", "storage/users.db")





settings = Settings()