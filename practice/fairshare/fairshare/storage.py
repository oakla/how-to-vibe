"""Saving a group to a JSON file and loading it again."""

from __future__ import annotations

import json
from pathlib import Path

from fairshare.models import Group

# TODO: support other file names. For now everything goes in fairshare.json.
DEFAULT_FILE = "fairshare.json"


class StorageError(Exception):
    """Raised when the data file is missing or cannot be read."""


def load_group(path: Path) -> Group:
    """Read the group saved in PATH.

    Raises StorageError if the file does not exist or does not contain a
    group saved by fairshare. The file itself is never changed.
    """
    if not path.exists():
        raise StorageError(
            f"{path} not found (run 'python -m fairshare init NAME...' first)"
        )
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return Group.from_dict(data)
    except json.JSONDecodeError as error:
        raise StorageError(f"{path} is not valid JSON: {error}") from error
    except (KeyError, TypeError, ValueError) as error:
        raise StorageError(f"{path} does not look like a fairshare file") from error


def save_group(group: Group, path: Path) -> None:
    """Write GROUP to PATH as JSON, replacing anything already there."""
    text = json.dumps(group.to_dict(), indent=2)
    path.write_text(text + "\n", encoding="utf-8")
