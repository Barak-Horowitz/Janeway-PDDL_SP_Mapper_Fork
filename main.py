# Main entry point for generating the state plan from PDDL inputs.

from json_skeleton import create_initial_json
from populate import *
from io_utils import save_json_to_file

def main() -> None:
    """Generate and save a populated state-plan JSON from PDDL inputs."""
    state_plan = create_initial_json()

    complex_pddl_plan = """
    0.0: load(package1, truck1, city1) [1.0]
    1.0: drive(truck1, city1, city2) [3.0]
    4.0: unload(package1, truck1, city2) [1.0]
    5.1: load(package1, truck1, city2) [1.0]
    5.1: load(package2, truck1, city2) [1.0]
    6.1: drive(truck1, city2, city1) [3.0]
    9.1: unload(package2, truck1, city1) [1.0]
    10.1: drive(truck1, city1, city2) [3.0]
    13.2: drive(truck1, city2, city3) [3.0]
    16.2: unload(package1, truck1, city3) [1.0]
    """

    fixed_complex_pddl_plan = """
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

    pddl_plan = fixed_complex_pddl_plan

    domain_file = "new_domain.pddl"
    problem_file = "new_problem.pddl"

    action_counts = populate_state_space(state_plan, pddl_plan, domain_file, problem_file)
    action_effects = parse_action_effects(domain_file)

    populate_constraints(state_plan, pddl_plan, domain_file, problem_file, action_counts)
    populate_goal_episodes(state_plan, pddl_plan, domain_file, problem_file, action_counts)
    populate_value_episodes(state_plan, pddl_plan, domain_file, problem_file, action_counts)

    save_json_to_file(state_plan, "state_plan_populated_2.json")


if __name__ == "__main__":
    main()

