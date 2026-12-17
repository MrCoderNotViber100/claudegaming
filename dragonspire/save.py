"""Save games and settings live in ~/.dragonspire (or $DRAGONSPIRE_HOME)."""

from __future__ import annotations

import json
import os
from pathlib import Path

SAVE_VERSION = 1


def data_dir() -> Path:
    env = os.environ.get("DRAGONSPIRE_HOME")
    return Path(env) if env else Path.home() / ".dragonspire"


def save_path(slot: str = "save") -> Path:
    return data_dir() / f"{slot}.json"


def save_game(data: dict, slot: str = "save") -> bool:
    """Write the save atomically.  Returns False (never raises) if it cannot."""
    try:
        path = save_path(slot)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = dict(data)
        payload.setdefault("version", SAVE_VERSION)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload), encoding="utf-8")
        os.replace(tmp, path)
        return True
    except (OSError, TypeError, ValueError):
        return False


def load_game(slot: str = "save") -> dict | None:
    """The saved dict, or None if there is no usable save (missing or corrupt)."""
    try:
        data = json.loads(save_path(slot).read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeDecodeError):
        return None
    if not isinstance(data, dict) or "version" not in data:
        return None
    return data


def has_save(slot: str = "save") -> bool:
    return load_game(slot) is not None


def delete_save(slot: str = "save") -> None:
    try:
        save_path(slot).unlink()
    except OSError:
        pass
