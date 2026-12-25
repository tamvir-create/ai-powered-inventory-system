import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env")


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


class Settings:
    env: str = os.getenv("APP_ENV", "development")

    postgres_host: str = os.getenv("POSTGRES_HOST", "127.0.0.1")
    postgres_port: int = _int("POSTGRES_PORT", 5432)
    postgres_db: str = os.getenv("POSTGRES_DB", "smart_woven_pants_inventory")
    postgres_user: str = os.getenv("POSTGRES_USER", "postgres")
    postgres_password: str = os.getenv("POSTGRES_PASSWORD", "")

    jwt_secret_key: str = os.getenv("JWT_SECRET_KEY", "")
    jwt_algorithm: str = os.getenv("JWT_ALGORITHM", "HS256")
    access_token_expire_minutes: int = _int("ACCESS_TOKEN_EXPIRE_MINUTES", 480)

    seed_admin_username: str = os.getenv("SEED_ADMIN_USERNAME", "admin")
    seed_admin_password: str = os.getenv("SEED_ADMIN_PASSWORD", "")
    seed_manager_username: str = os.getenv("SEED_MANAGER_USERNAME", "manager")
    seed_manager_password: str = os.getenv("SEED_MANAGER_PASSWORD", "")
    seed_officer_username: str = os.getenv("SEED_OFFICER_USERNAME", "officer")
    seed_officer_password: str = os.getenv("SEED_OFFICER_PASSWORD", "")

    ollama_enabled: bool = os.getenv("OLLAMA_ENABLED", "false").lower() in ("1", "true", "yes")
    ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    ollama_model: str = os.getenv("OLLAMA_MODEL", "qwen3:0.6b")
    ollama_timeout_seconds: int = _int("OLLAMA_TIMEOUT_SECONDS", 20)


settings = Settings()

if not settings.jwt_secret_key:
    raise RuntimeError("JWT_SECRET_KEY is missing. Set it in the .env file.")
