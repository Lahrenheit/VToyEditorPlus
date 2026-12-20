"""Batch 19: more shapes - tube, pipe, half / quarter pipe, arch, doorway, room, dome, sphere, spiral stairs, ring, star,
stepped pyramid, arched bridge, gable roof."""
import tempfile

import numpy as np
import pytest
import _path

from vtoy import shapes

NEW = ("tube", "pipe", "half_pipe", "quarter_pipe", "arch", "doorway", "room", "dome", "sphere", "spiral", "ring", "star",
       "podium", "bridge", "roof")


def _local(k, yaw=0.0, at=(0.0, 0.0, 0.0)):
    return shapes.faces(k, shapes.DEFAULT_SIZE[k], at, yaw, shapes.DEFAULT_SIDES.get(k, 16), shapes.DEFAULT_STEPS.get(k, 8),
                        shapes.DEFAULT_THICK.get(k, 20.0))


def _volume(fs):
    v = 0.0
    for p, n in fs:
        a = np.zeros(3)
        for i in range(1, len(p) - 1):
            a += np.cross(p[i] - p[0], p[i + 1] - p[0]) / 2
        v += (p.mean(0) @ n) * np.linalg.norm(a) / 3
    return v


def _inside(pt, box):
    c, h, ax = box
    loc = ax @ (np.asarray(pt, float) - c)
    return bool(np.all(np.abs(loc) <= h + 1e-6))


@pytest.mark.parametrize("k", NEW)
def test_new_shape_closed_and_outward(k):
    """Every new shape is a closed solid with its normals out: the divergence theorem gives its volume, positive and
    the same wherever it is put and turned; it stands on its bottom centre."""
    assert k in shapes.KINDS and k in shapes.DEFAULT_SIZE
    fs = _local(k)
    v = _volume(fs)
    assert v > 0
    w, h, d = shapes.DEFAULT_SIZE[k]
    lo = np.min([p.min(0) for p, _ in fs], 0)
    hi = np.max([p.max(0) for p, _ in fs], 0)
    assert lo[1] == pytest.approx(0.0, abs=1e-6) and hi[1] == pytest.approx(h, rel=1e-3)
    assert v < w * h * d * 1.0001
    moved = _local(k, 37.0, (500.0, 20.0, -300.0))
    assert _volume(moved) == pytest.approx(v, rel=1e-6, abs=1.0)


def test_known_volumes():
    """Hollow tube and pipe as thick as asked; the sphere and the dome near the true ones (polygons, so a bit less)."""
    tube = _volume(_local("tube"))
    assert tube == pytest.approx(np.pi * (100 ** 2 - 80 ** 2) * 300, rel=0.05)
    pipe = _volume(_local("pipe"))
    assert pipe == pytest.approx(np.pi * (150 ** 2 - 130 ** 2) * 800, rel=0.05)
    sph = _volume(_local("sphere"))
    assert 0.9 * 4 / 3 * np.pi * 100 ** 3 < sph < 4 / 3 * np.pi * 100 ** 3
    dome = _volume(_local("dome"))
    assert 0.9 * 2 / 3 * np.pi * 200 ** 3 < dome < 2 / 3 * np.pi * 200 ** 3


def test_hollow_shapes_boxes_leave_the_hollow_free():
    """The boxes of a room leave its door and inside free, an arch's its gate, a doorway's its door and a tube's its
    inside; they still block the walls."""
    def bx(k, yaw=0.0, at=(0.0, 0.0, 0.0)):
        return shapes.boxes(k, shapes.DEFAULT_SIZE[k], at, yaw, 16, 8, shapes.DEFAULT_THICK.get(k, 20.0))
    room = bx("room")
    free = [(0, 100, -250 + 10), (0, 100, 0), (0, 200, -240)]                # the door, the inside, under the lintel
    assert not any(_inside(p, b) for p in free for b in room)
    assert any(_inside((-245, 100, 0), b) for b in room) and any(_inside((0, 295, 0), b) for b in room)
    assert any(_inside((100, 100, -245), b) for b in room)                    # the front wall beside the door
    arch = bx("arch")
    assert not any(_inside((0, 100, 0), b) for b in arch) and not any(_inside((0, 330, 0), b) for b in arch)
    assert any(_inside((-190, 200, 0), b) for b in arch) and any(_inside((0, 395, 0), b) for b in arch)
    door = bx("doorway")
    assert not any(_inside((0, 100, 0), b) for b in door) and any(_inside((0, 250, 0), b) for b in door)
    tube = bx("tube", 25.0, (1000.0, 0.0, 0.0))
    assert not any(_inside((1000, 150, 0), b) for b in tube)
    for a in np.linspace(0, 2 * np.pi, 12, endpoint=False):                  # the wall all round
        assert any(_inside((1000 + 90 * np.cos(a), 150, 90 * np.sin(a)), b) for b in tube)
    for k in shapes.CLIMB:
        assert bx(k) is None


def test_spiral_steps_climbable():
    """Each step of the spiral staircase rises height / steps; one full turn."""
    k = "spiral"
    fs = _local(k)
    tops = sorted({round(float(p[:, 1].max()), 3) for p, n in fs if n[1] > 0.99})
    assert len(tops) >= 20 and max(np.diff(tops)) <= 400 / 20 + 1e-6


def test_shapes_into_a_map():
    """Each new shape goes into a real map as a mesh with its collision; the pipe's inside is a floor one walks on."""
    from test_batch7 import _st
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        rec = next(r for r in st.scene.modules if r.clean_name.lower() == "mp_cstartpoint")
        sp = np.array(rec.parsed.position) + [4000.0, 0.0, 0.0]
        for k in NEW:
            msg = st.add_shape(k, None, sp, 0.0, "tablones.tex", 128.0, True)
            assert k in msg and "triangles" in msg, msg
        p = sp + [0.0, 2000.0, 3000.0]
        st.add_shape("pipe", None, p, 0.0, "tablones.tex", 128.0, True)
        assert st.floor_below(p[0], p[2], p[1] + 150.0) == pytest.approx(p[1] + 20.0, abs=3.0)
        st.save_map()
