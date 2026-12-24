"""Player settings with validation, persisted as JSON next to the save game."""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass, fields
from typing import ClassVar

from .config import DEFAULT_LIMIT, DEFAULT_QUALITY, FRAME_LIMITS, QUALITY_PRESETS
from .save import data_dir


@dataclass
class Settings:
    sensitivity: float = 1.0
    invert_y: bool = False
    fov: int = 77
    quality: str = DEFAULT_QUALITY
    frame_limit: str = DEFAULT_LIMIT      # pictures per second, at most
    master_volume: float = 0.8
    music_volume: float = 0.5
    sfx_volume: float = 0.8
    head_bob: bool = True
    show_fps: bool = False
    show_minimap: bool = True
    hints: bool = True

    RANGES: ClassVar[dict] = {
        "sensitivity": (0.2, 3.0), "fov": (60, 100), "master_volume": (0.0, 1.0),
        "music_volume": (0.0, 1.0), "sfx_volume": (0.0, 1.0),
    }

    def clamp(self) -> "Settings":
        for name, (lo, hi) in self.RANGES.items():
            v = getattr(self, name)
            v = min(max(v, lo), hi)
            setattr(self, name, int(round(v)) if name == "fov" else float(v))
        if self.quality not in QUALITY_PRESETS:
            self.quality = DEFAULT_QUALITY
        if self.frame_limit not in FRAME_LIMITS:
            self.frame_limit = DEFAULT_LIMIT
        return self

    @property
    def max_fps(self) -> int:
        """For ``Clock.tick``: 0 is as many as the machine can do."""
        return FRAME_LIMITS[self.frame_limit]

    @property
    def plane(self) -> float:
        return math.tan(math.radians(self.fov) / 2.0)

    @classmethod
    def path(cls):
        return data_dir() / "settings.json"

    @classmethod
    def load(cls) -> "Settings":
        s = cls()
        try:
            raw = json.loads(cls.path().read_text(encoding="utf-8"))
        except (OSError, ValueError, UnicodeDecodeError):
            return s
        if not isinstance(raw, dict):
            return s
        defaults = asdict(cls())
        for f in fields(cls):
            if f.name not in raw:
                continue
            v, d = raw[f.name], defaults[f.name]
            if isinstance(d, bool):
                ok = isinstance(v, bool)
            elif isinstance(d, (int, float)):
                ok = isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
            else:
                ok = isinstance(v, type(d))
            if ok:
                setattr(s, f.name, v)
        return s.clamp()

    def save(self) -> bool:
        try:
            p = self.path()
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(asdict(self), indent=1), encoding="utf-8")
            return True
        except OSError:
            return False
