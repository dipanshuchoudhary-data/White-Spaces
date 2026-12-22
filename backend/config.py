"""Application settings loaded from environment variables and optional .env."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Single application settings object loaded from environment and optional .env."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Fixed reference date ("As of") driving every time-based calculation
    as_of_date: date = Field(default=date(2026, 12, 10))

    # Source CSV directory and local runtime paths
    data_dir: Path = Field(default=PROJECT_ROOT / "toolA_coaching")
    draft_store_path: Path = Field(
        default=PROJECT_ROOT / "backend" / "data" / "draft_store.json"
    )
    frontend_dist_dir: Path = Field(default=PROJECT_ROOT / "frontend" / "dist")

    # Flag and GAS thresholds
    inactivity_days: int = Field(default=28, ge=1)
    stagnation_sessions: int = Field(default=3, ge=2)
    commitment_threshold: float = Field(default=0.50, gt=0.0, le=1.0)
    gas_min: int = Field(default=-2)
    gas_max: int = Field(default=2)
    min_level_description_length: int = Field(default=15, ge=1)

    # Single OpenRouter / AI kill-switch configuration (zero hardcoded secrets)
    ai_enabled: bool = Field(default=True)
    openrouter_api_key: Optional[str] = Field(default=None)
    openrouter_base_url: str = Field(default="https://openrouter.ai/api/v1")
    openrouter_model: str = Field(default="openai/gpt-4o-mini")
    ai_max_iterations: int = Field(default=3, ge=1, le=5)
    ai_request_timeout_seconds: int = Field(default=25, ge=5, le=120)

    # Exact ICF wellbeing escalation alert string (Coach-only)
    escalation_alert_text: str = "Refer under the wellbeing protocol"


class RuntimeState:
    """Mutable runtime toggle container decoupled from immutable Settings defaults."""

    def __init__(self, settings: Settings) -> None:
        self._ai_enabled_override: Optional[bool] = None
        self._settings = settings

    @property
    def ai_enabled(self) -> bool:
        if self._ai_enabled_override is not None:
            return self._ai_enabled_override
        return self._settings.ai_enabled

    def set_ai_enabled(self, enabled: bool) -> None:
        self._ai_enabled_override = enabled

    def reset_ai_override(self) -> None:
        self._ai_enabled_override = None


settings = Settings()
runtime_state = RuntimeState(settings)
