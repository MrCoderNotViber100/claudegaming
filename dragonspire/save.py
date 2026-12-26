"""Save games and settings live in ~/.dragonspire (or $DRAGONSPIRE_HOME)."""

from __future__ import annotations

import json
import os
from pathlib import Path

SAVE_VERSION = 1
VENGEANCE = "vengeance"                  # the slot of Dragon's Vengeance
ENDINGS = ("mercy", "vengeance")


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


def set_aside(slot: str = "save") -> None:
    """Keep a save that cannot be used under another name, before a new one takes its place."""
    try:
        os.replace(save_path(slot), save_path(slot).with_suffix(".bak"))
    except OSError:
        pass


def delete_save(slot: str = "save") -> None:
    try:
        save_path(slot).unlink()
    except OSError:
        pass


# ------------------------------------------------------- what outlives a save
def _profile() -> dict:
    """What has been finished and seen, whatever becomes of the saves."""
    try:
        data = json.loads(save_path("profile").read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def first_story_told() -> bool:
    """Has the first game been finished (in this version or in an earlier one)?"""
    if _profile().get("vengeance") is True:
        return True
    state = (load_game() or {}).get("state")
    flags = state.get("flags") if isinstance(state, dict) else None
    return isinstance(flags, list) and "dragon_slain" in flags


def remember_first_story() -> None:
    save_game({**_profile(), "vengeance": True}, "profile")


def endings_seen() -> tuple:
    seen = _profile().get("endings")
    return tuple(e for e in ENDINGS if isinstance(seen, list) and e in seen)


def remember_ending(name: str) -> None:
    seen = {*endings_seen(), name}
    save_game({**_profile(), "vengeance": True, "endings": [e for e in ENDINGS if e in seen]}, "profile")
