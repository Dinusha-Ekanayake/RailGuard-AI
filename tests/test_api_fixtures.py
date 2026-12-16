"""The dashboard's recorded API responses match what the API returns today (spec 007)."""

import json
from pathlib import Path

import pytest

from scripts import export_api_fixtures as exporter


def test_dashboard_fixtures_are_current() -> None:
    committed = json.loads(exporter.DEFAULT_OUT.read_text())
    fresh = exporter.collect()
    stale = sorted(k for k in fresh.keys() | committed.keys() if fresh.get(k) != committed.get(k))
    assert not stale, (
        f"dashboard fixtures are stale for {stale}; run python -m scripts.export_api_fixtures"
    )


def test_pin_only_touches_wall_clock_fields() -> None:
    data = {"created_at": "2026-12-16T13:00:00", "items": [{"created_at": None, "t_s": 3}]}
    assert exporter.pin(data) == {
        "created_at": "2026-01-01T00:00:00",
        "items": [{"created_at": None, "t_s": 3}],
    }


def test_main_writes_the_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(exporter, "collect", lambda: {"/health": {"status": "ok"}})
    out = exporter.main(["--out", str(tmp_path / "x" / "api.json")])
    assert json.loads(out.read_text()) == {"/health": {"status": "ok"}}
