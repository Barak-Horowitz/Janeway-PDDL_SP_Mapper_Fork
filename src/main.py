# Main entry point for generating the state plan from PDDL inputs.

from pathlib import Path

from io_utils import save_json_to_file
from json_skeleton import create_initial_json
from pddl_parser import parse_action_effects
from populate import (
    populate_constraints,
    populate_goal_episodes,
    populate_state_space,
    populate_value_episodes,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
PDDL_DIR = PROJECT_ROOT / "pddl"
OUTPUT_DIR = PROJECT_ROOT / "output"


def main() -> None:
    """Generate and save a populated state-plan JSON from PDDL inputs."""
    state_plan = create_initial_json()

    complex_pddl_plan = """
    0.0: load(package1, truck1, city1) [1.0]
    1.0: drive(truck1, city1, city2) [3.0]
    4.0: load(package2, truck1, city2) [1.0]
    4.1: unload(package1, truck1, city2) [1.0]
    5.1: drive(truck1, city2, city3) [3.0]
    8.1: unload(package2, truck1, city3) [1.0]
    """

    simple_pddl_plan = """
    0.0: load(package1, truck1, city1) [1.0]
    1.0: drive(truck1, city1, city2) [3.0]
    4.0: unload(package1, truck1, city2) [1.0]
    """

    rover_pddl_plan = """
    0.0: orbiter-available(orbiter1) [60.0]
    0.0: drive(rover1, start, science1) [20.0]
    20.0: science(rover1, science1) [25.0]
    45.0: drive(rover1, science1, science2)[20.0]
    65.0: comm(rover1, orbiter1) [20.0]
    105.0: science(rover1, science2) [20.0]
    """

    ipc_demo_plan = """
    lift(hoist0, crate1, pallet0, depot0)
    lift(hoist1, crate0, pallet1, distributor0)
    load(hoist0, crate1, truck1, depot0)
    drive(truck1, depot0, distributor0)
    load(hoist1, crate0, truck1, distributor0)
    unload(hoist1, crate1, truck1, distributor0)
    drive(truck1, distributor0, distributor1)
    drop(hoist1, crate1, pallet1, distributor0)
    unload(hoist2, crate0, truck1, distributor1)
    drop(hoist2, crate0, pallet2, distributor1)
    """

    pddl_plan = ipc_demo_plan

    domain_file = PDDL_DIR / "depot_domain.pddl"
    problem_file = PDDL_DIR / "depot_problem.pddl"

    action_counts = populate_state_space(
        state_plan, pddl_plan, str(domain_file), str(problem_file)
    )
    parse_action_effects(str(domain_file))

    populate_constraints(state_plan, pddl_plan, str(domain_file), str(problem_file), action_counts)
    populate_goal_episodes(state_plan, pddl_plan, str(domain_file), str(problem_file), action_counts)
    populate_value_episodes(state_plan, pddl_plan, str(domain_file), str(problem_file), action_counts)

    OUTPUT_DIR.mkdir(exist_ok=True)
    save_json_to_file(state_plan, str(OUTPUT_DIR / "state_plan_populated.json"))


if __name__ == "__main__":
    main()
