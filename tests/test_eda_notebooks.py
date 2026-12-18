"""The EDA notebooks' code runs end to end on synthetic data (spec 010)."""

import ast
from pathlib import Path
from typing import Any

import pytest

from scripts import build_eda_notebook as nb
from tests.fra_synthetic import write_form54
from tests.track_synthetic import write_track_csv

ALLOWED_IMPORTS = {"pathlib", "matplotlib", "numpy", "pandas", "yaml", "railguard"}


def _code(cells: nb.Cells) -> list[str]:
    return [source for kind, source in cells if kind == "code"]


@pytest.mark.parametrize("key", sorted(nb.NOTEBOOKS))
def test_cells_compile_and_import_only_project_modules(key: str) -> None:
    _, cells = nb.NOTEBOOKS[key]
    assert cells[0][0] == "md"
    for source in _code(cells):
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                roots = {alias.name.split(".")[0] for alias in node.names}
            elif isinstance(node, ast.ImportFrom):
                roots = {(node.module or "").split(".")[0]}
            else:
                continue
            assert roots <= ALLOWED_IMPORTS, roots
            assert not any(isinstance(n, ast.FunctionDef) for n in ast.walk(tree))


def _run(cells: nb.Cells, data: Path) -> dict[str, Any]:
    pytest.importorskip("matplotlib")
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    namespace: dict[str, Any] = {}
    code = _code(cells)
    exec(compile(code[0], "setup", "exec"), namespace)  # noqa: S102
    namespace["CSV"], namespace["SHA"] = data, None
    for i, source in enumerate(code[1:], start=1):
        exec(compile(source, f"cell {i}", "exec"), namespace)  # noqa: S102
        plt.close("all")
    return namespace


def test_track_notebook_runs_on_synthetic_data(tmp_path: Path) -> None:
    csv = write_track_csv(tmp_path / "v.csv", seconds=120.0)
    ns = _run(nb.TRACK_CELLS, csv)
    assert ns["report"].rows > 0
    assert len(ns["fixes"]) > 0 and "location_confidence" in ns["aligned"]
    assert len(ns["features"]) > 0 and ns["cols"]


def test_fra_notebook_runs_on_synthetic_data(tmp_path: Path) -> None:
    ns = _run(nb.FRA_CELLS, write_form54(tmp_path / "f.csv"))
    assert len(ns["accidents"]) < len(ns["reports"])
    assert ns["summary"]["caveats"]
    assert ns["yearly"]["accidents"].sum() == len(ns["accidents"])


def test_main_keeps_existing_notebooks_unless_forced(tmp_path: Path) -> None:
    pytest.importorskip("nbformat")
    import nbformat

    written = nb.main(["02", "03"], out_dir=tmp_path)
    assert [p.name for p in written] == ["02_track_dataset_eda.ipynb", "03_fra_form54_eda.ipynb"]
    notebook = nbformat.read(written[0], as_version=4)
    assert len(notebook.cells) == len(nb.TRACK_CELLS)
    assert nb.main(["02"], out_dir=tmp_path) == []
    assert len(nb.main(["02", "--force"], out_dir=tmp_path)) == 1


def test_committed_notebooks_exist_and_match_the_builder() -> None:
    import json

    for name, cells in nb.NOTEBOOKS.values():
        path = nb.ROOT / "notebooks" / name
        assert path.exists(), name
        stored = json.loads(path.read_text(encoding="utf-8"))
        sources = ["".join(c["source"]) for c in stored["cells"]]
        assert sources == [source for _, source in cells], name
