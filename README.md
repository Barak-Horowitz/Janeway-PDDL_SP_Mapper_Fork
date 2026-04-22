# PDDL to State Plan Converter

Transforms PDDL plan plus domain/problem files into state-plan JSON.

## Project Layout

- `src/`: Source code and runnable scripts.
- `pddl/`: Domain/problem PDDL inputs and examples.
- `output/`: Generated state-plan JSON outputs and planner output.

## Assumed PDDL Input Structure

Current parser is regex-based, assumes certain formatting style.

### 1) Domain (`:durative-action`)

Each action is expected to follow this pattern:

- Uses `:durative-action <name>`.
- Includes typed parameters, e.g. `:parameters (?x - type1 ?y - type2)`.
- Includes duration bounds in this shape:
  - `(>= ?duration MIN)` and `(<= ?duration MAX)`
- Includes a condition block:
  - `:condition (and (at start (...)) (over all (...)) (at end (...)))`
- Includes an effect block:
  - `:effect (and (at start (...)) (at end (...)) (at end (not (...))))`

### 2) Domain predicates (`:predicates`)

Predicates are assumed typed and compatible with parsing by splitting on `?` and `-`, e.g.:

- `(at ?pkg - package ?loc - location)`

### 3) Problem objects (`:objects`)

Objects are assumed to be declared line-by-line using:

- `obj1 obj2 - type`

### 4) Problem init (`:init`)

Init facts are assumed one per line inside `(:init ...)`, like:

- `(at package1 city1)`
- `(loaded package1 truck1)`

### 5) Problem goal (`:goal`)

Goal is assumed to be either:

- A conjunction: `(:goal (and (... ) (...)))`
- Or a single predicate expression.

### 6) Plan text format

Plan lines are expected in this exact style:

- `0.0: load(package1, truck1, city1) [1.0]`

That is:

- `start_time: action_name(arg1, arg2, ...) [duration]`
- Numeric times use decimal format.

## Naming Conventions

Practical naming rules to avoid regex/parser issues:

### Recommended identifier style

- Use lowercase names consistently.
- Separate words with hyphens or digits, as in your current files:
  - domain: `simplified-logistics-durative`
  - problem: `simplified-logistics-problem1`
  - predicates: `truck-location`, `package-location`, `in-truck`
  - objects: `city1`, `truck1`, `package1`

### Important parser-sensitive restrictions

- Do not use spaces inside identifiers.
- Do not use commas inside object or parameter names.
- Keep plan lines in the form `time: action(arg1, arg2) [duration]`.
- Keep action names in the plan text consistent with the corresponding `:durative-action` name in the domain.
- Prefer one fact per line in `(:init ...)`.
- Prefer typed declarations with exactly one `-` separator per object/type group, e.g. `city1 city2 - location`.

## Action Comment Annotations

Annotate `:durative-action` with comments immediately above it.

Supported:

- `uncontrollable` (or `@uncontrollable`)

Example:

```lisp
; uncontrollable
(:durative-action drive
  ...)
```

This adds to each generated episode for that action:

- `"uncontrollable": true`

## Usage

1. Set `domain_file` and `problem_file` paths in `src/main.py`.
2. Set the `pddl_plan` string in `src/main.py`.
3. Run the script:

```bash
python3 src/main.py
```

4. Output is written to `output/state_plan_populated_2.json`.

## Planning With Aries

Use Unified Planning plus the Aries engine to solve a PDDL domain/problem pair:

```bash
python3 src/plan_with_aries.py
```

Optional arguments:

- `--domain pddl/new_domain.pddl`
- `--problem pddl/new_problem.pddl`
- `--output output/aries_plan.txt`

The script prints the plan and writes it to `output/aries_plan.txt`.
