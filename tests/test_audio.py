import numpy as np

from dragonspire import audio


def test_every_sound_synthesizes_to_a_short_audible_clip():
    assert len(audio.SOUND_NAMES) >= 25
    for name in audio.SOUND_NAMES:
        a = audio.synth(name)
        assert a.dtype == np.float32 and a.ndim == 1, name
        assert 0.015 <= len(a) / audio.RATE <= 4.0, name
        assert np.isfinite(a).all(), name
        peak = float(np.abs(a).max())
        assert 0.05 < peak <= 1.0, name


def test_sound_variants_differ():
    a, b = audio.synth("step"), audio.synth("step", variant=1)
    assert len(a) != len(b) or not np.allclose(a, b)


def test_music_tracks_are_seamless_loops():
    for name in audio.MUSIC_NAMES:
        a = audio.music(name)
        assert a.dtype == np.float32, name
        assert len(a) / audio.RATE >= 8.0, name
        assert float(np.abs(a).max()) <= 1.0, name
        assert float(np.abs(a).max()) > 0.1, name
        assert abs(float(a[-1]) - float(a[0])) < 0.08, name      # no click at the loop seam


def test_audio_without_a_device_is_a_silent_noop():
    au = audio.Audio(enabled=False)
    assert not au.ok
    au.set_volumes(0.5, 0.5, 0.5)
    au.play("coin")
    au.play("no_such_sound")
    au.play_at("bell", 10.0, 10.0, (0.0, 0.0, 0.0))
    au.play_music("town")
    au.stop_music()
    au.update(0.1)


def test_audio_on_dummy_device_plays_without_crashing():
    au = audio.Audio(enabled=True)
    au.set_volumes(0.8, 0.5, 0.8)
    au.play("coin")
    au.play("no_such_sound")
    au.play_at("bell", 12.0, 5.0, (0.0, 0.0, 0.3))
    au.update(0.1)
