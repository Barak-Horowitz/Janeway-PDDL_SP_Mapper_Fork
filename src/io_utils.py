# This module contains utility functions for handling JSON data and parsing parentheses.

import json
from typing import Any, Optional

def find_matching_paren(text: str, start: int) -> Optional[int]:
    """Return the index of the matching ')' for a parenthesized block.

    Args:
        text: Full input text containing parentheses.
        start: Index that points to the first character *after* the opening
            parenthesis that started the block.

    Returns:
        The index of the matching closing parenthesis, or ``None`` if no match
        is found.
    """
    paren_count = 1
    for i, char in enumerate(text[start:], start):
        if char == '(':  
            paren_count += 1
        elif char == ')':
            paren_count -= 1
            if paren_count == 0:
                return i
    return None  # No matching parenthesis found

def save_json_to_file(json_data: Any, filename: str) -> None:
    """Serialize data to JSON and write it to disk.

    Args:
        json_data: Any JSON-serializable Python object.
        filename: Destination file path.
    """
    with open(filename, 'w') as f:
        json.dump(json_data, indent=2, fp=f)