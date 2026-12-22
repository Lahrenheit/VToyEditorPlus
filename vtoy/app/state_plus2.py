"""Editor tools (batch 26): saving a working copy on its own and bringing it back after a crash, isolating the selection,
the lines of sight between start points (spawn killing) and the camera path of a video of the map.  Mixin of
EditorState.

Engine coordinates unless a name says "display" (the view: z turned round)."""
from __future__ import annotations

import hashlib
import math
import os
import pickle
import time
from typing import List, Optional

import numpy as np

F = np.array([1.0, 1.0, -1.0])
AUTOSAVE_DIR = "autosave"          # next to the program (VTOY_AUTOSAVE_DIR elsewhere)
EYE = 160.0                        # a player's eyes over his start point
CHEST = 110.0                      # ... what an enemy aims at
SIGHT_NEAR = 4000.0                # closer than this (40 m) a start point seen from the other one is a warning


def autosave_root() -> str:
    d = os.environ.get("VTOY_AUTOSAVE_DIR")
    if not d:
        from .. import updater
        d = os.path.join(updater.program_dir(), AUTOSAVE_DIR)
    return d


def _seg_tris(a, b, tris, lo, hi) -> bool:
    """Does the segment a-b cross one of the triangles (n, 3, 3) (their boxes lo / hi)?  Its ends do not count."""
    smin, smax = np.minimum(a, b) - 1.0, np.maximum(a, b) + 1.0
    m = np.all(hi >= smin, axis=1) & np.all(lo <= smax, axis=1)
    if not m.any():
        return False
    p = tris[m]
    d = b - a
    L = float(np.linalg.norm(d))
    if L < 1e-6:
        return False
    d = d / L
    e1, e2 = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]
    h = np.cross(d, e2)
    det = (e1 * h).sum(1)
    ok = np.abs(det) > 1e-12
    f = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
    s = a - p[:, 0]
    u = f * (s * h).sum(1)
    q = np.cross(s, e1)
    v = f * (q @ d)
    t = f * (e2 * q).sum(1)
    hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 2.0) & (t < L - 2.0)
    return bool(hit.any())


class PlusOps2:
    # ================================================================================== autosave / recovery
    def autosave_path(self) -> str:
        """The working copy of this scene: autosave/<scene>_<hash of its path>.vtas."""
        path = os.path.abspath(self.scene.path or self.scene_name)
        h = hashlib.sha1(path.lower().encode("utf-8", "replace")).hexdigest()[:10]
        return os.path.join(autosave_root(), f"{self.map_stem()}_{h}.vtas")

    def autosave(self) -> Optional[str]:
        """Write the map as it is now (scene, map, height map being edited) to its working copy - only when something
        is not saved.  Nothing of the game is written.  Returns the file, or None."""
        if self.scene is None or not (self.dirty_scene or self.dirty_map):
            return None
        snap = self._snapshot(bool(self.dirty_map), "autosave")
        rec = {"version": 1, "scene_path": os.path.abspath(self.scene.path or ""), "scene_name": self.scene_name,
               "opt_path": os.path.abspath(self.opt.path) if self.opt is not None and self.opt.path else "",
               "time": time.time(), "dirty_scene": bool(self.dirty_scene), "dirty_map": bool(self.dirty_map),
               "snap": snap}
        dst = self.autosave_path()
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        tmp = dst + ".tmp"
        with open(tmp, "wb") as f:
            pickle.dump(rec, f, protocol=pickle.HIGHEST_PROTOCOL)
        os.replace(tmp, dst)
        self._autosaved_at = rec["time"]
        return dst

    def drop_autosave(self) -> None:
        """Forget the working copy (the map was saved, or the user did not want it back)."""
        try:
            if self.scene is not None:
                os.remove(self.autosave_path())
        except OSError:
            pass

    def autosave_info(self) -> Optional[dict]:
        """The working copy of this scene if it is newer than what is saved: {'time', 'dirty_scene', 'dirty_map',
        'path'}, else None (an older one is deleted)."""
        if self.scene is None:
            return None
        p = self.autosave_path()
        if not os.path.isfile(p):
            return None
        try:
            with open(p, "rb") as f:
                rec = pickle.load(f)
            saved = max(os.path.getmtime(x) for x in (rec.get("scene_path"), rec.get("opt_path")) if x and os.path.isfile(x)) \
                if any(x and os.path.isfile(x) for x in (rec.get("scene_path"), rec.get("opt_path"))) else 0.0
        except Exception:
            return None
        if rec.get("time", 0) <= saved:
            self.drop_autosave()
            return None
        return {"time": rec["time"], "dirty_scene": rec.get("dirty_scene"), "dirty_map": rec.get("dirty_map"), "path": p}

    def recover_autosave(self) -> str:
        """Put back the working copy (one undo step: Ctrl+Z goes back to what was saved)."""
        p = self.autosave_path()
        with open(p, "rb") as f:
            rec = pickle.load(f)
        snap = rec["snap"]
        self.push_undo(snap.get("opt") is not None, "recover unsaved work")
        self._restore(snap)
        self.dirty_scene = True
        self.dirty_map = bool(rec.get("dirty_map"))
        self.needs_rebake = True
        when = time.strftime("%d/%m %H:%M", time.localtime(rec["time"]))
        return f"unsaved work of {when} recovered - save the scene and the map to keep it"

    # ================================================================================== isolate the selection
    def isolating(self) -> bool:
        return getattr(self, "_iso_prev", None) is not None

    def isolate_selection(self) -> str:
        """Hide everything but the selection (and its group) - again: everything back as it was (I)."""
        if self.isolating():
            return self.end_isolation()
        g = ([self.selection] if self.selection is not None else []) + list(getattr(self, "multi", None) or [])
        keep = {self.obj_key(s.kind, s.ref) for s in g if s.kind in ("module", "mesh", "prop", "light", "decal")}
        keep.discard(None)
        keep.discard("")
        if not keep:
            return "nothing selected to isolate"
        self._iso_prev = set(self._hidden())
        n = 0
        for k, o in self._hideable():
            key = self.obj_key(k, o)
            if key and key not in keep and key not in self.hidden:
                self.hidden.add(key)
                n += 1
        self.needs_rebake = True
        return f"only the selection is shown ({n} objects hidden for now) - I again shows everything"

    def end_isolation(self) -> str:
        prev = getattr(self, "_iso_prev", None)
        if prev is None:
            return "nothing isolated"
        self.hidden = set(prev)
        self._iso_prev = None
        self.needs_rebake = True
        return "everything shown again (as before isolating)"

    # ================================================================================== lines of sight
    def _los_tris(self):
        """What stops the view - the same as the Start point check uses (StateMore._sight_tris: the map's triangles and
        its collision boxes) - with each triangle's box, cached until the map changes."""
        from .. import crop
        key = (id(self.opt), len(self.opt.meshes), len(self.opt.props), id(getattr(self, "geometry", None)),
               len(crop.read_block(self.opt).boxes), getattr(self, "_cb_ver", 0))
        if getattr(self, "_los_key", None) != key:
            tris = np.asarray(self._sight_tris(), np.float64)
            self._los_key = key
            self._los = (tris, tris.min(1) if len(tris) else np.zeros((0, 3)), tris.max(1) if len(tris) else np.zeros((0, 3)))
        return self._los

    def can_see(self, a, b) -> bool:
        """Nothing between the points a and b (engine)?  Walls, fences, glass and collision boxes stop the view."""
        tris, lo, hi = self._los_tris()
        return not _seg_tris(np.asarray(a, np.float64), np.asarray(b, np.float64), tris, lo, hi)

    def spawn_sightlines(self) -> dict:
        """Which start points see an enemy's start point (eyes to chest, either way): {'pairs': [(name a, team a,
        pos a, name b, team b, pos b, distance)] nearest first, 'checked', 'teams' (False: every one against every one,
        deathmatch), 'exposed': {name: how many enemies see it}}."""
        sp = []
        for r in self.scene.modules if self.scene is not None else []:
            if r.clean_name.lower() == "mp_cstartpoint" and r.parsed is not None:
                sp.append((str(r.object_name).rstrip("\0"), int(r.parsed.team), np.asarray(r.parsed.position, np.float64)))
        teams = self.game_mode() in ("DMT", "B", "DO", "CONT") and len({t for _, t, _ in sp}) > 1
        pairs, checked = [], 0
        exposed = {n: 0 for n, _, _ in sp}
        up_e, up_c = np.array([0.0, EYE, 0.0]), np.array([0.0, CHEST, 0.0])
        for i in range(len(sp)):
            for j in range(i + 1, len(sp)):
                na, ta, pa = sp[i]
                nb, tb, pb = sp[j]
                if teams and ta == tb:
                    continue
                checked += 1
                if self.can_see(pa + up_e, pb + up_c) or self.can_see(pb + up_e, pa + up_c):
                    d = float(np.linalg.norm(pb - pa))
                    pairs.append((na, ta, pa, nb, tb, pb, d))
                    exposed[na] += 1
                    exposed[nb] += 1
        pairs.sort(key=lambda p: p[6])
        return {"pairs": pairs, "checked": checked, "teams": teams, "exposed": exposed}

    # ================================================================================== camera path (video)
    @staticmethod
    def camera_path_sample(keys: list, t: float) -> tuple:
        """Position / yaw / pitch at ``t`` (0..1) along the keys [(pos display, yaw, pitch)]: a smooth curve through
        them (Catmull-Rom), at an even speed (time shared by the length of each stretch)."""
        if not keys:
            raise ValueError("no camera points")
        if len(keys) == 1:
            return np.asarray(keys[0][0], np.float64), float(keys[0][1]), float(keys[0][2])
        P = [np.asarray(k[0], np.float64) for k in keys]
        yaws = [float(keys[0][1])]
        for k in keys[1:]:                                    # the shortest turn from one to the next
            y = float(k[1])
            while y - yaws[-1] > 180:
                y -= 360
            while y - yaws[-1] < -180:
                y += 360
            yaws.append(y)
        pitch = [float(k[2]) for k in keys]
        L = np.array([max(float(np.linalg.norm(P[i + 1] - P[i])), 1e-3) for i in range(len(P) - 1)])
        cum = np.concatenate([[0.0], np.cumsum(L)]) / L.sum()
        t = min(max(float(t), 0.0), 1.0)
        i = min(int(np.searchsorted(cum, t, side="right")) - 1, len(P) - 2)
        u = (t - cum[i]) / max(cum[i + 1] - cum[i], 1e-9)
        p0, p1, p2, p3 = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, len(P) - 1)]
        pos = 0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u + (-p0 + 3 * p1 - 3 * p2 + p3) * u ** 3)
        s = u * u * (3 - 2 * u)
        return pos, yaws[i] + (yaws[i + 1] - yaws[i]) * s, pitch[i] + (pitch[i + 1] - pitch[i]) * s
