"""The CI workflow keeps the jobs the master doc asks for (§12)."""

from pathlib import Path

import yaml

WORKFLOW = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "ci.yml"


def _jobs() -> dict[str, dict]:
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]


def test_ci_has_every_required_job() -> None:
    names = {job["name"] for job in _jobs().values()}
    assert names == {
        "Repo hygiene",
        "Lint, type-check, test",
        "Dashboard type-check, test, build",
        "Dependency audit",
        "Docker stack smoke test",
    }


def test_every_job_after_the_hygiene_check_waits_for_it() -> None:
    for key, job in _jobs().items():
        if key != "guard":
            assert job.get("needs") == "guard", key


def test_dependency_audit_covers_python_and_dashboard_packages() -> None:
    steps = " ".join(step.get("run", "") for step in _jobs()["audit"]["steps"])
    assert "pip-audit" in steps
    assert "npm audit --omit=dev --audit-level=high" in steps
