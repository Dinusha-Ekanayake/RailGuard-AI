"""Rule-engine thresholds. Every assumption is configurable and reported with each event."""

from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field


class RuleConfig(BaseModel):
    """Simulation thresholds. These are illustrative values, not railway safety limits."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    reaction_time_s: float = Field(default=5.0, ge=0)
    braking_decel_mps2: float = Field(default=0.7, gt=0)
    min_separation_margin_m: float = Field(default=200.0, ge=0)
    ttc_warning_s: float = Field(default=120.0, gt=0)
    head_on_ttc_s: float = Field(default=180.0, gt=0)
    overspeed_tolerance_mps: float = Field(default=0.5, ge=0)
    stale_after_s: float = Field(default=10.0, gt=0)


def load_rule_config(path: str | Path) -> RuleConfig:
    with Path(path).open(encoding="utf-8") as handle:
        return RuleConfig.model_validate(yaml.safe_load(handle) or {})
