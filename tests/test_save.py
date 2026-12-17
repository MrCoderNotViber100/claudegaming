import json

from dragonspire import save
from dragonspire.settings import Settings


def test_save_round_trip(tmp_path, monkeypatch):
    monkeypatch.setenv("DRAGONSPIRE_HOME", str(tmp_path))
    data = {"version": 1, "state": {"gold": 5}, "player": {"x": 1.5, "y": 2.5}}
    assert save.save_game(data)
    assert save.has_save()
    assert save.load_game() == data


def test_load_missing_save_returns_none(tmp_path, monkeypatch):
    monkeypatch.setenv("DRAGONSPIRE_HOME", str(tmp_path / "nothing_here"))
    assert save.load_game() is None
    assert not save.has_save()


def test_load_corrupt_save_returns_none(tmp_path, monkeypatch):
    monkeypatch.setenv("DRAGONSPIRE_HOME", str(tmp_path))
    p = save.save_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"\x00\xffthis is not json{{{")
    assert save.load_game() is None
    p.write_text(json.dumps([1, 2, 3]))            # valid JSON, wrong shape
    assert save.load_game() is None
    p.write_text(json.dumps({"no_version": True}))
    assert save.load_game() is None


def test_settings_clamp_and_round_trip(tmp_path, monkeypatch):
    monkeypatch.setenv("DRAGONSPIRE_HOME", str(tmp_path))
    s = Settings()
    s.sensitivity = 99.0
    s.fov = 10
    s.quality = "potato"
    s.music_volume = -3
    s.clamp()
    assert s.sensitivity == Settings.RANGES["sensitivity"][1]
    assert s.fov == Settings.RANGES["fov"][0]
    assert s.quality == "medium"
    assert s.music_volume == 0.0
    s.invert_y = True
    s.save()
    s2 = Settings.load()
    assert s2 == s


def test_settings_load_corrupt_gives_defaults(tmp_path, monkeypatch):
    monkeypatch.setenv("DRAGONSPIRE_HOME", str(tmp_path))
    (tmp_path / "settings.json").write_text("{not json")
    assert Settings.load() == Settings()
    (tmp_path / "settings.json").write_text(json.dumps({"fov": "wide", "sensitivity": 2.0, "bogus": 1}))
    s = Settings.load()
    assert s.sensitivity == 2.0 and s.fov == Settings().fov
