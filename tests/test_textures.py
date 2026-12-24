import numpy as np

from dragonspire.materials import M, VSCALE
from dragonspire.textures import build_sky, build_textures, SKY_HORIZON_FRAC


def test_texture_atlas_shape_and_variety():
    tex = build_textures(64)
    assert tex.shape == (len(M), 64, 64, 3)
    assert tex.dtype == np.uint8
    for m in M:
        assert tex[m].std() > 3, f"{m.name} texture is flat"


def test_textures_are_deterministic():
    a = build_textures(32)
    b = build_textures(32)
    assert np.array_equal(a, b)


def test_every_material_has_a_vertical_scale():
    assert len(VSCALE) == len(M)
    assert all(v > 0 for v in VSCALE)


def test_sky_shape_and_gradient():
    sky = build_sky(512, 256)
    assert sky.shape == (512, 256, 3)
    assert sky.dtype == np.uint8
    zenith = sky[:, 2].astype(float).mean(axis=0)
    horizon = sky[:, int(256 * SKY_HORIZON_FRAC) - 2].astype(float).mean(axis=0)
    # The zenith is a deeper blue than the hazy horizon.
    assert zenith[2] > zenith[0]
    assert horizon.sum() > zenith.sum()


def test_no_tree_or_bush_is_sliced_at_the_edge_of_its_picture():
    from dragonspire.props import build_prop_images
    images = build_prop_images()
    for kind in ("oak", "apple_tree", "bush"):
        for i, img in enumerate(images[kind]):
            m = img.mask
            assert max(m[0].sum(), m[-1].sum(), m[:, 0].sum()) <= 8, (kind, i)
