"""Application configuration for NextGen RescueSwarm AI."""

from pathlib import Path
from typing import List, Optional
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Centralized runtime settings loaded from environment variables or .env."""

    APP_NAME: str = "AER-SCLS"
    APP_FULL_NAME: str = "Autonomous Emergency Response & Supply Chain Logistics Swarm"
    APP_VERSION: str = "2.1.0"
    DEMO_MODE: bool = True

    DATABASE_URL: str = f"sqlite:///{(BASE_DIR / 'rescueswarm.db').as_posix()}"

    JWT_SECRET_KEY: str = "rescueswarm-local-dev-secret-change-me"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 720

    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "qwen2.5:7b"
    OLLAMA_VISION_MODEL: str = "qwen2.5vl:3b"
    AI_PROVIDER_PRIORITY: str = "local,cloud,fallback"

    GEMINI_API_KEY: Optional[str] = None
    GEMINI_MODEL: str = "gemini-2.0-flash"
    OPENAI_API_KEY: Optional[str] = None
    OPENAI_MODEL: str = "gpt-4o-mini"

    OSRM_BASE_URL: str = "https://router.project-osrm.org"
    WEATHER_API_PROVIDER: str = "open-meteo"
    OPENWEATHER_API_KEY: Optional[str] = None

    UPLOAD_DIR: str = str(BASE_DIR / "uploads")
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"
    RATE_LIMIT_PER_MINUTE: int = 240

    @model_validator(mode="after")
    def require_production_jwt_secret(self):
        if not self.DEMO_MODE and (
            self.JWT_SECRET_KEY == "rescueswarm-local-dev-secret-change-me"
            or len(self.JWT_SECRET_KEY) < 32
        ):
            raise ValueError(
                "Set JWT_SECRET_KEY to a unique secret of at least 32 characters when DEMO_MODE=false."
            )
        return self

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


settings = Settings()
Path(settings.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
