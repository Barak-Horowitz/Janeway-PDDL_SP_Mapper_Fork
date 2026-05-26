# This module populates the state space with events based on PDDL plans.

from json_skeleton import *
from pddl_parser import *


def _duration_bounds_for_action(durations: Dict[str, tuple], action_name: str):
    """Return duration bounds, defaulting to open-ended support for untimed actions."""
    return durations.get(action_name, (0.0, INFINITY))


def _objects_matching_type(objects: Dict[str, list], type_hierarchy: Dict[str, str], type_name: str) -> list:
    """Return objects declared with ``type_name`` or any descendant type."""
    target_type = type_name.lower()
    matching_objects = []

    for candidate_type, candidate_objects in objects.items():
        current_type = candidate_type.lower()
        while current_type:
            if current_type == target_type:
                matching_objects.extend(candidate_objects)
                break
            current_type = type_hierarchy.get(current_type, "")

    return matching_objects

def populate_state_space(state_plan, pddl_plan, domain_file, problem_file):
    """Populate events and state variables in the state-space section.

    Args:
        state_plan: Mutable target JSON structure.
        pddl_plan: Temporal plan text.
        domain_file: Path to domain PDDL.
        problem_file: Path to problem PDDL.

    Returns:
        Per-action occurrence counts used to generate stable event ids.
    """
    # Add setup events and main boundary events
    events = []
    # Setup phase events
    # events.append(create_event("plan-setup-start"))
    # events.append(create_event("plan-setup-end"))
    # Main plan boundary events
    events.append(create_event("START")) 
    events.append(create_event("END"))
    events.append(create_event("end-goal"))
    
    # Add action-specific start and end events
    actions = parse_pddl_plan(pddl_plan)
    action_annotations = parse_action_annotations(domain_file)
    action_counts = {}
    for start_time, action_name, parameters, duration in actions:
        if action_name not in action_counts:
            action_counts[action_name] = 1
        else:
            action_counts[action_name] += 1
        count = action_counts[action_name]
        action_id = f"{action_name}_{count}"
        is_uncontrollable = action_annotations.get(action_name, {}).get("uncontrollable", False)
        events.append(create_event(f"{action_id}_start"))
        events.append(create_event(f"{action_id}_end", uncontrollable=is_uncontrollable))
    
    # Populate state variables
    predicates = parse_pddl_domain(domain_file)
    type_hierarchy = parse_pddl_types(domain_file)
    objects, init_state, _ = parse_pddl_problem(problem_file)
    
    state_variables = []
    for pred_name, pred_args in predicates.items():
        if not pred_args:
            continue

        obj_names = _objects_matching_type(objects, type_hierarchy, pred_args[0][1])
        for obj_name in obj_names:
            var_name = f"{obj_name}.{pred_name}"
            # Handle boolean predicates and multi-value predicates.
            values = (
                [False, True]
                if len(pred_args) == 1
                else _objects_matching_type(objects, type_hierarchy, pred_args[1][1])
            )
            initial_value = False
            for init_pred, init_args in init_state:
                if init_pred == pred_name and init_args[0] == obj_name:
                    initial_value = init_args[1] if len(init_args) > 1 else True
                    break
            state_variables.append(create_state_variable(var_name, values, initial_value))
    
    state_plan["stateSpace"]["events"] = events  # Add all events to the state space
    state_plan["stateSpace"]["stateVariables"] = state_variables
    state_plan["stateSpace"]["variables"] = []

    return action_counts


def populate_constraints(state_plan: Dict, pddl_plan: str, domain_file: str, problem_file: str, action_counts: Dict[str, int]) -> None:
    """Populate temporal constraints linking plan boundaries and action events.

    Args:
        state_plan: Mutable target JSON structure.
        pddl_plan: Temporal plan text.
        domain_file: Path to domain PDDL.
        problem_file: Path to problem PDDL (currently unused).
        action_counts: Per-action occurrence counts from state-space creation.
    """
    constraints = []
    
    # Setup phase constraints
    # constraints.append(create_constraint(
    #     "plan-setup-start", "plan-setup-end", 0, "Infinity", "setup_duration"
    # ))
    # constraints.append(create_constraint(
    #     "start-event", "plan-setup-start", 0, "Infinity", "link_setup_start"
    # ))
    # constraints.append(create_constraint(
    #     "plan-setup-end", "end-event", 0, "Infinity", "link_setup_end"
    # ))

    # Add activity constraints (existing logic)
    actions = parse_pddl_plan(pddl_plan)
    local_counts = {action: count for action, count in action_counts.items()}
    #constraints.append(create_constraint("START", "plan-end", 0, 1000.0, f"total_plan_duration"))

    # Route all activity ends through the shared goal gateway event.
    # constraints.append(create_constraint("end-goal", "END", 0, "Infinity", "global_goal"))

    # Minimum delay (seconds) between the plan's START event and every
    # episode that starts directly off of it.  A non-zero lower bound gives
    # downstream consumers (monitor, oracle, visualization) a moment to
    # observe the START before any action fires, which keeps the
    # post-START state observations from racing the first action's
    # effects.
    START_BUFFER = 0.5

    for start_time, action_name, _, _ in actions:
        count = local_counts[action_name]
        start_event = f"{action_name}_{count}_start"
        end_event = f"{action_name}_{count}_end"

        # Duration constraint
        # min_duration, max_duration = durations.get(action_name, (1, 3))
        # constraints.append(create_constraint(start_event, end_event, min_duration, max_duration, f"duration_{action_name}_{count}"))

        # Link to plan structure — START → action_start gets a half-second
        # buffer; action_end → end-goal stays open-ended.
        constraints.append(create_constraint("START", start_event, START_BUFFER, "Infinity", f"start_{action_name}_{count}"))
        constraints.append(create_constraint(end_event, "end-goal", 0, "Infinity", f"end_{action_name}_{count}"))

        local_counts[action_name] -= 1

    if not actions:
        constraints.append(create_constraint("START", "end-goal", START_BUFFER, "Infinity", "start_to_goal"))
    
    state_plan["constraints"] = constraints

def populate_goal_episodes(state_plan: Dict, pddl_plan: str, domain_file: str, problem_file: str, action_counts: Dict[str, int]) -> None:
    """Create goal episodes from action preconditions plus a global goal episode.

    Args:
        state_plan: Mutable target JSON structure.
        pddl_plan: Temporal plan text.
        domain_file: Path to domain PDDL.
        problem_file: Path to problem PDDL.
        action_counts: Per-action occurrence counts from state-space creation.
    """
    actions = parse_pddl_plan(pddl_plan)
    action_conditions = parse_action_conditions(domain_file)
    action_parameters = parse_action_parameters(domain_file)
    durations = parse_action_durations(domain_file)
    action_annotations = parse_action_annotations(domain_file)
    goal_episodes = []
    _, _, goal_state = parse_pddl_problem(problem_file)

    local_counts = {action: count for action, count in action_counts.items()}

    for start_time, action_name, parameters, _ in actions:
        count = local_counts[action_name]
        start_event = f"{action_name}_{count}_start"
        end_event = f"{action_name}_{count}_end"
        min_duration, max_duration = _duration_bounds_for_action(durations, action_name)

        action_annotation = action_annotations.get(action_name, {})
        is_uncontrollable = action_annotation.get("uncontrollable", False)
        duration_type = "simpleContingentDuration" if is_uncontrollable else "simpleDuration"

        episode = {
            "$id": f"epi_{action_name}_{count}",
            "$type": "episode",
            "startEvent": start_event,
            "endEvent": end_event,
            "duration": {
                "$type": duration_type,
                "lowerBound": float(min_duration),
                "upperBound": max_duration if max_duration == INFINITY else float(max_duration)
            },
            "startConstraints": [],
            "overAllConstraints": [],
            "activityName": action_name.upper(),
            "activityArgs": [],
            "$annotations": {
                "odo.mtk/trueId": {
                    "$type": "symbol",
                    "symbolName": f"epi_{action_name}_{count}"
                }
            }
        }
        if is_uncontrollable:
            episode["uncontrollable"] = True

        activity_args = set()
        conditions = action_conditions.get(action_name, {})
        action_params = action_parameters.get(action_name, [])
        param_dict = {param: value for (param, _), value in zip(action_params, parameters)}

        for cond_type, conds in conditions.items():
            constraint_list = "startConstraints" if cond_type == "at start" else "overAllConstraints"
            for pred, args in conds:
                constraint = {
                    "$type": "stateConstraint",
                    "expression": {
                        "$type": "equalApplication",
                        "left": {
                            "$type": "stateVarApplication",
                            "stateVar": "",
                            "currentTime": True
                        },
                        "right": True
                    }
                }
                if len(args) > 1:
                    for i, arg in enumerate(args):
                        if arg.startswith('?'):
                            actual_arg = param_dict.get(arg[1:])
                            if actual_arg:
                                if i == 0:  # First argument is typically the object
                                    state_var = f"{actual_arg}.{pred}"
                                    constraint["expression"]["left"]["stateVar"] = state_var
                                    activity_args.add(state_var)
                                else:  # Second argument is typically the value
                                    constraint["expression"]["right"] = actual_arg
                else:
                    # Handle boolean preconditions (e.g. (at location1))
                    actual_arg = param_dict.get(args[0][1:])
                    state_var = f"{actual_arg}.{pred}"
                    constraint["expression"]["left"]["stateVar"] = state_var
                    activity_args.add(state_var)
                    constraint["expression"]["right"] = True
                episode[constraint_list].append(constraint)

        # Emit activityArgs in the named `{name, value}` format using the
        # PDDL action's declared parameters and the literal values from the
        # plan line.  Each entry's value is the concrete object that the
        # parameter is bound to (e.g. {"name": "to", "value": "lake"}), so
        # downstream consumers (visualization, dispatcher, fault injector)
        # can read the action's targets directly without having to walk
        # the episode's constraints.
        episode["activityArgs"] = [
            {"name": param_name, "value": param_value}
            for (param_name, _param_type), param_value in zip(action_params, parameters)
        ]

        action_annotation = action_annotations.get(action_name, {})
        if action_annotation.get("uncontrollable"):
            episode["uncontrollable"] = True

        goal_episodes.append(episode)
        local_counts[action_name] -= 1

    goal_episode = {
        "$id": "epi_global_goal",
        "$type": "episode",
        "startEvent": "end-goal",
        "endEvent": "END",
        "duration": {
            "$type": "simpleDuration",
            "lowerBound": 0,
            "upperBound": "Infinity"
        },
        "startConstraints": [],
        "activityName": "GLOBAL_GOAL",
        "activityArgs": [],
        "$annotations": {
            "odo.mtk/trueId": {"$type": "symbol", "symbolName": "epi_global_goal"}
        }
    }

    activity_args = set()
    for pred, args in goal_state:
        state_var = f"{args[0]}.{pred}"
        value = args[1] if len(args) > 1 else True
        constraint_id = f"goal_{pred}_{'_'.join(args)}"

        goal_episode["startConstraints"].append({
            "$type": "stateConstraint",
            "expression": {
                "$type": "equalApplication",
                "left": {
                    "$type": "stateVarApplication",
                    "stateVar": state_var,
                    "currentTime": True
                },
                "right": value
            },
            "$id": constraint_id
        })
        activity_args.add(state_var)

    goal_episode["activityArgs"] = [[{"ref": arg} for arg in sorted(activity_args)]]
    goal_episodes.append(goal_episode)


    state_plan["goalEpisodes"] = goal_episodes

def populate_value_episodes(state_plan: Dict, pddl_plan: str, domain_file: str, problem_file: str, action_counts: Dict[str, int]) -> None:
    """Create value episodes from action effects and optional setup context.

    Args:
        state_plan: Mutable target JSON structure.
        pddl_plan: Temporal plan text.
        domain_file: Path to domain PDDL.
        problem_file: Path to problem PDDL.
        action_counts: Per-action occurrence counts from state-space creation.
    """
    # Parse initial state from problem file
    _, init_state, _ = parse_pddl_problem(problem_file)
    
    # Create setup episode
    setup_episode = {
        "$id": "epi_setup",
        "$type": "episode",
        "startEvent": "plan-setup-start",
        "endEvent": "plan-setup-end",
        "duration": {
            "$type": "simpleDuration",
            "lowerBound": 0,
            "upperBound": "Infinity"
        },
        "endConstraints": [],
        "activityName": "SETUP",
        "activityArgs": [],
        "$annotations": {
            "odo.mtk/trueId": {"$type": "symbol", "symbolName": "epi_setup"}
        }
    }

    # Add initial state as end constraints
    activity_args = set()
    for pred, args in init_state:
        state_var = f"{args[0]}.{pred}"
        value = args[1] if len(args) > 1 else True
        
        constraint = {
            "$type": "stateConstraint",
            "expression": {
                "$type": "equalApplication",
                "left": {
                    "$type": "stateVarApplication",
                    "stateVar": state_var,
                    "currentTime": True
                },
                "right": value
            }
        }
        setup_episode["endConstraints"].append(constraint)
        activity_args.add(state_var)

    setup_episode["activityArgs"] = [[{"ref": arg} for arg in sorted(activity_args)]]
    
    # Get existing value episodes (if any)
    existing_episodes = state_plan.get("valueEpisodes", [])
    
    # Add setup episode first, then existing value episodes
    state_plan["valueEpisodes"] = existing_episodes #[setup_episode] + existing_episodes

    # Now add the regular value episodes (existing logic)
    actions = parse_pddl_plan(pddl_plan)
    action_effects = parse_action_effects(domain_file)
    action_parameters = parse_action_parameters(domain_file)
    durations = parse_action_durations(domain_file)
    action_annotations = parse_action_annotations(domain_file)

    local_counts = {action: count for action, count in action_counts.items()}

    for start_time, action_name, parameters, _ in actions:
        count = local_counts[action_name]
        start_event = f"{action_name}_{count}_start"
        end_event = f"{action_name}_{count}_end"
        min_duration, max_duration = _duration_bounds_for_action(durations, action_name)

        action_annotation = action_annotations.get(action_name, {})
        is_uncontrollable = action_annotation.get("uncontrollable", False)
        duration_type = "simpleContingentDuration" if is_uncontrollable else "simpleDuration"

        episode = {
            "$id": f"vepi_{action_name}_{count}",
            "$type": "episode",
            "startEvent": start_event,
            "endEvent": end_event,
            "duration": {
                "$type": duration_type,
                "lowerBound": float(min_duration),
                "upperBound": max_duration if max_duration == INFINITY else float(max_duration)
            },
            "startConstraints": [],
            "endConstraints": [],
            "activityName": action_name.upper(),
            "activityArgs": [],
            "$annotations": {
                "odo.mtk/trueId": {
                    "$type": "symbol",
                    "symbolName": f"vepi_{action_name}_{count}"
                }
            }
        }
        if is_uncontrollable:
            episode["uncontrollable"] = True

        activity_args = set()
        effects = action_effects.get(action_name, {})
        action_params = action_parameters.get(action_name, [])
        param_dict = {param: value for (param, _), value in zip(action_params, parameters)}

        for effect_type, effs in effects.items():
            constraint_list = "startConstraints" if effect_type == "at start" else "endConstraints"
            for pred, args, is_negative in effs:
                constraint = {
                    "$type": "stateConstraint",
                    "expression": {
                        "$type": "equalApplication",
                        "left": {
                            "$type": "stateVarApplication",
                            "stateVar": "",
                            "currentTime": True
                        },
                        "right": [] if is_negative else True
                    }
                }

                if len(args) > 1:
                    for i, arg in enumerate(args):
                        if arg.startswith('?'):
                            actual_arg = param_dict.get(arg[1:])
                            if actual_arg:
                                if i == 0:  # First argument is typically the object
                                    state_var = f"{actual_arg}.{pred}"
                                    constraint["expression"]["left"]["stateVar"] = state_var
                                    activity_args.add(state_var)
                                else:  # Second argument is typically the value
                                    # Negated multi-arg effects mean the predicate
                                    # no longer holds for that value — express
                                    # this by setting the right side to ``None``
                                    # (nil), signalling "no value", rather than
                                    # the concrete parameter the predicate used
                                    # to hold.
                                    constraint["expression"]["right"] = (
                                        None if is_negative else actual_arg
                                    )
                else:
                    # Handle boolean preconditions (e.g. (at location1))
                    actual_arg = param_dict.get(args[0][1:])
                    state_var = f"{actual_arg}.{pred}"
                    constraint["expression"]["left"]["stateVar"] = state_var
                    activity_args.add(state_var)
                    constraint["expression"]["right"] = [] if is_negative else True

                episode[constraint_list].append(constraint)

        # See populate_goal_episodes — emit activityArgs as named
        # {name, value} pairs of the action's PDDL parameters and their
        # literal bound values.
        episode["activityArgs"] = [
            {"name": param_name, "value": param_value}
            for (param_name, _param_type), param_value in zip(action_params, parameters)
        ]

        state_plan["valueEpisodes"].append(episode)
        local_counts[action_name] -= 1

    # No need to reassign state_plan["valueEpisodes"] as we've been modifying it in place

def populate_annotations(state_plan):
    """Populate additional plan annotations (placeholder)."""
    pass
