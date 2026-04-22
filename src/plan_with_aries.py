"""Plan over a PDDL domain/problem pair using Unified Planning with Aries."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Sequence

import pyparsing


PROJECT_ROOT = Path(__file__).resolve().parents[1]
PDDL_DIR = PROJECT_ROOT / "pddl"
OUTPUT_DIR = PROJECT_ROOT / "output"
DEFAULT_DOMAIN = PDDL_DIR / "example_nondurative_domain.pddl"
DEFAULT_PROBLEM = PDDL_DIR / "example_nondurative_problem.pddl"
DEFAULT_OUTPUT = OUTPUT_DIR / "aries_plan.txt"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Solve a PDDL planning problem with the Aries engine."
    )
    parser.add_argument(
        "--domain",
        type=Path,
        default=DEFAULT_DOMAIN,
        help=f"Path to the PDDL domain file. Default: {DEFAULT_DOMAIN}",
    )
    parser.add_argument(
        "--problem",
        type=Path,
        default=DEFAULT_PROBLEM,
        help=f"Path to the PDDL problem file. Default: {DEFAULT_PROBLEM}",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"Where to write the generated plan. Default: {DEFAULT_OUTPUT}",
    )
    return parser


def _ensure_unified_planning():
    try:
        from unified_planning.io import PDDLReader
        from unified_planning.shortcuts import OneshotPlanner
    except ModuleNotFoundError as exc:
        raise SystemExit(
            "Unified Planning is not installed. Install 'unified-planning' and the "
            "Aries engine plugin before running this script."
        ) from exc

    return PDDLReader, OneshotPlanner


def generate_plan(domain_path: Path, problem_path: Path, output_path: Path) -> str:
    """Solve the given PDDL instance with Aries and save the plan text."""
    PDDLReader, OneshotPlanner = _ensure_unified_planning()

    reader = PDDLReader()
    try:
        problem = reader.parse_problem(str(domain_path), str(problem_path))
    except pyparsing.ParseBaseException as exc:
        raise SystemExit(
            f"Unified Planning could not parse '{domain_path.name}' or "
            f"'{problem_path.name}': {exc}"
        ) from exc

    try:
        with OneshotPlanner(name="aries", problem_kind=problem.kind) as planner:
            result = planner.solve(problem)
    except Exception as exc:
        raise SystemExit(
            "Unable to run the Aries planner through Unified Planning. "
            "Make sure the Aries engine plugin is installed and available."
        ) from exc

    if result.plan is None:
        status = getattr(result, "status", "UNKNOWN")
        raise SystemExit(f"Aries did not return a plan. Status: {status}")

    plan_text = str(result.plan).strip()
    output_path.parent.mkdir(exist_ok=True)
    output_path.write_text(plan_text + "\n", encoding="utf-8")
    return plan_text


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    plan_text = generate_plan(args.domain, args.problem, args.output)
    print(plan_text)
    print(f"\nSaved plan to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
