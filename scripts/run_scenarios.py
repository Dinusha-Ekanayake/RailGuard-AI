"""Run every synthetic scenario through the rule engine and check expected outcomes (spec 005).

Usage: python -m scripts.run_scenarios [--scenarios DIR] [--rules YAML] [--out JSON]

Exits with status 1 when any scenario's rule events differ from its stored expectation, so
CI fails when behaviour changes unexpectedly (master doc §8.3).
"""

import argparse
import sys
from pathlib import Path

from railguard.safety_rules.config import load_rule_config
from railguard.safety_rules.runner import outcomes_to_json, run_scenario
from railguard.simulation.scenario import load_scenarios

ROOT = Path(__file__).resolve().parent.parent


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenarios", type=Path, default=ROOT / "configs" / "scenarios")
    parser.add_argument("--rules", type=Path, default=ROOT / "configs" / "safety_rules.yaml")
    parser.add_argument("--out", type=Path, default=None, help="write the JSON report here")
    args = parser.parse_args(argv)

    config = load_rule_config(args.rules)
    outcomes = [run_scenario(s, config) for s in load_scenarios(args.scenarios)]
    for o in outcomes:
        status = "PASS" if o.passed else "FAIL"
        fired = ", ".join(sorted(o.fired)) or "none"
        print(f"{status} {o.scenario.scenario_id} {o.scenario.name}: fired {fired}")
        if not o.passed:
            print(f"     missing={sorted(o.missing)} unexpected={sorted(o.unexpected)}")
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(outcomes_to_json(outcomes, config), encoding="utf-8", newline="\n")
    passed = sum(o.passed for o in outcomes)
    print(f"{passed}/{len(outcomes)} scenarios match their expected outcomes (synthetic data)")
    return 0 if passed == len(outcomes) else 1


if __name__ == "__main__":
    sys.exit(main())
