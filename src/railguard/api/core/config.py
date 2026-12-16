"""Settings from environment variables (prefix ``RAILGUARD_``) with safe local defaults."""

import os
from pathlib import Path

from pydantic import BaseModel, ConfigDict

ROOT = Path(__file__).resolve().parents[4]


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True)

    database_url: str = "sqlite:///./railguard.db"
    scenarios_dir: Path = ROOT / "configs" / "scenarios"
    rules_config: Path = ROOT / "configs" / "safety_rules.yaml"
    cors_origins: tuple[str, ...] = ("http://localhost:3000",)
    stream_max_interval_ms: int = 2000

    @classmethod
    def from_env(cls) -> "Settings":
        env = os.environ
        values: dict[str, object] = {}
        if url := env.get("RAILGUARD_DATABASE_URL"):
            values["database_url"] = url
        if path := env.get("RAILGUARD_SCENARIOS_DIR"):
            values["scenarios_dir"] = Path(path)
        if path := env.get("RAILGUARD_RULES_CONFIG"):
            values["rules_config"] = Path(path)
        if origins := env.get("RAILGUARD_CORS_ORIGINS"):
            values["cors_origins"] = tuple(o.strip() for o in origins.split(",") if o.strip())
        return cls.model_validate(values)
