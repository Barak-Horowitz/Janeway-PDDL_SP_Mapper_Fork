# This module creates the initial JSON structure for the state plan.

from typing import Dict, Union

def create_initial_json():
    """Create the base state-plan JSON structure.

    Returns:
        A dictionary initialized with required top-level keys used by the
        downstream population functions.
    """
    initial_structure = {
        "$id": "state-plan-from-pddl",
        "$type": "statePlan",
        "$features": [],
        "stateSpace": {
            "$type": "stateSpace",
            "events": []
        },
        "startEvent": "START",
        "constraints": [],
        "goalEpisodes": [],
        "valueEpisodes": [],
        "$annotations": {},
        "$version": "0.4-0"
    }
    return initial_structure

def create_event(event_id, uncontrollable=False):
    """Create a timepoint event with a fixed, very large temporal domain.

    Args:
        event_id: Unique event identifier.
        uncontrollable: If True, marks the event as uncontrollable.

    Returns:
        Event object compatible with the output state-plan schema.
    """
    event = {
        "$id": event_id,
        "$type": "event",
        "domain": {
            "$type": "realDomain",
            "ranges": [
                {
                    "bounds": [
                        0,
                        4611686018427387903
                    ],
                    "maxClosed": True,
                    "minClosed": True
                }
            ]
        },
        "$annotations": {
            "odo.mtk/trueId": {
                "$type": "symbol",
                "symbolName": event_id
            }
        }
    }
    if uncontrollable:
        event["uncontrollable"] = True
    return event

def create_constraint(from_event: str, to_event: str, lower_bound: Union[float, str], upper_bound: Union[float, str], constraint_id: str) -> Dict:
    """Create a simple temporal constraint between two events.

    Args:
        from_event: Source event id.
        to_event: Destination event id.
        lower_bound: Minimum time difference.
        upper_bound: Maximum time difference.
        constraint_id: Unique constraint identifier.

    Returns:
        A constraint dictionary in state-plan format.
    """
    return {
        "$id": constraint_id,
        "$type": "constraint",
        "expression": {
            "$type": "simpleTemporalApplication",
            "from": {"ref": from_event},
            "to": {"ref": to_event},
            "lowerBound": lower_bound,
            "upperBound": upper_bound,
            "minObservationDelay": 0,
            "maxObservationDelay": 0
        },
        "$annotations": {
            "causalLink": True,
            "threat": False,
            "odo.mtk/trueId": {
                "$type": "symbol",
                "symbolName": constraint_id
            }
        }
    }

def create_state_constraint(state_var: str, value: str) -> Dict:
    """Create an equality constraint for a state variable at current time.

    Args:
        state_var: State variable identifier.
        value: Expected value for the state variable.

    Returns:
        State constraint dictionary.
    """
    return {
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

def create_state_variable(var_name, values, initial_value):
    """Create a state variable with an enumerated value domain.

    Args:
        var_name: State variable identifier.
        values: Allowed values for the state variable.
        initial_value: Initial value annotation.

    Returns:
        State variable dictionary.
    """
    return {
        "$id": var_name,
        "$type": "stateVariable",
        "timeDomain": {
            "$type": "realDomain",
            "ranges": [
                {
                    "bounds": [
                        0,
                        "Infinity"
                    ],
                    "maxClosed": False,
                    "minClosed": True
                }
            ]
        },
        "range": {
            "$type": "enumeratedDomain",
            "values": values
        },
        "$annotations": {
            "rmpl/initialValue": initial_value,
            "odo.mtk/trueId": {
                "$type": "symbol",
                "symbolName": var_name,
                "packageName": "kirk-v2-test/spam"
            }
        }
    }