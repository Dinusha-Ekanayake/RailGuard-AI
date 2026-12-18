"""Generate the EDA notebooks in ``notebooks/``. They only call ``railguard`` modules.

    python -m scripts.build_eda_notebook            # write the notebooks that are missing
    python -m scripts.build_eda_notebook --force 02 # rewrite one (its outputs are lost)

Each notebook's first code cell sets the data path from the experiment config. The tests
run every code cell on synthetic data by replacing that path.
"""

import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
Cells = list[tuple[str, str]]

FIND_ROOT = """ROOT = Path.cwd()
while not (ROOT / "pyproject.toml").exists():
    ROOT = ROOT.parent"""

METROPT_CELLS: Cells = [
    (
        "md",
        "# MetroPT-3 EDA (spec 001)\n\nLogic lives in `src/railguard`; this notebook only calls it. "
        "Unlabelled rows are **unknown**, not healthy. Timestamps are naive local time.",
    ),
    (
        "code",
        """from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from railguard.data.labels import FAILURE, assign_labels, load_failure_windows
from railguard.data.metropt3 import (
    ANALOG_COLUMNS,
    DIGITAL_COLUMNS,
    load_metropt3,
    validate_metropt3,
)
from railguard.preprocessing.quality import quality_report
from railguard.preprocessing.segments import assign_segments

"""
        + FIND_ROOT
        + """
CSV = ROOT / "datasets/raw/metropt+3+dataset/MetroPT3(AirCompressor).csv"
SHA = "db30ccb4ea402e3c8bf2c99db06e288d4f2a772f6928f9dbe26a920d69793e24"
HORIZON = pd.Timedelta(hours=24)  # configurable assumption, not a fact""",
    ),
    (
        "code",
        """df, meta = load_metropt3(CSV, SHA)
validate_metropt3(df)
windows = load_failure_windows(ROOT / "configs/metropt3_failure_windows.yaml")
df["segment_id"] = assign_segments(df["timestamp"], 60.0)
df["label"] = assign_labels(df["timestamp"], windows, HORIZON)
report = quality_report(df.drop(columns=["segment_id", "label"]), digital_columns=DIGITAL_COLUMNS)
print(meta.rows, "rows;", report.gap_count, "gaps >60 s;", report.gap_count_over_1h, "gaps >1 h")
print("interval seconds:", report.interval_seconds)
df["label"].value_counts()""",
    ),
    ("md", "## Gap timeline"),
    (
        "code",
        """gaps = pd.DataFrame(report.gaps)
gaps["end"] = pd.to_datetime(gaps["end"])
fig, ax = plt.subplots(figsize=(12, 3))
ax.stem(gaps["end"], gaps["seconds"] / 3600, markerfmt=".")
for w in windows:
    ax.axvspan(w.start, w.end, color="red", alpha=0.3)
ax.set_ylabel("gap (h)")
ax.set_title("Gaps over 60 s (red = reported failure windows)")
plt.show()""",
    ),
    ("md", "## Analogue signals over the full period (1-hour means)"),
    (
        "code",
        """hourly = df.set_index("timestamp")[list(ANALOG_COLUMNS)].resample("1h").mean()
fig, axes = plt.subplots(len(ANALOG_COLUMNS), 1, figsize=(12, 14), sharex=True)
for ax, col in zip(axes, ANALOG_COLUMNS, strict=True):
    ax.plot(hourly.index, hourly[col], lw=0.5)
    for w in windows:
        ax.axvspan(w.start, w.end, color="red", alpha=0.3)
    ax.set_ylabel(col)
plt.tight_layout()
plt.show()""",
    ),
    ("md", "## Around each event window (±24 h)"),
    (
        "code",
        """for w in windows:
    seg = df[(df["timestamp"] >= w.start - HORIZON) & (df["timestamp"] <= w.end + HORIZON)]
    fig, axes = plt.subplots(len(ANALOG_COLUMNS), 1, figsize=(12, 12), sharex=True)
    for ax, col in zip(axes, ANALOG_COLUMNS, strict=True):
        ax.plot(seg["timestamp"], seg[col], lw=0.5)
        ax.axvspan(w.start, w.end, color="red", alpha=0.25)
        ax.set_ylabel(col)
    axes[0].set_title(f"Event {w.id}: {w.start} to {w.end} ({len(seg)} rows)")
    plt.tight_layout()
    plt.show()""",
    ),
    ("md", "## Digital signal states"),
    (
        "code",
        """state = pd.DataFrame({
    "share_on": df[list(DIGITAL_COLUMNS)].mean(),
    "share_on_in_failure_windows": df.loc[df["label"] == FAILURE, list(DIGITAL_COLUMNS)].mean(),
})
print(state.round(3))
runs = {}
for col in DIGITAL_COLUMNS:
    run_id = (df[col] != df[col].shift()).cumsum()
    runs[col] = df.groupby(run_id)["timestamp"].agg(lambda t: (t.iloc[-1] - t.iloc[0]).total_seconds() + 10)
fig, ax = plt.subplots(figsize=(10, 4))
ax.boxplot([runs[c] for c in DIGITAL_COLUMNS], tick_labels=DIGITAL_COLUMNS, showfliers=False)
ax.set_ylabel("run duration (s)")
ax.tick_params(axis="x", rotation=45)
plt.show()""",
    ),
]


TRACK_CELLS: Cells = [
    (
        "md",
        "# Track environmental dataset EDA (spec 003)\n\nZenodo 17607068 `vibration_raw.csv`: "
        "onboard IMU, environment and GPS on a Madrid to Barcelona test run. The data has "
        "**no inspection labels**, so an unusual vibration window is a lead for review, never a "
        "track defect. Logic lives in `src/railguard`; this notebook only calls it.",
    ),
    (
        "code",
        """from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from railguard.data.track_vibration import ACC_COLUMNS, TIMESTAMP_COL, load_track_vibration
from railguard.track.experiment import load_track_experiment_config
from railguard.track.features import prepare, track_window_features
from railguard.track.gps import align_gps, gps_fixes
from railguard.track.quality import track_quality_report

"""
        + FIND_ROOT
        + """
CONFIG = load_track_experiment_config(ROOT / "configs/exp003_track_vibration.yaml")
CSV = ROOT / CONFIG.dataset_path
SHA = CONFIG.sha256""",
    ),
    ("md", "## Load, schema and quality"),
    (
        "code",
        """df, meta, cmap = load_track_vibration(CSV, SHA, CONFIG.column_overrides)
report = track_quality_report(df, cmap, CONFIG.gap_threshold_s)
print(report.rows, "rows;", f"{report.duration_s / 3600:.2f} h;", report.gap_count, "gaps;",
      report.duplicate_timestamps, "duplicate timestamps")
print("mapped:", report.mapped_columns)
print("unmapped:", report.unmapped_columns)
print("interval seconds:", report.interval_seconds)
pd.DataFrame(report.value_ranges).T""",
    ),
    (
        "md",
        "## Sampling intervals\n\nThe nominal rate is 40 Hz (0.025 s); gaps and jitter are measured, not assumed.",
    ),
    (
        "code",
        """dt = df[TIMESTAMP_COL].diff().dt.total_seconds().dropna()
fig, ax = plt.subplots(figsize=(10, 3))
ax.hist(dt.clip(upper=dt.quantile(0.999)), bins=100)
ax.set_xlabel("seconds between samples")
ax.set_yscale("log")
plt.show()""",
    ),
    ("md", "## Accelerometer axes (1 s means and standard deviations)"),
    (
        "code",
        """per_second = df.set_index(TIMESTAMP_COL)[list(ACC_COLUMNS)].resample("1s")
means, spreads = per_second.mean(), per_second.std()
fig, axes = plt.subplots(len(ACC_COLUMNS), 1, figsize=(12, 8), sharex=True)
for ax, col in zip(axes, ACC_COLUMNS, strict=True):
    ax.plot(means.index, means[col], lw=0.5, label="mean")
    ax.plot(spreads.index, spreads[col], lw=0.5, label="std")
    ax.set_ylabel(col)
axes[0].legend()
plt.tight_layout()
plt.show()""",
    ),
    (
        "md",
        "## GPS path and location confidence\n\nPositions are checked for validity and implausible jumps before any window is placed on the route.",
    ),
    (
        "code",
        """print("GPS quality:", report.gps)
fixes = gps_fixes(df, CONFIG.gps)
times = pd.DatetimeIndex(df[TIMESTAMP_COL].dropna().iloc[:: int(CONFIG.features.sample_rate_hz)])
aligned = align_gps(times, fixes, CONFIG.gps)
print(aligned["location_confidence"].value_counts())
if len(fixes):
    fig, ax = plt.subplots(figsize=(7, 6))
    ax.plot(fixes["lon"], fixes["lat"], lw=0.8)
    ax.set_xlabel("longitude")
    ax.set_ylabel("latitude")
    ax.set_title(f"{len(fixes)} distinct fixes, {fixes['chainage_m'].iloc[-1] / 1000:.1f} km")
    ax.set_aspect(1 / np.cos(np.radians(fixes["lat"].mean())))
    plt.show()""",
    ),
    (
        "md",
        "## Window features\n\nFeatures are computed by `railguard.track.features` on the same windows as EXP-003.",
    ),
    (
        "code",
        """features = track_window_features(prepare(df, CONFIG.features), CONFIG.features)
print(features.shape)
cols = [c for c in features.columns if c.startswith(("acc_z__std__", "acc_z__kurtosis__"))]
features[cols].describe().T""",
    ),
    (
        "code",
        """fig, axes = plt.subplots(1, len(cols), figsize=(4 * len(cols), 3), squeeze=False)
for ax, col in zip(axes[0], cols, strict=True):
    ax.hist(features[col].dropna(), bins=60)
    ax.set_title(col)
plt.tight_layout()
plt.show()""",
    ),
]

FRA_CELLS: Cells = [
    (
        "md",
        "# FRA Form 54 EDA (spec 004)\n\nRail equipment accident and incident reports. "
        "These are **historical statistics**: counts without an exposure denominator, US only, "
        "above a reporting threshold, and some fields are filled after the event. They do not "
        "predict collisions. Logic lives in `src/railguard`; this notebook only calls it.",
    ),
    (
        "code",
        """from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import yaml

from railguard.data.fra_form54 import load_form54
from railguard.fra.accidents import build_accidents
from railguard.fra.analysis import cause_group, describe

"""
        + FIND_ROOT
        + """
CONFIG = yaml.safe_load((ROOT / "configs/fra_form54.yaml").read_text(encoding="utf-8"))
CSV = ROOT / CONFIG["dataset"]["path"]
SHA = CONFIG["dataset"].get("sha256")""",
    ),
    (
        "md",
        "## Reports to unique accidents\n\nOne accident can have several reports (one per railroad). The grain is fixed before any count.",
    ),
    (
        "code",
        """reports, meta, cmap = load_form54(CSV, SHA, CONFIG["dataset"].get("column_overrides"))
accidents, dedupe = build_accidents(reports, bool(CONFIG["grain"]["match_by_place_time"]))
print(len(reports), "report rows ->", len(accidents), "accidents")
print(dedupe.to_dict())
summary = describe(accidents, dedupe, cmap)
summary["caveats"]""",
    ),
    ("md", "## Accidents per year"),
    (
        "code",
        """yearly = pd.DataFrame(summary["by_year"]).set_index("year")
fig, ax = plt.subplots(figsize=(10, 3))
ax.bar(yearly.index, yearly["accidents"])
ax.set_ylabel("accidents (counts, no exposure)")
plt.show()
yearly""",
    ),
    ("md", "## Type and cause group"),
    (
        "code",
        """fig, axes = plt.subplots(1, 2, figsize=(12, 4))
if "accident_type" in accidents.columns:
    accidents["accident_type"].value_counts().head(10).plot.barh(ax=axes[0], title="type")
if "cause_code" in accidents.columns:
    accidents["cause_code"].map(cause_group).value_counts().plot.barh(ax=axes[1], title="cause group")
plt.tight_layout()
plt.show()""",
    ),
    ("md", "## Missing values in the summary fields"),
    (
        "code",
        """fields = [c for c in ("total_damage", "killed", "injured", "train_speed", "state", "cause_code")
          if c in accidents.columns]
accidents[fields].isna().mean().round(3).to_frame("share missing")""",
    ),
]

NOTEBOOKS: dict[str, tuple[str, Cells]] = {
    "01": ("01_metropt3_eda.ipynb", METROPT_CELLS),
    "02": ("02_track_dataset_eda.ipynb", TRACK_CELLS),
    "03": ("03_fra_form54_eda.ipynb", FRA_CELLS),
}


def build(cells: Cells, out: Path) -> Path:
    import nbformat
    from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

    nb = new_notebook()
    nb.cells = [new_markdown_cell(s) if kind == "md" else new_code_cell(s) for kind, s in cells]
    nb.metadata["kernelspec"] = {
        "name": "python3",
        "display_name": "Python 3",
        "language": "python",
    }
    nbformat.write(nb, out)
    return out


def main(argv: list[str] | None = None, out_dir: Path = ROOT / "notebooks") -> list[Path]:
    parser = argparse.ArgumentParser(description="Generate the EDA notebooks.")
    parser.add_argument("which", nargs="*", choices=sorted(NOTEBOOKS), help="default: all")
    parser.add_argument("--force", action="store_true", help="overwrite existing notebooks")
    args = parser.parse_args(argv)
    written = []
    for key in args.which or sorted(NOTEBOOKS):
        name, cells = NOTEBOOKS[key]
        out = out_dir / name
        if out.exists() and not args.force:
            print(f"kept {out.name} (exists; use --force to rewrite it)")
            continue
        written.append(build(cells, out))
        print(f"wrote {out.name}")
    return written


if __name__ == "__main__":
    main()
