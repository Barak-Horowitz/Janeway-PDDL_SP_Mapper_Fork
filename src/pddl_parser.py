# Parses PDDL domain files to extract action durations and conditions.

import re
from typing import Any, Dict, List, Optional, Tuple

from io_utils import find_matching_paren


INFINITY = "Infinity"


def _read_domain_content(domain_file: str) -> str:
    with open(domain_file, 'r') as f:
        return f.read()


def _extract_action_blocks(domain_file: str) -> List[Dict[str, Any]]:
    """Return all plain and durative action blocks from a domain file."""
    content = _read_domain_content(domain_file)
    action_header = re.compile(r'\(\s*:(durative-action|action)\s+([\w-]+)', re.IGNORECASE)
    blocks: List[Dict[str, Any]] = []

    for match in action_header.finditer(content):
        block_start = match.start()
        block_end = find_matching_paren(content, block_start + 1)
        if block_end is None:
            continue

        blocks.append({
            "kind": match.group(1).lower(),
            "name": match.group(2).lower(),
            "content": content[block_start:block_end + 1],
            "start": block_start,
        })

    return blocks


def _extract_section(block_content: str, section_name: str) -> Optional[str]:
    """Extract the parenthesized content of a section like ``:condition (...)``."""
    section_match = re.search(rf':{section_name}\s*\(', block_content, re.IGNORECASE)
    if not section_match:
        return None

    open_paren_index = block_content.find('(', section_match.start())
    if open_paren_index == -1:
        return None

    close_paren_index = find_matching_paren(block_content, open_paren_index + 1)
    if close_paren_index is None:
        return None

    return block_content[open_paren_index:close_paren_index + 1]


def _extract_top_level_section(content: str, section_name: str) -> Optional[str]:
    """Extract a top-level PDDL section like ``(:types ...)``."""
    section_match = re.search(rf'\(\s*:{section_name}\b', content, re.IGNORECASE)
    if not section_match:
        return None

    close_paren_index = find_matching_paren(content, section_match.start() + 1)
    if close_paren_index is None:
        return None

    return content[section_match.start():close_paren_index + 1]


def _typed_groups(section_content: str, section_name: str) -> List[Tuple[List[str], str]]:
    """Parse PDDL typed-list groups from a section body.

    Returns groups of names and their declared type, preserving object/parameter
    names while normalizing type names to lowercase.
    """
    inner = section_content.strip()
    if inner.startswith('(') and inner.endswith(')'):
        inner = inner[1:-1].strip()

    inner = re.sub(rf'^:{section_name}\b', '', inner, flags=re.IGNORECASE).strip()
    tokens = inner.split()

    groups: List[Tuple[List[str], str]] = []
    pending_names: List[str] = []
    idx = 0
    while idx < len(tokens):
        token = tokens[idx]
        if token == '-' and idx + 1 < len(tokens):
            if pending_names:
                groups.append((pending_names, tokens[idx + 1].lower()))
                pending_names = []
            idx += 2
            continue

        pending_names.append(token)
        idx += 1

    if pending_names:
        groups.append((pending_names, "object"))

    return groups


def _parse_predicate_expression(expr: str) -> Optional[Tuple[str, List[str], bool]]:
    expr = expr.strip()
    if not expr.startswith('(') or not expr.endswith(')'):
        return None

    negative_match = re.fullmatch(r'\(\s*not\s+(\(.*\))\s*\)', expr, re.DOTALL)
    is_negative = False
    if negative_match:
        expr = negative_match.group(1).strip()
        is_negative = True

    inner = expr[1:-1].strip()
    if not inner:
        return None

    parts = inner.split()
    return parts[0], parts[1:], is_negative


def _parse_timed_entries(section_content: str, allowed_timings: List[str]) -> Dict[str, List[str]]:
    entries = {timing: [] for timing in allowed_timings}
    content = section_content.strip()
    if content.startswith('(') and content.endswith(')'):
        content = content[1:-1].strip()
    if content.startswith('and'):
        content = content[3:].strip()

    idx = 0
    while idx < len(content):
        if content[idx].isspace():
            idx += 1
            continue
        if content[idx] != '(':
            idx += 1
            continue

        entry_end = find_matching_paren(content, idx + 1)
        if entry_end is None:
            break

        entry = content[idx:entry_end + 1].strip()
        for timing in allowed_timings:
            prefix = f'({timing} '
            if entry.startswith(prefix):
                inner = entry[len(prefix):-1].strip()
                entries[timing].append(inner)
                break

        idx = entry_end + 1

    return entries


def _parse_top_level_expressions(section_content: str) -> List[str]:
    """Extract direct child expressions from a parenthesized PDDL section."""
    content = section_content.strip()
    if content.startswith('(') and content.endswith(')'):
        content = content[1:-1].strip()
    if content.startswith('and'):
        content = content[3:].strip()
    else:
        return [section_content.strip()]

    expressions: List[str] = []
    idx = 0
    while idx < len(content):
        if content[idx].isspace():
            idx += 1
            continue
        if content[idx] != '(':
            idx += 1
            continue
        expr_end = find_matching_paren(content, idx + 1)
        if expr_end is None:
            break
        expressions.append(content[idx:expr_end + 1].strip())
        idx = expr_end + 1

    return expressions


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
    """Parse action-level metadata declared in comments above actions.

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

        action_match = re.search(
            r'\(:(?:durative-action|action)\s+([\w-]+)|:(?:durative-action|action)\s+([\w-]+)',
            stripped,
        )
        if action_match:
            action_name = (action_match.group(1) or action_match.group(2)).lower()
            metadata = _parse_action_comment_metadata(pending_comments)
            if metadata:
                annotations[action_name] = metadata
            pending_comments = []
            continue

        if stripped == "":
            continue

        pending_comments = []

    return annotations

def parse_action_durations(domain_file: str) -> Dict[str, Tuple[float, Any]]:
    """Parse min/max duration bounds for each action.

    Expected domain fragment per action:
        (:durative-action action-name
           ...
           :duration (and (>= ?duration MIN) (<= ?duration MAX))
           ...)

    Args:
        domain_file: Path to a PDDL domain file.

    Returns:
        Mapping ``action_name -> (min_duration, max_duration)``. Non-durative
        actions are mapped to ``(0.0, 0.0)``.
    """
    durations = {}

    for action_block in _extract_action_blocks(domain_file):
        action_name = action_block["name"]
        if action_block["kind"] == "action":
            durations[action_name] = (0.0, 0.0)
            continue

        duration_section = _extract_section(action_block["content"], "duration") or ""
        min_match = re.search(r'\(\s*>=\s*\?duration\s+([0-9]+(?:\.[0-9]+)?)\s*\)', duration_section)
        max_match = re.search(r'\(\s*<=\s*\?duration\s+([0-9]+(?:\.[0-9]+)?)\s*\)', duration_section)
        eq_match = re.search(r'\(\s*=\s*\?duration\s+([0-9]+(?:\.[0-9]+)?)\s*\)', duration_section)

        if eq_match:
            fixed_duration = float(eq_match.group(1))
            durations[action_name] = (fixed_duration, fixed_duration)
        elif min_match and max_match:
            durations[action_name] = (float(min_match.group(1)), float(max_match.group(1)))
        else:
            durations[action_name] = (0.0, INFINITY)

    return durations

def parse_action_conditions(domain_file: str) -> Dict[str, Dict[str, List[Tuple[str, List[str]]]]]:
    """Parse action conditions grouped by temporal qualifier.

    Durative action conditions are read from timed qualifiers. Non-durative
    action preconditions are mapped to ``at start``.

    Args:
        domain_file: Path to a PDDL domain file.

    Returns:
        Nested mapping ``action -> {timing -> [(predicate, args), ...]}``.
    """
    actions = {}

    for action_block in _extract_action_blocks(domain_file):
        action_name = action_block["name"]
        conditions = {'at start': [], 'over all': [], 'at end': []}

        section_name = "condition" if action_block["kind"] == "durative-action" else "precondition"
        condition_section = _extract_section(action_block["content"], section_name)
        if not condition_section:
            actions[action_name] = conditions
            continue

        if action_block["kind"] == "durative-action":
            timed_conditions = _parse_timed_entries(
                condition_section,
                ["at start", "over all", "at end"],
            )
            for cond_type, entries in timed_conditions.items():
                for entry in entries:
                    parsed = _parse_predicate_expression(entry)
                    if parsed is None:
                        continue
                    pred, args, _ = parsed
                    conditions[cond_type].append((pred, args))
        else:
            content = condition_section[1:-1].strip()
            if content.startswith('and'):
                for entry in _parse_top_level_expressions(condition_section):
                    parsed = _parse_predicate_expression(entry)
                    if parsed is None:
                        continue
                    pred, args, _ = parsed
                    conditions["at start"].append((pred, args))
            else:
                parsed = _parse_predicate_expression(condition_section)
                if parsed is not None:
                    pred, args, _ = parsed
                    conditions["at start"].append((pred, args))

        actions[action_name] = conditions

    return actions

def parse_action_effects(domain_file: str) -> Dict[str, Dict[str, List[Tuple[str, List[str], bool]]]]:
    """Parse positive/negative timed effects for each durative action.

    Assumes effects are in ``:effect (and ...)`` with entries in the forms:
    ``(at start (pred ...))``, ``(at end (pred ...))``,
    ``(at start (not (pred ...)))``, or ``(at end (not (pred ...)))``.
    Non-durative action effects are mapped to ``at end``.

    Args:
        domain_file: Path to a PDDL domain file.

    Returns:
        Nested mapping ``action -> {"at start"|"at end" ->
        [(predicate, args, is_negative), ...]}``.
    """
    actions = {}

    for action_block in _extract_action_blocks(domain_file):
        action_name = action_block["name"]
        effects = {'at start': [], 'at end': []}

        effect_section = _extract_section(action_block["content"], "effect")
        if not effect_section:
            actions[action_name] = effects
            continue

        if action_block["kind"] == "durative-action":
            timed_effects = _parse_timed_entries(effect_section, ["at start", "at end"])
            for effect_type, entries in timed_effects.items():
                for entry in entries:
                    parsed = _parse_predicate_expression(entry)
                    if parsed is None:
                        continue
                    pred, args, is_negative = parsed
                    effects[effect_type].append((pred, args, is_negative))
        else:
            content = effect_section[1:-1].strip()
            if content.startswith('and'):
                for entry in _parse_top_level_expressions(effect_section):
                    parsed = _parse_predicate_expression(entry)
                    if parsed is None:
                        continue
                    pred, args, is_negative = parsed
                    effects["at end"].append((pred, args, is_negative))
            else:
                parsed = _parse_predicate_expression(effect_section)
                if parsed is not None:
                    pred, args, is_negative = parsed
                    effects["at end"].append((pred, args, is_negative))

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
                predicates.append((pred[0].lower(), pred[1:]))
    return predicates

def parse_action_parameters(domain_file: str) -> Dict[str, List[Tuple[str, str]]]:
    """Parse typed parameters for each action.

    Assumes parameter section follows standard typed style,
    e.g. ``:parameters (?x - type1 ?y - type2)``.

    Args:
        domain_file: Path to a PDDL domain file.

    Returns:
        Mapping ``action_name -> [(param_name, param_type), ...]`` where
        parameter names are returned without the leading ``?``.
    """
    actions = {}

    for action_block in _extract_action_blocks(domain_file):
        params = _extract_section(action_block["content"], "parameters")
        param_list: List[Tuple[str, str]] = []
        if params:
            for names, type_name in _typed_groups(params, "parameters"):
                for name in names:
                    param_list.append((name.lstrip('?'), type_name))
        actions[action_block["name"]] = param_list

    return actions


def parse_pddl_types(domain_file: str) -> Dict[str, str]:
    """Parse PDDL type declarations into ``child_type -> parent_type``."""
    with open(domain_file, 'r') as f:
        content = f.read()

    type_section = _extract_top_level_section(content, "types")
    type_hierarchy = {"object": ""}
    if not type_section:
        return type_hierarchy

    for names, parent_type in _typed_groups(type_section, "types"):
        for name in names:
            type_hierarchy[name.lower()] = parent_type

    return type_hierarchy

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
            args = [[arg[0].strip(), arg[1].strip().lower()] for arg in args if len(arg) == 2]
            predicates[pred_name.lower()] = args
    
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

    object_section = _extract_top_level_section(content, "objects")
    if object_section:
        for obj_names, obj_type in _typed_groups(object_section, "objects"):
            objects.setdefault(obj_type, []).extend(obj_names)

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
            goal_state.append((pred.lower(), args.strip().split()))

    return objects, init_state, goal_state

def parse_pddl_plan(plan_string: str):
    """Parse planner output lines into structured action tuples.

    Supported line formats:
        START_TIME: action-name(arg1, arg2, ...) [DURATION]
        action-name(arg1, arg2, ...)

    Example:
                ``0.0: load(package1, truck1, city1) [1.0]``
                ``pickup(package1, truck1, city1)``

        Naming notes:
                - Action names may contain letters, digits, underscores, and hyphens.
                - Parameter/object tokens inside ``(...)`` are split on commas, so they
                    should not themselves contain commas.

    Args:
        plan_string: Full text of a temporal or classical plan.

    Returns:
        List of tuples ``(start_time, action_name, parameters, duration)``.
        ``duration`` is ``None`` when omitted from the plan. Untimed action-only
        lines are assigned increasing synthetic start times ``0.0, 1.0, ...``.
    """
    actions = []
    untimed_index = 0
    for line in plan_string.strip().split('\n'):
        # Strip leading/trailing whitespace from each line
        line = line.strip()
        if not line or line.startswith(";"):
            continue
        timed_match = re.match(
            r'(\d+(?:\.\d+)?):\s*([\w-]+)\(([^)]*)\)\s*(?:\[(\d+(?:\.\d+)?)\])?',
            line,
        )
        untimed_match = re.match(r'([\w-]+)\(([^)]*)\)\s*$', line)

        if timed_match:
            start_time = float(timed_match.group(1))
            action_name = timed_match.group(2).lower()
            raw_params = timed_match.group(3).strip()
            parameters = [param.strip() for param in raw_params.split(',')] if raw_params else []
            duration = float(timed_match.group(4)) if timed_match.group(4) is not None else None
            actions.append((start_time, action_name, parameters, duration))
        elif untimed_match:
            action_name = untimed_match.group(1).lower()
            raw_params = untimed_match.group(2).strip()
            parameters = [param.strip() for param in raw_params.split(',')] if raw_params else []
            actions.append((float(untimed_index), action_name, parameters, None))
            untimed_index += 1
        else:
            print(f"Failed to match line: {line}")
    return actions
