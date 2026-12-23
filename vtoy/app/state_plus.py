"""Editor tools (batch 25): the test shot, a deeper map check (also before exporting), copies round a circle, snapping to
the edges of what is near, pieces (prefabs) shared as files, the undo history, the texture list of the picker and the
radar of destroy-the-target maps.  Mixin of EditorState (first in its bases: validate_map here adds to ToolOps's).

Everything works in engine coordinates unless a name says "display" (the view: z turned round)."""
from __future__ import annotations

import os
import shutil
import time
from typing import List, Optional

import numpy as np

from .. import crop as cropmod

F = np.array([1.0, 1.0, -1.0])
SHOT_RANGE = 40000.0       # a test shot goes this far (400 m)
SHOT_SLACK = 15.0          # a box this close in front of what one sees is the wall itself, not an invisible one
BODY_Y = 90.0              # a start point's player: his middle is this high over the point
SNAP_NEAR = 400.0          # edge snapping looks at the objects whose box is this near
BIG_SNAP = 3000.0          # ... and leaves out the huge ones (the ground, a whole street)


def _ray_obbs(o, d, boxes):
    """Distance along the ray to each oriented box [(centre, half, axes rows)]; inf where it misses."""
    if not boxes:
        return np.zeros(0)
    c = np.array([b[0] for b in boxes], np.float64)
    h = np.array([b[1] for b in boxes], np.float64)
    ax = np.array([b[2] for b in boxes], np.float64)
    lo_ = np.einsum("nij,nj->ni", ax, o - c)
    ld = np.einsum("nij,j->ni", ax, d)
    with np.errstate(divide="ignore", invalid="ignore"):
        inv = 1.0 / np.where(np.abs(ld) < 1e-12, 1e-12, ld)
        t0, t1 = (-h - lo_) * inv, (h - lo_) * inv
    tn = np.minimum(t0, t1).max(1)
    tf = np.maximum(t0, t1).min(1)
    hit = tf >= np.maximum(tn, 0.0)
    return np.where(hit, np.where(tn > 0, tn, 0.0), np.inf)


def _pip2(pt, poly) -> bool:
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > pt[1]) != (y2 > pt[1]):
            xi = x1 + (pt[1] - y1) * (x2 - x1) / (y2 - y1)
            if pt[0] < xi:
                inside = not inside
    return inside


def ray_hm_faces(o, d, faces, tmax: float = SHOT_RANGE):
    """(t, face) of the nearest face of a height map hit by the ray (both sides), or (inf, None)."""
    best, bf = np.inf, None
    if not faces:
        return best, bf
    n = np.array([f.normal for f in faces], np.float64)
    dist = np.array([f.distance for f in faces], np.float64)
    den = n @ d
    with np.errstate(divide="ignore", invalid="ignore"):
        t = -(n @ o + dist) / den
    ok = (np.abs(den) > 1e-9) & (t > 0.5) & (t < tmax)
    for i in np.argsort(np.where(ok, t, np.inf)):
        if not ok[i] or t[i] >= best:
            break
        p = o + d * t[i]
        drop = int(np.argmax(np.abs(n[i])))
        keep = [k for k in range(3) if k != drop]
        if any(_pip2(p[keep], np.asarray(c, np.float64)[:, keep]) for c in faces[i].contours if len(c) >= 3):
            best, bf = float(t[i]), faces[i]
    return best, bf


class PlusOps:
    # ================================================================================== test shot
    def _shot_boxes(self):
        from .. import meshbox
        key = (id(self.opt), len(cropmod.read_block(self.opt).boxes) if self.opt is not None else 0,
               getattr(self, "_cb_ver", 0), self.dirty_map)
        if getattr(self, "_shot_key", None) != key:
            self._shot_key, self._shot_bx = key, meshbox.map_boxes(self.opt)
        return self._shot_bx

    def test_shot(self, origin_display, direction_display, max_dist: float = SHOT_RANGE) -> dict:
        """Where a bullet fired along the view ray stops, and what one sees there.  {'origin', 'dir' (engine),
        'visible': (t, point, texture) | None, 'box': (t, index, point) | None, 'hm': (t, point, normal) | None,
        'verdict': 'invisible_box' | 'invisible_hm' | 'no_collision' | 'ok' | 'nothing', 'msg'}."""
        from .. import facepaint
        if self.opt is None:
            raise ValueError("open a map first")
        o = np.asarray(origin_display, np.float64) * F
        d = np.asarray(direction_display, np.float64) * F
        d = d / max(np.linalg.norm(d), 1e-12)
        out = {"origin": o, "dir": d, "visible": None, "box": None, "hm": None}
        try:
            v = facepaint.pick(self.opt, o, d)
        except Exception:
            v = None
        if v is not None and v["t"] < max_dist:
            out["visible"] = (float(v["t"]), np.asarray(v["point"], np.float64), str(v.get("texture") or ""))
        bx = self._shot_boxes()
        t = _ray_obbs(o, d, bx)
        if len(t):
            i = int(np.argmin(t))
            if np.isfinite(t[i]) and t[i] < max_dist:
                out["box"] = (float(t[i]), i, o + d * t[i])
        try:
            _, faces = self._floor_faces()
        except Exception:
            faces = []
        th, f = ray_hm_faces(o, d, faces, max_dist)
        if f is not None:
            out["hm"] = (th, o + d * th, np.asarray(f.normal, np.float64))
        tv = out["visible"][0] if out["visible"] else np.inf
        tb = out["box"][0] if out["box"] else np.inf
        tm = out["hm"][0] if out["hm"] else np.inf
        first = min(tb, tm)
        if not np.isfinite(tv) and not np.isfinite(first):
            out["verdict"], out["msg"] = "nothing", "the shot hits nothing (open sky)"
        elif first < tv - SHOT_SLACK:
            what = (f"collision box #{out['box'][1]}" if tb <= tm else
                    ("a floor face" if out["hm"][2][1] > 0.7 else "a wall face") + " of the height map (.hm)")
            out["verdict"] = "invisible_box" if tb <= tm else "invisible_hm"
            gap = (tv - first) / 100.0 if np.isfinite(tv) else None
            out["msg"] = (f"INVISIBLE WALL: {what} stops the shot at {first / 100:.2f} m"
                          + (f", {gap:.2f} m before what you see" if gap is not None else ", where nothing is seen"))
        elif not np.isfinite(first) or first > tv + SHOT_SLACK:
            out["verdict"] = "no_collision"
            out["msg"] = (f"NO COLLISION: the shot goes through what you see at {tv / 100:.2f} m"
                          + (f" ({out['visible'][2]})" if out["visible"] and out["visible"][2] else ""))
        else:
            what = f"box #{out['box'][1]}" if tb <= tm else "the height map"
            out["verdict"], out["msg"] = "ok", f"ok: stops on what you see at {tv / 100:.2f} m ({what})"
        return out

    # ================================================================================== the deeper map check
    def validate_map(self, deep: bool = False) -> List[dict]:
        """ToolOps.validate_map, plus: teams of different size, start points inside a collision box (stuck), meshes too
        big for the game (over 65536 corners in one piece) and, with ``deep``, what has no collision."""
        out = [r for r in super().validate_map() if r["level"] != "ok"]

        def add(level, msg, pos=None):
            out.append({"level": level, "msg": msg, "pos": None if pos is None else np.asarray(pos, np.float64)})

        try:
            teams, spawns = {}, []
            for r in self.scene.modules:
                if r.clean_name.lower() == "mp_cstartpoint" and r.parsed is not None:
                    teams[r.parsed.team] = teams.get(r.parsed.team, 0) + 1
                    spawns.append((str(r.object_name).rstrip("\0"), np.asarray(r.parsed.position, np.float64)))
            if self.game_mode() in ("DMT", "B", "DO", "CONT") and len(teams) == 2 and len(set(teams.values())) > 1:
                add("warning", "the teams have a different number of start points: "
                    + ", ".join(f"team {k}: {v}" for k, v in sorted(teams.items())))
            bx = self._shot_boxes() if self.opt is not None else []
            if bx and spawns:
                c = np.array([b[0] for b in bx]); h = np.array([b[1] for b in bx]); ax = np.array([b[2] for b in bx])
                for name, p in spawns:
                    q = p + [0.0, BODY_Y, 0.0]
                    loc = np.einsum("nij,nj->ni", ax, q - c)
                    inside = np.all(np.abs(loc) < h - 2.0, axis=1)
                    if inside.any():
                        add("error", f"{name}: inside collision box #{int(np.argmax(inside))} (the player is stuck)", p)
        except Exception as e:
            add("warning", f"could not check the start points: {e}")
        if self.opt is not None:
            big = 0
            for me in self.opt.meshes:
                for lod in me.lods[:1]:
                    for part in lod.parts:
                        for sm in part.submeshes:
                            if sm.vertices is not None and len(sm.vertices) > 65536:
                                big += 1
            if big:
                add("error", f"{big} mesh pieces have more than 65536 corners: the game cannot draw them")
        if deep and self.opt is not None:
            try:
                found = self.without_collision("", 0.15)
                if found:
                    worst = []
                    for kind, i, cv in found:
                        try:
                            ref = self.opt.meshes[i] if kind == "mesh" else self.opt.props[i]
                            from .state import Selection
                            b = self.engine_bounds(Selection(kind, ref, ""))
                            if b is None:
                                continue
                            size = float(np.max(b[1] - b[0]))
                            if size < 80.0 or size > 6000.0:       # pebbles / the sky box
                                continue
                            worst.append((size, kind, i, (b[0] + b[1]) / 2))
                        except Exception:
                            continue
                    worst.sort(key=lambda w: -w[0])
                    if worst:
                        add("info", f"{len(worst)} objects you can see have (almost) no collision: shots and players go "
                                    "through them. Often on purpose (roofs, far walls, decoration): check the ones that "
                                    "should stop you (Collision > select what has no collision, Test shot)")
                        for size, kind, i, c in worst[:8]:
                            add("info", f"  {kind} {i}: {size / 100:.1f} m, no collision", c)
            except Exception as e:
                add("warning", f"could not look for objects without collision: {e}")
        if not any(r["level"] in ("error", "warning") for r in out):
            add("ok", "no problems found")
        return out

    def export_check(self) -> List[dict]:
        """The deep map check, run before exporting the map."""
        return self.validate_map(True)

    # ================================================================================== copies round a circle
    def ring_copy(self, count: int, centre, total_deg: float = 360.0, turn: bool = True) -> str:
        """``count`` more copies of the selection (group) round ``centre`` (engine), spread over ``total_deg`` degrees
        (360: a full circle, the original counts as one); ``turn``: each copy turned like its place on the circle."""
        g = self._group()
        if not g:
            raise ValueError("nothing selected")
        n = max(1, int(count))
        C = np.asarray(centre, np.float64)
        step = float(total_deg) / (n + 1 if abs(abs(float(total_deg)) - 360.0) < 1e-6 else n)
        from ..flagbase import rot_y
        self.push_undo(True, "copies round a circle")
        self._undo_off = True
        made = 0
        try:
            for s in g:
                if s.kind == "mesh":
                    piv = np.asarray(self._mesh_centre(s.ref), np.float64)
                else:
                    piv = np.asarray(self.position_of(s), np.float64)
                for k in range(1, n + 1):
                    a = step * k
                    off = (piv - C) @ rot_y(a) + C - piv
                    off[1] = 0.0
                    new = self.duplicate_selection(s, off)
                    if turn and new is not None:
                        try:
                            self.rotate_any(new, [0.0, a, 0.0])
                        except Exception:
                            pass
                    made += 1
        finally:
            self._undo_off = False
        self.dirty_map = self.needs_rebake = True
        return f"{made} copies round a circle"

    # ================================================================================== snapping to edges
    def snap_to_edges(self, sel, pos, tol: float = 20.0):
        """``pos`` (the selection's new position) moved by less than ``tol`` per axis so that a side of its box lines up
        with a side of a nearby object's box (side to side, or flush), or its bottom sits on a top."""
        b = self.engine_bounds(sel)
        if b is None or self.geometry is None:
            return np.asarray(pos, np.float64)
        p0 = np.asarray(self.position_of(sel), np.float64)
        p = np.asarray(pos, np.float64).copy()
        lo, hi = b[0] + (p - p0), b[1] + (p - p0)
        best = [None, None, None]
        for inst in self.geometry.instances:
            if inst.ref is sel.ref:
                continue
            olo = np.array([inst.lo[0], inst.lo[1], -inst.hi[2]], np.float64)
            ohi = np.array([inst.hi[0], inst.hi[1], -inst.lo[2]], np.float64)
            if float(np.max(ohi - olo)) > BIG_SNAP:
                continue
            gap = np.maximum(0.0, np.maximum(olo - hi, lo - ohi))
            if float(np.max(gap)) > SNAP_NEAR:
                continue
            for ax in range(3):
                cands = ((olo[ax] - hi[ax]), (ohi[ax] - lo[ax])) if ax == 1 else \
                    ((olo[ax] - hi[ax]), (ohi[ax] - lo[ax]), (olo[ax] - lo[ax]), (ohi[ax] - hi[ax]))
                for c in cands:
                    if abs(c) < tol and (best[ax] is None or abs(c) < abs(best[ax])):
                        best[ax] = c
        for ax in range(3):
            if best[ax] is not None:
                p[ax] += best[ax]
        return p

    # ================================================================================== pieces shared as files
    def export_prefab(self, name: str, dst: str) -> str:
        src = os.path.join(self.prefab_dir(), name + ".vtpf")
        if not os.path.isfile(src):
            raise ValueError(f"no piece '{name}'")
        if not dst.lower().endswith(".vtpf"):
            dst += ".vtpf"
        shutil.copyfile(src, dst)
        return f"piece '{name}' -> {dst}"

    def import_prefab(self, path: str) -> str:
        """A piece file from someone else into this editor's pieces (checked: only editor data can be in it)."""
        import pickle
        from .state_tools import _PieceUnpickler
        with open(path, "rb") as f:
            data = _PieceUnpickler(f).load()
        if not isinstance(data, dict) or "anchor" not in data or "meshes" not in data:
            raise ValueError("this is not a piece file")
        name = os.path.splitext(os.path.basename(path))[0]
        safe = "".join(c for c in name if c.isalnum() or c in "-_ ").strip() or "piece"
        dst = os.path.join(self.prefab_dir(), safe + ".vtpf")
        k = 2
        while os.path.exists(dst):
            dst = os.path.join(self.prefab_dir(), f"{safe}_{k}.vtpf")
            k += 1
        with open(dst, "wb") as f:
            pickle.dump(data, f)
        return f"piece '{os.path.splitext(os.path.basename(dst))[0]}' added"

    def prefab_info(self, name: str) -> str:
        from .state_tools import _PieceUnpickler
        try:
            with open(os.path.join(self.prefab_dir(), name + ".vtpf"), "rb") as f:
                data = _PieceUnpickler(f).load()
            s = data.get("size") or [0, 0, 0]
            return (f"{s[0] / 100:.1f} x {s[1] / 100:.1f} x {s[2] / 100:.1f} m, {len(data['modules'])} modules, "
                    f"{len(data['meshes'])} meshes, {len(data['boxes'])} boxes")
        except Exception as e:
            return f"unreadable: {e}"

    # ================================================================================== undo history
    def undo_history(self) -> list:
        """[(label, wall-clock time or None)] of the undo steps, oldest first, then the redo ones newest first:
        (undo list, redo list)."""
        undo, redo = self._undo_lists()
        return ([(u["label"], u.get("wall")) for u in undo], [(r["label"], r.get("wall")) for r in redo])

    def undo_to(self, k: int) -> str:
        """Undo until only the first ``k`` undo steps are left (k = 0: back to the start of the history)."""
        undo, _ = self._undo_lists()
        n = 0
        while len(undo) > max(0, int(k)) and undo:
            self.undo()
            n += 1
        return f"{n} steps undone"

    def redo_n(self, n: int) -> str:
        m = 0
        for _ in range(max(0, int(n))):
            if not self.redo():
                break
            m += 1
        return f"{m} steps redone"

    # ================================================================================== textures for the picker
    def all_textures(self) -> list:
        """Every .tex of the game (names as materials write them), cached."""
        key = (id(self.fs), len(getattr(self.fs, "index", {})))
        if getattr(self, "_alltex_key", None) != key:
            names = []
            for p in self.fs.list("texs", ".tex"):
                names.append(p.split("/")[-1])
            self._alltex_key, self._alltex = key, sorted(dict.fromkeys(names), key=str.lower)
        return self._alltex

    # ================================================================================== the radar of destroy the target
    def radar_plan(self) -> dict:
        """What the minimap of a destroy-the-target map points at: {'zones': [(name, pos)], 'nearest': does the map's
        DLL point at the nearest zone still standing (else: always at the first one, 'bombZone'),
        'spawns': [(name, team, pos, zone name, distance)]}."""
        if self.scene is None:
            return {"zones": [], "nearest": False, "spawns": []}
        zones = []
        for r in self.scene.modules:
            if r.clean_name.lower() == "mp_bombzone" and r.parsed is not None:
                try:
                    zones.append((str(r.object_name).rstrip("\0"), np.asarray(self.position_of(self._sel(r)), np.float64)))
                except Exception:
                    pass
        zones.sort(key=lambda z: (z[0].lower() != "bombzone", z[0].lower()))
        rules = None
        try:
            rules = self.bomb_zone_rules()
        except Exception:
            pass
        nearest = bool(rules and rules[3])
        spawns = []
        for r in self.scene.modules:
            if r.clean_name.lower() != "mp_cstartpoint" or r.parsed is None or not zones:
                continue
            p = np.asarray(r.parsed.position, np.float64)
            if nearest:
                z = min(zones, key=lambda z: float(np.hypot(*(z[1] - p)[[0, 2]])))
            else:
                z = zones[0]
            spawns.append((str(r.object_name).rstrip("\0"), int(r.parsed.team), p, z[0], float(np.hypot(*(z[1] - p)[[0, 2]]))))
        return {"zones": zones, "nearest": nearest, "spawns": spawns}

    def radar_target(self, at) -> Optional[tuple]:
        """(zone name, zone position) the minimap points at for a player at ``at`` (engine), or None."""
        plan = self.radar_plan()
        if not plan["zones"]:
            return None
        p = np.asarray(at, np.float64)
        if plan["nearest"]:
            return min(plan["zones"], key=lambda z: float(np.hypot(*(z[1] - p)[[0, 2]])))
        return plan["zones"][0]
