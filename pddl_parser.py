# Parses PDDL domain files to extract action durations and conditions.

import re
from typing import Any, Dict, List, Tuple
from io_utils import find_matching_paren


def _parse_action_comment_metadata(comment_lines: List[str]) -> Dict[str, Any]:
    """Parse supported metadata directives from action-leading comment lines.

    Supported directive (case-insensitive):
    - ``uncontrollable`` or ``@uncontrollable``

    Args:
        comment_lines: Raw comment text lines (without ``;``).

    Returns:
        Metadata dictionary with optional keys:
        - ``uncontrollable`` (bool)
    """
    if not comment_lines:
        return {}

    joined = "\n".join(comment_lines)
    metadata: Dict[str, Any] = {}

    if re.search(r'@?uncontrollable\b', joined, re.IGNORECASE):
        metadata["uncontrollable"] = True

    return metadata


def parse_action_annotations(domain_file: str) -> Dict[str, Dict[str, Any]]:
    """Parse action-level metadata declared in comments above durative actions.

    Args:
        domain_file: Path to a PDDL domain file.

    Returns:
        Mapping ``action_name -> metadata``. Metadata may include:
        - ``uncontrollable`` (bool)
    """
    with open(domain_file, 'r') as f:
        lines = f.readlines()

    annotations: Dict[str, Dict[str, Any]] = {}
    pending_comments: List[str] = []

    for line in lines:
        stripped = line.strip()

        if stripped.startswith(';'):
            pending_comments.append(stripped[1:].strip())
            continue

        action_match = re.search(r'\(:durative-action\s+([\w-]+)|:durative-action\s+([\w-]+)', stripped)
        if action_match:
            action_name = action_match.group(1) or action_match.group(2)
            metadata = _parse_action_comment_metadata(pending_comments)
            if metadata:
                annotations[action_name] = metadata
            pending_comments = []
            continue

        if stripped == "":
            continue

        pending_comments = []

    return annotations

def parse_action_durations(domain_file: str) -> Dict[str, Tuple[float, float]]:
    """Parse min/max duration bounds for each durative action.

    Expected domain fragment per action:
        (:durative-action action-name
           ...
           :duration (and (>= ?duration MIN) (<= ?duration MAX))
           ...)

    Args:
        domain_file: Path to a PDDL domain file.

    Returns:
        Mapping ``action_name -> (min_duration, max_duration)``.
    """
    with open(domain_file, 'r') as f:
        content = f.read()
    
    durations = {}
    action_blocks = re.findall(r':durative-action\s+([\w-]+).*?:duration.*?\((>=\s*\?duration\s+(\d+))\).*?\((<=\s*\?duration\s+(\d+))\)', content, re.DOTALL)
        
    for block in action_blocks:
        action = block[0]
        min_duration = float(block[2])  # Index 2 contains the minimum duration
        max_duration = float(block[4])  # Index 4 contains the maximum duration
        durations[action] = (min_duration, max_duration)
    
    return durations

def parse_action_conditions(domain_file: str) -> Dict[str, Dict[str, List[Tuple[str, List[str]]]]]:
    """Parse action conditions grouped by temporal qualifier.

    Assumes each ``:durative-action`` contains a ``:condition (and ...)``
    block with terms of form ``(at start (...))``, ``(over all (...))``, and/or
    ``(at end (...))``.

    Args:
        domain_file: Path to a PDDL domain file.

    Returns:
        Nested mapping ``action -> {timing -> [(predicate, args), ...]}``.
    """
    with open(domain_file, 'r') as f:
        content = f.read()
    
    actions = {}
    action_blocks = re.findall(r':durative-action\s+([\w-]+).*?:condition\s*\(and(.*?)\)\s*:effect', content, re.DOTALL)
    
    for action_name, condition_content in action_blocks:
        conditions = {'at start': [], 'over all': [], 'at end': []}
        
        # Parse all conditions
        all_conds = re.findall(r'\((at start|over all|at end)\s+\((.*?)\)\)', condition_content, re.DOTALL)
        
        for cond_type, cond in all_conds:
            cond_parts = cond.split()
            if cond_parts:
                pred = cond_parts[0]
                args = cond_parts[1:]
                conditions[cond_type].append((pred, args))
                # print(f"Parsed condition: {cond_type} - {pred} {args}")  # Debug print
        
        actions[action_name] = conditions
    
    return actions

def parse_action_effects(domain_file: str) -> Dict[str, Dict[str, List[Tuple[str, List[str], bool]]]]:
    """Parse positive/negative timed effects for each durative action.

    Assumes effects are in ``:effect (and ...)`` with entries in the forms:
    ``(at start (pred ...))``, ``(at end (pred ...))``,
    ``(at start (not (pred ...)))``, or ``(at end (not (pred ...)))``.

    Args:
        domain_file: Path to a PDDL domain file.

    Returns:
        Nested mapping ``action -> {"at start"|"at end" ->
        [(predicate, args, is_negative), ...]}``.
    """
    with open(domain_file, 'r') as f:
        content = f.read()
    
    actions = {}
    action_blocks = re.findall(r'(?<=\(:durative-action\s)[\w-]+.*?(?=\(:durative-action|\Z)', content, re.DOTALL)
    
    for action_block in action_blocks:
        action_name_match = re.match(r'([\w-]+)', action_block)
        if not action_name_match:
            continue
        action_name = action_name_match.group(1)
        
        effects_match = re.search(r':effect\s*\(and', action_block)
        if not effects_match:
            continue
        effects_start = effects_match.end()
        
        effects_end = find_matching_paren(action_block, effects_start)
        if effects_end is None:
            continue  # Malformed effects section
        
        effects_content = action_block[effects_start:effects_end]
        # print(f"Raw effects for {action_name}:\n{effects_content.strip()}")  # Debug print
        
        effects = {'at start': [], 'at end': []}
        effect_parts = re.findall(r'\(at\s+(start|end)\s+(\(not\s+)?\(([\w-]+)\s+([^)]+)\)\)?', effects_content)
        
        for timing, is_negative, predicate, args in effect_parts:
            timing = f"at {timing}"
            is_negative = bool(is_negative)
            args = args.split()
            effects[timing].append((predicate, args, is_negative))
        
        actions[action_name] = effects
    
    return actions

def parse_init_block(content: str):
    """Extract the raw ``(:init ...)`` block text from a PDDL problem string.

    Args:
        content: Full PDDL problem file content.

    Returns:
        The complete init block including parentheses, or ``None`` if missing
        or malformed.
    """
    init_start = content.find("(:init")
    if init_start == -1:
        return None
    
    paren_count = 1
    init_end = init_start + 6  # Start after "(:init"
    
    while paren_count > 0 and init_end < len(content):
        if content[init_end] == '(':
            paren_count += 1
        elif content[init_end] == ')':
            paren_count -= 1
        init_end += 1
    
    if paren_count == 0:
        return content[init_start:init_end]
    else:
        return None  # Unmatched parentheses

def parse_init_predicates(init_block: str):
    """Parse predicate instances listed line-by-line in an init block.

    Args:
        init_block: Raw ``(:init ...)`` block text.

    Returns:
        List of tuples in the form ``(predicate, [args...])``.
    """
    predicates = []
    for line in init_block.split('\n'):
        line = line.strip()
        if line.startswith('(') and line.endswith(')'):
            pred = line[1:-1].split()
            if pred:
                predicates.append((pred[0], pred[1:]))
    return predicates

def parse_action_parameters(domain_file: str) -> Dict[str, List[Tuple[str, str]]]:
    """Parse typed parameters for each durative action.

    Assumes parameter section follows standard typed style,
    e.g. ``:parameters (?x - type1 ?y - type2)``.

    Args:
        domain_file: Path to a PDDL domain file.

    Returns:
        Mapping ``action_name -> [(param_name, param_type), ...]`` where
        parameter names are returned without the leading ``?``.
    """
    with open(domain_file, 'r') as f:
        content = f.read()
    
    actions = {}
    action_blocks = re.findall(r':durative-action\s+([\w-]+).*?:parameters\s*\((.*?)\)', content, re.DOTALL)
    
    for action_name, params in action_blocks:
        param_list = re.findall(r'\?([\w-]+)\s*-\s*([\w-]+)', params)
        actions[action_name] = param_list
    
    return actions

def parse_pddl_domain(domain_file: str):
    """Parse predicate signatures from a PDDL domain.

    Assumes a ``(:predicates ...)`` section where each predicate is declared
    with typed parameters, e.g. ``(at ?pkg - package ?loc - location)``.

    Args:
        domain_file: Path to a PDDL domain file.

    Returns:
        Mapping ``predicate_name -> [[arg_name, arg_type], ...]``.
    """
    with open(domain_file, 'r') as f:
        content = f.read()
    
    predicates = {}
    predicate_match = re.search(r'\s*\(:predicates(.*?)\)\s*\)', content, re.DOTALL)
    if predicate_match:
        predicate_section = predicate_match.group().strip()
        predicate_defs = re.findall(r'\(\s*([\w-]+)\s+([^)]+)\)', predicate_section)
        for pred_name, pred_args in predicate_defs:
            args = [arg.strip().split('-') for arg in pred_args.split('?')[1:]]
            args = [[arg[0].strip(), arg[1].strip()] for arg in args if len(arg) == 2]
            predicates[pred_name] = args
    
    # print("Parsed predicates:", predicates)  # Debug print
    return predicates

def parse_pddl_problem(problem_file: str):
    """Parse objects, initial predicates, and goal predicates from a problem.

    Assumptions:
    - Objects are declared in ``(:objects ...)`` using typed format
      ``obj1 obj2 - type``.
    - Init facts are listed as one parenthesized predicate per line inside
      ``(:init ...)``.
    - Goal is a conjunction in ``(:goal (and ...))`` or a single predicate.

    Args:
        problem_file: Path to a PDDL problem file.

    Returns:
        Tuple ``(objects, init_state, goal_state)`` where:
        - ``objects`` is ``{type: [obj, ...]}``
        - ``init_state`` is ``[(predicate, [args...]), ...]``
        - ``goal_state`` is ``[(predicate, [args...]), ...]``
    """
    with open(problem_file, 'r') as f:
        content = f.read()

    objects = {}
    init_state = []
    goal_state = []

    # Parse objects (existing code)
    obj_match = re.search(r'\(:objects(.*?)\)', content, re.DOTALL)
    if obj_match:
        obj_defs = obj_match.group(1).strip().split('\n')
        for obj in obj_defs:
            parts = obj.strip().split('-')
            if len(parts) == 2:
                obj_names = parts[0].strip().split()
                obj_type = parts[1].strip()
                objects[obj_type] = obj_names

    # Parse initial state (existing code)
    init_block = parse_init_block(content)
    if init_block:
        init_state = parse_init_predicates(init_block)

    # Parse goal state
    goal_match = re.search(r'\(:goal\s+(.*?)\)\)', content, re.DOTALL)
    if goal_match:
        goal_content = goal_match.group(1).strip()
        # Handle 'and' clauses
        if goal_content.startswith('(and'):
            goal_content = goal_content[4:].strip()
        # Extract individual predicates
        goal_predicates = re.findall(r'\(([\w-]+)([^)]+)\)', goal_content)
        for pred, args in goal_predicates:
            goal_state.append((pred, args.strip().split()))

    return objects, init_state, goal_state

def parse_pddl_plan(plan_string: str):
    """Parse planner output lines into structured action tuples.

    Expected line format:
        START_TIME: action-name(arg1, arg2, ...) [DURATION]

    Example:
                ``0.0: load(package1, truck1, city1) [1.0]``

        Naming notes:
                - Action names may contain letters, digits, underscores, and hyphens.
                - Parameter/object tokens inside ``(...)`` are split on commas, so they
                    should not themselves contain commas.

    Args:
        plan_string: Full text of a temporal plan.

    Returns:
        List of tuples ``(start_time, action_name, parameters, duration)``.
    """
    actions = []
    for line in plan_string.strip().split('\n'):
        # Strip leading/trailing whitespace from each line
        line = line.strip()
        match = re.match(r'(\d+\.\d+):\s*([\w-]+)\(([^)]+)\)\s*\[(\d+\.\d+)\]', line)
        if match:
            start_time = float(match.group(1))
            action_name = match.group(2)
            parameters = [param.strip() for param in match.group(3).split(',')]
            duration = float(match.group(4))
            actions.append((start_time, action_name, parameters, duration))
        else:
            print(f"Failed to match line: {line}")
    return actions