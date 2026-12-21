import numpy as np
import pytest

from kernel_ai.evaluation import metrics as M
from kernel_ai.render import builders, sdf, world


def test_scene_json_roundtrip_renders_identically():
    sc = builders.humanoid({"pose": "walk", "hair": "long", "outfit": "robe", "held": "staff"})
    sc2 = sdf.Scene.from_dict(sc.to_dict())
    a, b = sdf.render_scene(sc, 160), sdf.render_scene(sc2, 160)
    assert np.array_equal(a["rgb"], b["rgb"]) and np.array_equal(a["mask"], b["mask"])


def test_render_outputs_are_consistent():
    r = sdf.render_scene(builders.humanoid(), 192)
    h = 192
    assert r["rgb"].shape == (h, h, 3) and r["mask"].shape == (h, h) and r["part_id"].shape == (h, h)
    m = r["mask"] > 0.5
    assert 0.05 < m.mean() < 0.6                                   # el personaje ocupa una fracción razonable
    assert (r["part_id"][~m] == -1).all()                          # fuera de la silueta no hay partes
    assert 0 <= r["rgb"].min() and r["rgb"].max() <= 1.0
    n = r["normal"][m]
    assert np.abs(np.linalg.norm(n, axis=1) - 1).max() < 1e-3      # normales unitarias


@pytest.mark.parametrize("pose", list(builders.POSES))
def test_every_pose_renders_and_poses_differ(pose):
    r = sdf.render_scene(builders.humanoid({"pose": pose}), 128)
    assert (r["mask"] > .5).sum() > 500
    idle = sdf.render_scene(builders.humanoid({"pose": "idle"}), 128)
    if pose != "idle":
        assert M.mask_iou(r["mask"], idle["mask"]) < 0.995         # cambia la silueta


def test_flip_mirrors_silhouette():
    sc = builders.humanoid({"pose": "attack", "held": "sword"})
    a = sdf.render_scene(sc, 160)["mask"]
    b = sdf.render_scene(sdf.place(sc, flip=True), 160)["mask"]
    assert M.mask_iou(a[:, ::-1], b) > 0.97                        # espejo respecto del centro de la escena
    assert M.mask_iou(a, b) < 0.9


def test_place_scales_area_quadratically():
    sc = builders.humanoid()
    a0 = (sdf.render_scene(sc, 256)["mask"] > .5).mean()
    a1 = (sdf.render_scene(sdf.place(sc, s=0.5), 256)["mask"] > .5).mean()
    assert 0.2 < a1 / a0 < 0.3                                     # (1/2)^2 = 0.25


def test_world_library_all_render():
    kinds = [("creature", k) for k in world.CREATURES] + [("blob", k) for k in world.BLOBS] + [("prop", k) for k in world.PROPS]
    for fn, kind in kinds:
        sc = getattr(world, fn)({"kind": kind})
        r = sdf.render_scene(sc, 96)
        assert (r["mask"] > .5).sum() > 100, (fn, kind)


def test_light_direction_changes_shading_not_silhouette():
    sc = builders.humanoid()
    a = sdf.render_scene(sc, 160, light=(-0.5, -0.6, 0.6))
    b = sdf.render_scene(sc, 160, light=(0.5, -0.6, 0.6))
    assert np.array_equal(a["mask"], b["mask"])
    assert np.abs(a["light"] - b["light"]).mean() > 0.01
