"""Editor tools (batch 28): holes in walls and floors (holecut.py), moving / turning / fitting the texture of faces,
snapping a corner to another object's, notes on the map and the list of recent maps.  Mixin of EditorState.

Engine coordinates unless a name says "display"."""
from __future__ import annotations

import time
from typing import Optional

import numpy as np

F = np.array([1.0, 1.0, -1.0])
VERTEX_SNAP = 40.0          # a corner this near another object's corner sticks to it (V)
RECENT_MAX = 10


class PlusOps4:
    # ================================================================================== the surface one looks at
    def surface_at(self, origin_display, direction_display) -> Optional[dict]:
        """The static mesh surface the ray hits: {'point', 'normal' (towards the viewer), 'texture', 'mesh', 'hit'}."""
        from .. import facepaint
        from ..facepaint import _tris
        o = np.asarray(origin_display, np.float64) * F
        d = np.asarray(direction_display, np.float64) * F
        d = d / max(np.linalg.norm(d), 1e-12)
        h = facepaint.pick(self.opt, o, d)
        if h is None:
            return None
        me = self.opt.meshes[h["mesh"]]
        sm = me.lods[0].parts[h["part"]].submeshes[h["sub"]]
        tri = _tris(sm)[h["tri"]]
        p = sm.vertices["pos"].astype(np.float64)[tri]
        if h["kind"] == "prop":
            pr = self.opt.props[h["index"]]
            M = np.linalg.inv(me.world_transform.astype(np.float64)) @ pr.transform.astype(np.float64)
            p = p @ M[:3, :3] + M[3, :3]
        n = np.cross(p[1] - p[0], p[2] - p[0])
        n /= max(np.linalg.norm(n), 1e-12)
        if n @ d > 0:
            n = -n
        return {"point": np.asarray(h["point"], np.float64), "normal": n, "texture": str(h.get("texture") or ""),
                "mesh": h["mesh"], "kind": h["kind"], "hit": h}

    def wall_thickness(self, point, normal, limit: float = None) -> float:
        """How thick the wall / slab is behind ``point``: the first surface met going in (0: nothing behind)."""
        from .. import facepaint, holecut
        lim = holecut.THROUGH_SEARCH if limit is None else float(limit)
        n = np.asarray(normal, np.float64)
        h = facepaint.pick(self.opt, np.asarray(point, np.float64) - n * 0.5, -n)
        if h is None or h["t"] > lim:
            return 0.0
        return float(h["t"]) + 0.5

    # ================================================================================== holes
    def hole_outline(self, shape: str, w: float, h: float, ragged: float = 0.0, seed: int = 1, angle: float = 0.0,
                     sides: int = 24) -> np.ndarray:
        from .. import holecut
        pts = holecut.outline(shape, w, h, sides, ragged, seed)
        if angle:
            a = np.radians(angle)
            R = np.array([[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]])
            pts = pts @ R
        return pts

    def cut_hole(self, point, normal, shape: str = "rect", w: float = 120.0, h: float = 210.0, mode: str = "through",
                 depth: float = 40.0, ragged: float = 0.0, seed: int = 1, angle: float = 0.0, texture: str = "",
                 tile: float = 128.0, collision: bool = True) -> str:
        """Cut a hole in the surface at ``point`` (its ``normal`` towards the viewer): ``mode`` 'through' (a door, a
        window, a hatch: through the wall / the slab, its jambs lined) or 'pit' (a pothole, a pit, a niche ``depth`` deep,
        with walls and a bottom).  The meshes, the height map (.hm) and the collision boxes are cut; the lining is a new
        mesh with ``texture`` (empty: the surface's own) and its floor / wall faces and boxes."""
        from .. import crop, hmcopy, holecut, meshbox, regioncopy, solids
        if self.opt is None:
            raise ValueError("open a map first")
        p = np.asarray(point, np.float64)
        n = np.asarray(normal, np.float64)
        n = n / max(np.linalg.norm(n), 1e-12)
        pts = self.hole_outline(shape, w, h, ragged, seed, angle)
        if mode == "through":
            back = self.wall_thickness(p, n)
        else:
            back = 0.0
        hole = holecut.Hole(p, n, pts, back)
        self.push_undo(True, "cut a hole")
        res = holecut.cut_meshes(self.opt, hole)
        if not res["meshes"]:
            self.undo_discard_last() if hasattr(self, "undo_discard_last") else None
            raise ValueError("nothing to cut there: look at a wall or a floor of the map (its own meshes, not a prop)")
        lining = []
        if mode == "through":
            if back > 1.0:
                lining = holecut.side_faces(hole, 0.0, back, bottom=False)
        else:
            depth = max(2.0, float(depth))
            lining = holecut.side_faces(hole, 0.0, depth, bottom=True)
        tex = (texture or "").strip()
        if not tex:
            mesh0 = self.opt.meshes[res["meshes"][0]]
            try:
                tex = str(mesh0.materials[mesh0.lods[0].parts[0].submeshes[0].material_index].diffuse)
            except Exception:
                tex = "tablones.tex"
        tex = tex.replace("\\", "/").split("/")[-1]
        if not tex.lower().endswith(".tex"):
            tex += ".tex"
        if self.fs.texture(tex) is None:
            tex = "tablones.tex"
        if lining:
            me = solids.mesh_from_faces(self.opt, lining, tex, float(tile))
            crop.add_mesh(self.opt, me)
        nf = nb_new = nb_drop = 0
        if collision and not self.opt.old_format:
            try:
                hm = self.heightmap_edit()
            except ValueError:
                hm = None
            if hm is not None:
                faces = hmcopy.unique_faces(hm)
                faces, nf = holecut.cut_hm_faces(faces, hole, hmcopy.make_face)
                for q, nn in lining:
                    if nn[1] < -0.7:
                        continue
                    try:
                        faces.append(hmcopy.make_face(q, nn))
                    except ValueError:
                        pass
                b = list(hmcopy.box(hm.root))              # (x0, z0, x1, z1) as build_tree takes them (see add_faces)
                for f in faces:
                    x0, z0, x1, z1 = hmcopy.face_bounds(f)
                    b = [min(b[0], x0 - 1), min(b[1], z0 - 1), max(b[2], x1 + 1), max(b[3], z1 + 1)]
                hm.root = hmcopy.build_tree(faces, tuple(b), max(hmcopy.tree_depth(hm.root), 1))
            reach = back if mode == "through" else float(depth)
            new, drop = holecut.split_boxes(meshbox.map_boxes(self.opt), hole, reach)
            if drop:
                crop.remove_collision_indices(self.opt, drop)
            if mode != "through" and abs(n[1]) > 0.95:          # the pit's bottom: a thin box under it
                lo, hi = hole.pts.min(0), hole.pts.max(0)
                mid = hole.to3((lo + hi) / 2, -float(depth) - 5.0)
                x = hole.u
                y = np.array([0.0, 1.0, 0.0])
                z = np.cross(x, y)
                ax = np.array([x, y, z])
                half = np.array([(hi[0] - lo[0]) / 2, 5.0, (hi[1] - lo[1]) / 2])
                new.append((mid, half, ax))
            if new:
                regioncopy.add_boxes(self.opt, new)
            nb_new, nb_drop = len(new), len(drop)
        self.dirty_map = self.needs_rebake = True
        self._walk_key = self._ff_key = None
        try:
            self._changed_geometry()
        except Exception:
            pass
        what = {"through": "hole through", "pit": "pit"}.get(mode, mode)
        return (f"{what}: {res['triangles']} triangles cut in {len(res['meshes'])} meshes"
                + (f", lined {len(lining)} faces ({tex})" if lining else "")
                + (f", {nf} floor / wall faces cut, {nb_drop} boxes split into {nb_new}" if collision else "")
                + (f" - the wall is {back:.0f} cm thick" if mode == "through" and back > 0 else
                   (" - nothing behind it: the hole opens onto the void" if mode == "through" else ""))
                + " - save the map")

    # ================================================================================== texture of faces
    def texture_faces(self, hit: dict, mode: str, op: str, value: float = 0.0) -> str:
        """Move / turn / fit the texture on the picked face(s) (``mode``: 'triangle', 'flat', 'material' as in Paint):
        ``op`` 'u' / 'v' (move it by ``value`` of its size), 'rot' (90 degrees), 'flip', 'scale' (x ``value``), 'fit'
        (once over the faces), 'world' (by the map's coordinates every ``value`` cm: lines up with the faces beside)."""
        from .. import facepaint, holecut
        if hit is None:
            raise ValueError("click a face of the map first (Paint faces tool)")
        me = self.opt.meshes[hit["mesh"]]
        if self.is_locked(me, "mesh"):
            return "locked: not changed"
        part = me.lods[0].parts[hit["part"]]
        sm = part.submeshes[hit["sub"]]
        if mode == "material":
            ids = np.arange(len(sm.indices) // 3)
        else:
            ids = np.asarray(facepaint.select(self.opt, hit, "triangle" if mode == "triangle" else "flat"))
        if not len(ids):
            raise ValueError("no faces")
        self.push_undo(True, "texture of faces")
        n_before = len(part.submeshes)
        facepaint._split(part, hit["sub"], ids, sm.material_index)
        tgt = part.submeshes[hit["sub"] + 1] if len(part.submeshes) > n_before else sm
        uv = tgt.vertices["uv"].astype(np.float64)
        pos = tgt.vertices["pos"].astype(np.float64)
        c = uv.mean(0)
        if op == "u":
            uv[:, 0] += value
        elif op == "v":
            uv[:, 1] += value
        elif op == "rot":
            d = uv - c
            uv = c + np.stack([d[:, 1], -d[:, 0]], 1)
        elif op == "flip":
            uv[:, 0] = 2 * c[0] - uv[:, 0]
        elif op == "scale":
            k = float(value) if value else 1.0
            uv = c + (uv - c) / k
        elif op in ("fit", "world"):
            nrm = tgt.vertices["nrm"].astype(np.float64).sum(0)
            u, v, _n = holecut.frame(nrm if np.linalg.norm(nrm) > 1e-6 else np.array([0.0, 1.0, 0.0]))
            a, b = pos @ u, pos @ v
            if op == "fit":
                ra, rb = max(np.ptp(a), 1e-6), max(np.ptp(b), 1e-6)
                uv = np.stack([(a - a.min()) / ra, 1.0 - (b - b.min()) / rb], 1)
            else:
                t = max(float(value) or 128.0, 1.0)
                uv = np.stack([a / t, -b / t], 1)
        else:
            raise ValueError(f"unknown operation {op}")
        tgt.vertices["uv"] = uv.astype(np.float32)
        self.dirty_map = self.needs_rebake = True
        return f"texture of {len(ids)} triangles: {op} - save the map"

    # ================================================================================== snap a corner to a corner
    def snap_to_vertex(self, sel, pos, tol: float = VERTEX_SNAP):
        """``pos`` (the selection's new position) moved so that the corner of its box nearest to another object's corner
        lands on it, when they are closer than ``tol``; else ``pos`` as it is."""
        b = self.engine_bounds(sel)
        if b is None or self.geometry is None:
            return np.asarray(pos, np.float64)
        p0 = np.asarray(self.position_of(sel), np.float64)
        p = np.asarray(pos, np.float64)
        lo, hi = b[0] + (p - p0), b[1] + (p - p0)
        mine = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
        best, move = tol, None
        for inst in self.geometry.instances:
            if inst.ref is sel.ref:
                continue
            olo = np.array([inst.lo[0], inst.lo[1], -inst.hi[2]], np.float64)
            ohi = np.array([inst.hi[0], inst.hi[1], -inst.lo[2]], np.float64)
            if np.any(olo - hi > tol) or np.any(lo - ohi > tol) or float(np.max(ohi - olo)) > 3000.0:
                continue
            theirs = np.array([[x, y, z] for x in (olo[0], ohi[0]) for y in (olo[1], ohi[1]) for z in (olo[2], ohi[2])])
            d = np.linalg.norm(mine[:, None, :] - theirs[None, :, :], axis=2)
            i, j = np.unravel_index(int(np.argmin(d)), d.shape)
            if d[i, j] < best:
                best, move = float(d[i, j]), theirs[j] - mine[i]
        return p if move is None else p + move

    # ================================================================================== notes on the map
    def _notes_all(self) -> dict:
        from .. import settings
        v = settings.get("map_notes", {}) or {}
        return dict(v) if isinstance(v, dict) else {}

    def notes(self) -> list:
        """This map's notes: [{'text', 'pos' (engine), 'done', 'time'}]."""
        return [dict(n, pos=np.asarray(n["pos"], np.float64)) for n in self._notes_all().get(self.map_stem().lower(), [])]

    def _save_notes(self, lst) -> None:
        from .. import settings
        d = self._notes_all()
        key = self.map_stem().lower()
        clean = [{"text": str(n["text"]), "pos": [float(v) for v in n["pos"]], "done": bool(n.get("done")),
                  "time": float(n.get("time", 0))} for n in lst]
        if clean:
            d[key] = clean
        else:
            d.pop(key, None)
        settings.set("map_notes", d)

    def add_note(self, text: str, pos) -> str:
        text = (text or "").strip()
        if not text:
            raise ValueError("write the note first")
        lst = self.notes()
        lst.append({"text": text, "pos": np.asarray(pos, np.float64), "done": False, "time": time.time()})
        self._save_notes(lst)
        return f"note {len(lst)} added (only in the editor: the game never sees it)"

    def set_note(self, i: int, text=None, done=None) -> None:
        lst = self.notes()
        if 0 <= i < len(lst):
            if text is not None:
                lst[i]["text"] = text
            if done is not None:
                lst[i]["done"] = bool(done)
            self._save_notes(lst)

    def delete_note(self, i: int) -> None:
        lst = self.notes()
        if 0 <= i < len(lst):
            lst.pop(i)
            self._save_notes(lst)

    # ================================================================================== recent maps
    def remember_recent(self, name: str) -> None:
        from .. import settings
        v = [str(x) for x in (settings.get("recent_scenes", []) or []) if str(x).lower() != str(name).lower()]
        settings.set("recent_scenes", ([str(name)] + v)[:RECENT_MAX])

    def recent_scenes(self) -> list:
        from .. import settings
        v = settings.get("recent_scenes", []) or []
        return [str(x) for x in v][:RECENT_MAX]
