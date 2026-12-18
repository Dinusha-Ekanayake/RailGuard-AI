"""CLI: ``python -m scripts.sdd check`` (run from the repo root)."""

import argparse
import io
import sys
from pathlib import Path

from scripts.sdd.check import format_report, run_all


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="scripts.sdd")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check", help="run the quality gate")
    return parser


def main(argv: list[str] | None = None, root: Path | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):  # Windows consoles default to cp1252
            stream.reconfigure(encoding="utf-8", errors="replace")
    _parser().parse_args(argv)
    results = run_all(root or Path.cwd())
    print(format_report(results))
    return 0 if all(r.ok for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
