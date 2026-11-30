"""Settings, all from environment variables (see .env.example)."""
import os
from pathlib import Path


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).lower() in ("1", "true", "yes", "on")


class Settings:
    data_dir = Path(os.getenv("DATA_DIR", "./data")).resolve()
    database_url = os.getenv("DATABASE_URL", "")  # empty -> sqlite in DATA_DIR
    redis_url = os.getenv("REDIS_URL", "")        # empty -> jobs run in a background thread (dev)
    secret_key = os.getenv("SECRET_KEY", "change-me")
    base_url = os.getenv("BASE_URL", "http://localhost:8000")
    allow_signup = _bool("ALLOW_SIGNUP", True)

    llm_provider = os.getenv("LLM_PROVIDER", "openai")   # openai | fake (tests)
    openai_api_key = os.getenv("OPENAI_API_KEY", "")
    openai_model = os.getenv("OPENAI_MODEL", "gpt-5.5")
    openai_base_url = os.getenv("OPENAI_BASE_URL", "") or None

    whisper_model = os.getenv("WHISPER_MODEL", "small.en")
    max_reference_videos = int(os.getenv("MAX_REFERENCE_VIDEOS", "5"))
    reference_max_minutes = float(os.getenv("REFERENCE_MAX_MINUTES", "25"))
    frame_every_s = float(os.getenv("FRAME_EVERY_S", "4"))

    @property
    def db_url(self) -> str:
        return self.database_url or f"sqlite:///{self.data_dir / 'stylecut.db'}"


settings = Settings()
settings.data_dir.mkdir(parents=True, exist_ok=True)
