from pathlib import Path

import pytest

from scripts.sdd import check as gate
from scripts.sdd.__main__ import main
from scripts.sdd.check import StepResult, format_report, scan_wording, signature

# --- check ------------------------------------------------------------------


def test_wording_scan_flags_overclaims_and_allows_negation(tmp_path: Path) -> None:
    src = tmp_path / "src"
    src.mkdir()
    (src / "a.py").write_text(
        '"""Rows are unknown, never healthy."""\nMSG = "failure predicted"\n'
        'OK = "healthy"  # sdd: allow-wording\n'
    )
    result = scan_wording(tmp_path)
    assert not result.ok
    assert result.detail == ('src/a.py:2: MSG = "failure predicted"',)


def test_wording_scan_passes_on_clean_tree(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.py").write_text('MSG = "anomaly detected"\n')
    assert scan_wording(tmp_path).ok


def test_wording_scan_covers_the_dashboard(tmp_path: Path) -> None:
    ui = tmp_path / "frontend" / "src"
    ui.mkdir(parents=True)
    (ui / "Card.tsx").write_text("export const t = <p>Collision prevented</p>;\n")
    result = scan_wording(tmp_path)
    assert not result.ok
    assert result.detail[0].startswith("frontend/src/Card.tsx:1:")


def test_signature_ignores_line_numbers_and_timings() -> None:
    a = [StepResult("mypy", False, ("src/x.py:10: error: bad",))]
    b = [StepResult("mypy", False, ("src/x.py:12: error: bad",))]
    c = [StepResult("mypy", False, ("src/x.py:12: error: other",))]
    assert signature(a) == signature(b) != signature(c)
    assert signature([StepResult("ruff", True, ())]) == ""


def test_report_is_compact() -> None:
    results = [
        StepResult("ruff", True, ()),
        StepResult("pytest", False, ("FAILED tests/t.py::test_x", "TOTAL 100 5 95%")),
    ]
    report = format_report(results).splitlines()
    assert report[0] == "SDD CHECK: FAIL (ruff ok, pytest FAIL)"
    assert "coverage: TOTAL 100 5 95%" in report
    assert report[-1].startswith("SIGNATURE: ")


# --- CLI --------------------------------------------------------------------


def test_cli_check_reports_and_sets_exit_code(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.py").write_text('MSG = "anomaly detected"\n')
    monkeypatch.setattr(gate, "run_step", lambda root, name, args, keep: StepResult(name, True, ()))
    assert main(["check"], root=tmp_path) == 0
    assert capsys.readouterr().out.startswith("SDD CHECK: PASS")
    (tmp_path / "src" / "b.py").write_text('MSG = "collision prevented"\n')
    assert main(["check"], root=tmp_path) == 1
    assert "src/b.py:1:" in capsys.readouterr().out


def test_cli_rejects_unknown_commands() -> None:
    with pytest.raises(SystemExit):
        main(["status"])


def test_run_step_keeps_matching_lines_and_coverage(tmp_path: Path) -> None:
    import re

    script = "print('noise'); print('a.py:3: bad'); print('TOTAL 10 1 90%'); raise SystemExit(1)"
    result = gate.run_step(tmp_path, "pytest", ("-c", script), re.compile(r":\d+:"))
    assert not result.ok
    assert result.detail == ("a.py:3: bad", "TOTAL 10 1 90%")


def test_run_step_falls_back_to_tail_when_nothing_matches(tmp_path: Path) -> None:
    import re

    result = gate.run_step(
        tmp_path, "mypy", ("-c", "print('odd'); raise SystemExit(2)"), re.compile("x^")
    )
    assert result == StepResult("mypy", False, ("odd",))
