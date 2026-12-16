"""Descriptive summaries of FRA accidents (REQ-004-04). Counts, never rates: Form 54 has no
exposure (train-miles) denominator, and the reporting threshold changes every year."""

import json
import math
from typing import Any

import numpy as np
import pandas as pd

from railguard.data.columns import ColumnMap
from railguard.fra.accidents import DedupeReport

CAUSE_GROUPS: dict[str, str] = {
    "T": "Track, roadbed and structures",
    "S": "Signal and communication",
    "H": "Human factors",
    "E": "Mechanical and electrical",
    "M": "Miscellaneous",
}
SPEED_BINS_MPH: tuple[float, ...] = (0, 10, 25, 50, 80, math.inf)
CAVEATS: tuple[str, ...] = (
    "Only accidents above the FRA monetary reporting threshold are in Form 54, and the "
    "threshold rises most years, so counts across years are not like for like.",
    "There is no exposure denominator (train-miles), so these are counts, not risk rates.",
    "Damage is in nominal dollars as reported, not adjusted for inflation.",
    "Damage, casualties and cause are only known after the event and must never be used "
    "as model inputs for prediction.",
    "The latest year may be incomplete because reports are filed after the event.",
    "US mainline data: context only, not evidence about any other network.",
)


def cause_group(code: object) -> str:
    if not isinstance(code, str) or not code.strip():
        return "Unknown"
    return CAUSE_GROUPS.get(code.strip()[0].upper(), "Unknown")


def _counts(series: pd.Series, top: int | None = None) -> list[dict[str, Any]]:
    counts = series.fillna("Unknown").astype(str).value_counts(sort=False)
    table = counts.rename_axis("value").reset_index(name="accidents")
    table = table.sort_values(["accidents", "value"], ascending=[False, True], kind="stable")
    total = int(table["accidents"].sum())
    if top is not None and len(table) > top:
        rest = int(table["accidents"].iloc[top:].sum())
        table = pd.concat(
            [table.iloc[:top], pd.DataFrame({"value": ["Other"], "accidents": [rest]})]
        )
    return [
        {"value": str(v), "accidents": int(n), "share": round(n / total, 6) if total else 0.0}
        for v, n in zip(table["value"], table["accidents"], strict=True)
    ]


def _r(value: float) -> float | None:
    return None if value is None or not np.isfinite(value) else round(float(value), 2)


def describe(
    accidents: pd.DataFrame, dedupe: DedupeReport, cmap: ColumnMap, top: int = 15
) -> dict[str, Any]:
    """Deterministic JSON-ready summary of accidents by year, type, state, cause, damage,
    casualties and speed."""
    yearly = accidents.groupby("year").agg(accidents=("accident_id", "size"))
    for col in ("killed", "injured", "total_damage"):
        if col in accidents.columns:
            yearly[col] = accidents.groupby("year")[col].sum(min_count=1)
    summary: dict[str, Any] = {
        "grain": dedupe.to_dict(),
        "columns": {"mapped": dict(sorted(cmap.mapping.items())), "unmapped": list(cmap.unmapped)},
        "coverage": {
            "first_date": str(accidents["date"].min().date()) if len(accidents) else None,
            "last_date": str(accidents["date"].max().date()) if len(accidents) else None,
        },
        "by_year": [
            {"year": y, **{k: _r(v) if k != "accidents" else int(v) for k, v in row.items()}}
            for y, row in zip(
                yearly.index.astype("int64").tolist(), yearly.to_dict("records"), strict=True
            )
        ],
        "caveats": list(CAVEATS),
    }
    if "accident_type" in accidents.columns:
        summary["by_type"] = _counts(accidents["accident_type"])
    if "state" in accidents.columns:
        summary["by_state_top"] = _counts(accidents["state"], top)
    if "cause_code" in accidents.columns:
        summary["by_cause_group"] = _counts(accidents["cause_code"].map(cause_group))
        summary["by_cause_code_top"] = _counts(accidents["cause_code"], top)
    if "total_damage" in accidents.columns:
        dmg = accidents["total_damage"].dropna()
        summary["damage_usd_nominal"] = {
            "accidents_with_value": len(dmg),
            "total": _r(float(dmg.sum())),
            **{
                f"p{q}": _r(float(dmg.quantile(q / 100))) if len(dmg) else None
                for q in (50, 90, 99)
            },
            "max": _r(float(dmg.max())) if len(dmg) else None,
        }
    if {"killed", "injured"} <= set(accidents.columns):
        summary["casualties"] = {
            "killed": int(accidents["killed"].fillna(0).sum()),
            "injured": int(accidents["injured"].fillna(0).sum()),
            "accidents_with_fatality": int((accidents["killed"] > 0).sum()),
            "accidents_with_injury": int((accidents["injured"] > 0).sum()),
        }
    if "train_speed" in accidents.columns:
        bins = pd.cut(accidents["train_speed"], SPEED_BINS_MPH, right=False)
        labels = {
            iv: f"{iv.left:g}+" if math.isinf(iv.right) else f"{iv.left:g}-{iv.right:g}"
            for iv in bins.cat.categories
        }
        counts = bins.value_counts(sort=False)
        summary["train_speed_mph"] = [
            {"range": labels[iv], "accidents": int(n)} for iv, n in counts.items()
        ] + [{"range": "unknown", "accidents": int(bins.isna().sum())}]
    return summary


def to_json(summary: dict[str, Any]) -> str:
    return json.dumps(summary, indent=2, sort_keys=True, allow_nan=False)


def results_markdown(summary: dict[str, Any]) -> str:
    g = summary["grain"]
    lines = [
        "# FRA Form 54: accident summary",
        "",
        f"Coverage {summary['coverage']['first_date']} to {summary['coverage']['last_date']}. "
        f"{g['rows_in']} report rows became {g['accidents']} accidents "
        f"({g['joint_accidents']} involved more than one railroad; "
        f"{g['exact_duplicates']} exact duplicate rows and {g['repeated_report_keys']} repeated "
        f"reports removed; {g['missing_date']} rows without a date left out).",
        "",
        "## Accidents per year",
        "",
        "| Year | Accidents | Killed | Injured | Damage (USD, nominal) |",
        "|---|---|---|---|---|",
    ]
    for row in summary["by_year"]:
        lines.append(
            f"| {row['year']} | {row['accidents']} | {_fmt(row.get('killed'))} "
            f"| {_fmt(row.get('injured'))} | {_fmt(row.get('total_damage'))} |"
        )
    for key, title in (
        ("by_type", "Accident type"),
        ("by_cause_group", "Cause group (post-event)"),
        ("by_state_top", "State (top 15)"),
    ):
        if key in summary:
            lines += ["", f"## {title}", "", "| Value | Accidents | Share |", "|---|---|---|"]
            lines += [
                f"| {r['value']} | {r['accidents']} | {r['share']:.1%} |" for r in summary[key]
            ]
    lines += ["", "## Caveats", "", *(f"- {c}" for c in summary["caveats"]), ""]
    return "\n".join(lines)


def _fmt(value: Any) -> str:
    if value is None:
        return "n/a"
    return f"{value:,.0f}"
