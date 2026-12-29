"""Holes in the floor a player falls into (and dies), and the textures holes are lined with, remembered for every map.
Mixin of EditorState.

``find_floor_holes``: where what one sees is well under the floor collision (.hm) - a trench, an open manhole - the
player walks over an invisible floor.  ``open_floor_holes`` takes that floor (and the boxes) away there and puts a floor
far under it nobody survives landing on.  The textures lining the holes of a map, and those given to the hole tool, are
kept in the settings (with a copy of the .tex) and offered for the holes of any map."""
from __future__ import annotations

import os
import shutil
from typing import List, Optional

import numpy as np

HOLE_TEX_KEY = "hole_textures"
HOLE_TEX_MAX = 24
BLACK_TEX = "hueco_negro.tex"   # the dark floor at the bottom of holes (so the sky does not show through)
STREET = 100.0          # cm: a hole whose floor is this near the lowest floor round it is in the street (ticked)


def _tex_name(t: str) -> str:
    t = str(t or "").strip().replace("\\", "/").split("/")[-1]
    if t and not t.lower().endswith(".tex"):
        t += ".tex"
    return t


def hole_tex_dir() -> str:
    from .. import settings
    return os.path.join(os.path.dirname(os.path.abspath(settings.path())), "vtoy_hole_textures")


class PlusOps6:
    # ================================================================================== holes one falls into
    def find_floor_holes(self, cell: float = 10.0) -> List[dict]:
        """The holes of the map's floors that the floor collision still covers (floorholes.find), each with 'street'
        (at the level of the street: worth opening) and 'n' (its number).  Their textures are remembered."""
        from .. import floorholes
        if self.opt is None:
            raise ValueError("open a map first")
        if self.opt.old_format:
            raise ValueError("this map has no floor collision file (.hm) to look at")
        _, faces = self._floor_faces()
        if not faces:
            raise ValueError("this map has no floor collision (.hm)")
        tris, texs = floorholes.map_triangles(self.opt)
        with np.errstate(invalid="ignore"):
            holes = floorholes.find(tris, texs, faces, cell=cell)
        if holes:
            low = min(h["floor"] for h in holes)
            ups = [f for f in faces if f.normal[1] > 0.7]
            for h in holes:
                h["street"] = h["floor"] <= self._lowest_floor_near(ups, h, low) + STREET
        for i, h in enumerate(holes):
            h["n"] = i + 1
        found = []
        for h in holes:
            for name, _a in h["textures"][:2]:
                if name and name not in found:
                    found.append(name)
        if found:
            self.remember_hole_textures(found, os.path.splitext(self.scene_name or "")[0])
        self.floor_holes = holes
        self._fh_scene = self.scene_name
        return holes

    @staticmethod
    def _lowest_floor_near(ups, h, default: float, reach: float = 3000.0) -> float:
        """The lowest walkable floor (.hm) within ``reach`` of the hole."""
        from .. import hmcopy
        lo, hi = h["lo"] - reach, h["hi"] + reach
        best = None
        for f in ups:
            x0, z0, x1, z1 = hmcopy.face_bounds(f)
            if x1 < lo[0] or x0 > hi[0] or z1 < lo[1] or z0 > hi[1]:
                continue
            y = float(np.concatenate(f.contours)[:, 1].min())
            best = y if best is None else min(best, y)
        return default if best is None else best

    def black_texture(self) -> str:
        """The black texture of the bottom of holes (made in texs/ if the game has not got it)."""
        if self.fs.texture(BLACK_TEX) is None:
            from ..tex import Texture
            rgba = np.zeros((16, 16, 4), np.uint8)
            rgba[..., 3] = 255
            dst = os.path.join(self.fs.root, "texs", BLACK_TEX)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            Texture.from_rgba(rgba, mipmaps=True).save(dst)
            self.fs.rescan()
            self.fs._tex.clear()
        return BLACK_TEX

    def add_black_bottoms(self, holes: List[dict]) -> int:
        """A black floor (one sees it, no collision) at the bottom of each hole: the sky does not show through.
        -> how many faces."""
        from .. import crop, floorholes, solids
        faces = [f for h in holes for f in floorholes.bottom_faces(h)]
        if faces:
            crop.add_mesh(self.opt, solids.mesh_from_faces(self.opt, faces, self.black_texture(), 128.0))
        return len(faces)

    def open_floor_holes(self, holes: List[dict], drop: Optional[float] = None, black: bool = True,
                         undo: bool = True) -> str:
        """Let the players fall into ``holes`` (from find_floor_holes) and die: the floor collision over them (and every
        floor under them) is cut away, the boxes in them are split round them, and ``drop`` cm under each a floor nobody
        survives landing on is laid (the game only lets a player fall where some floor lies below; mp_player.dll takes
        (fall - 5.5 m) x 0.2 of health on landing, health 100 at most: 10.5 m kills; bspimport.KILL_DROP is 11 m).  ``black``: the bottom of each hole one sees
        is covered by a black floor (no collision), so the sky does not show through."""
        from .. import bspimport, crop, floorholes, hmcopy, holecut, meshbox, regioncopy
        if self.opt is None:
            raise ValueError("open a map first")
        holes = [h for h in holes if h is not None]
        if not holes:
            raise ValueError("no holes ticked")
        drop = float(bspimport.KILL_DROP if drop is None else drop)
        hm = self.heightmap_edit()
        if undo:
            self.push_undo(True, "let players fall into the holes")
        faces = hmcopy.unique_faces(hm)
        cut = 0
        for h in holes:
            faces, n = floorholes.open_faces(faces, h, float(h["floor"]) - drop, hmcopy.make_face)
            cut += n
        b = list(hmcopy.box(hm.root))                     # (x0, z0, x1, z1) as build_tree takes them (see cut_hole)
        for f in faces:
            x0, z0, x1, z1 = hmcopy.face_bounds(f)
            b = [min(b[0], x0 - 1), min(b[1], z0 - 1), max(b[2], x1 + 1), max(b[3], z1 + 1)]
        hm.root = hmcopy.build_tree(faces, tuple(b), max(hmcopy.tree_depth(hm.root), 1))
        nb_new = nb_drop = 0
        for h in holes:
            hole = floorholes.hole_of(h)
            hole.o = hole.o + np.array([0.0, 30.0, 0.0])  # from a little over the floor down to the deadly one
            new, gone = holecut.split_boxes(meshbox.map_boxes(self.opt), hole, drop - 80.0)
            if gone:
                crop.remove_collision_indices(self.opt, gone)
            if new:
                regioncopy.add_boxes(self.opt, new)
            nb_new += len(new)
            nb_drop += len(gone)
        nblack = self.add_black_bottoms(holes) if black else 0
        self.dirty_map = self.needs_rebake = True
        self._walk_key = self._ff_key = None
        self.floor_holes = None
        try:
            self._changed_geometry()
        except Exception:
            pass
        if nblack:
            return (f"{len(holes)} holes opened: {cut} floor faces cut, {nb_drop} boxes split into {nb_new}, a deadly "
                    f"floor {drop / 100:.0f} m under each, their bottoms black - save the map")
        return (f"{len(holes)} holes opened: {cut} floor faces cut, {nb_drop} boxes split into {nb_new}, a deadly "
                f"floor {drop / 100:.0f} m under each - save the map")

    def deadly_floors(self) -> list:
        """The deadly floors of the map (under holes and pools one falls into): [(face, y of the floor one falls from)]."""
        from .. import floorholes, hmcopy
        if self.opt is None or self.opt.old_format:
            return []
        faces = hmcopy.unique_faces(self.heightmap_edit())
        tris, _t = floorholes.map_triangles(self.opt)
        return [(faces[i], ref) for i, ref in floorholes.deadly_faces(faces, tris)]

    def set_deadly_depth(self, drop: Optional[float] = None) -> str:
        """Every deadly floor of the map ``drop`` cm (default bspimport.KILL_DROP, 11 m) under the floor one falls from:
        a shorter fall, back sooner.  Under 10.5 m a player with full health would live."""
        from .. import bspimport, hmcopy
        drop = float(bspimport.KILL_DROP if drop is None else drop)
        if drop < 1050.0:
            raise ValueError("under 10.5 m a player with full health survives the fall")
        found = self.deadly_floors()
        if not found:
            return "no deadly floor in this map"
        hm = self.heightmap_edit()
        faces = hmcopy.unique_faces(hm)
        moved = 0
        self.push_undo(True, "deadly floors' depth")
        pick = {id(f): ref for f, ref in found}
        out = []
        for f in faces:
            ref = pick.get(id(f))
            if ref is None:
                out.append(f)
                continue
            c = [np.asarray(q, np.float64).copy() for q in f.contours]
            y = float(np.concatenate(c)[:, 1].mean())
            want = ref - drop
            if abs(want - y) < 1.0:
                out.append(f)
                continue
            for q in c:
                q[:, 1] = want
            try:
                out.extend([hmcopy.make_face(q, np.array([0.0, 1.0, 0.0])) for q in c])
                moved += 1
            except ValueError:
                out.append(f)
        if not moved:
            self.undo_discard_last() if hasattr(self, "undo_discard_last") else None
            return f"the {len(found)} deadly floors are already {drop / 100:.1f} m under"
        b = list(hmcopy.box(hm.root))
        hm.root = hmcopy.build_tree(out, tuple(b), max(hmcopy.tree_depth(hm.root), 1))
        self.dirty_map = True
        self._walk_key = self._ff_key = None
        try:
            self._changed_geometry()
        except Exception:
            pass
        return f"{moved} deadly floors now {drop / 100:.1f} m under the floor one falls from - save the map"

    def bsp_deadly_zones(self, path: str, plan=None, drop: Optional[float] = None, undo: bool = True) -> str:
        """Where the CS map kills (a trigger_hurt of 100 or more: a pit, a ravine at its edge): the floors in there go and
        a deadly floor ``drop`` under its top is laid, as in a hole one falls into.  Where the map was laid is found from
        its walls when ``plan`` is not given."""
        from .. import bspimport, lightmap
        if self.opt is None or self.opt.old_format:
            return ""
        b = self.cs_map(path)
        vols = bspimport.deadly_volumes(b)
        if not vols:
            return "no place where the CS map kills"
        pl = plan if plan is not None else lightmap.find_plan(b, self.opt)
        holes = []
        for lo, hi in vols:
            q = pl.point(np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]))
            mn, mx = q.min(0), q.max(0)
            rect = np.array([[mn[0], mn[2]], [mx[0], mn[2]], [mx[0], mx[2]], [mn[0], mx[2]]])
            holes.append({"pieces": [rect], "area": float((mx[0] - mn[0]) * (mx[2] - mn[2]) / 1e4), "floor": float(mx[1]),
                          "bottom": None, "deep": None, "centre": np.array([(mn[0] + mx[0]) / 2, mx[1], (mn[2] + mx[2]) / 2]),
                          "lo": np.array([mn[0], mn[2]]), "hi": np.array([mx[0], mx[2]]), "textures": []})
        self.open_floor_holes(holes, drop, black=False, undo=undo)
        self.last_bsp_deadly = [(np.array([h["lo"][0], h["floor"] - 400.0, h["lo"][1]]),
                                 np.array([h["hi"][0], h["floor"] + 50.0, h["hi"][1]])) for h in holes]
        return (f"{len(holes)} places where CS kills (trigger_hurt): their floors gone, a deadly floor "
                f"{float(bspimport.KILL_DROP if drop is None else drop) / 100:.0f} m under each")

    def bsp_ladder_steps(self, path: str, plan=None, undo: bool = True) -> str:
        """The game has no ladders: each ladder of the CS map becomes an invisible stair in front of it (floors of the height
        map; nothing drawn, nothing in the way of who walks past it), from the floor at its foot up to its top."""
        from .. import bspimport, hmcopy, lightmap, regioncopy
        if self.opt is None or self.opt.old_format:
            return ""
        b = self.cs_map(path)
        vols = bspimport.ladder_volumes(b)
        if not vols:
            return ""
        pl = plan if plan is not None else lightmap.find_plan(b, self.opt)
        world = self.walk_world()
        faces, made, tight = [], 0, 0
        for lo, hi in vols:
            q = pl.point(np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]))
            mn, mx = q.min(0), q.max(0)
            axis = 0 if (mx[0] - mn[0]) < (mx[2] - mn[2]) else 2
            other = 2 - axis
            mid = (mn + mx) / 2
            best = None
            for side in (1, -1):
                p = mid.copy()                               # the wall it hangs on is right behind it: its top (or
                wall = False                                 # the roof it leads to) is high up there, not the ground
                for d in (10.0, 25.0):
                    p[axis] = (mx[axis] if side > 0 else mn[axis]) + side * d
                    hy = world.floor_at(p[0], p[2], mx[1] + 60.0)
                    wall |= hy is not None and hy > mn[1] + 150.0
                if wall:
                    continue
                p[axis] = (mx[axis] if side > 0 else mn[axis]) + side * 40.0
                fy = world.floor_at(p[0], p[2], mn[1] + 60.0)
                if fy is None or abs(fy - mn[1]) > 90.0:
                    continue
                if world.blocked(p[0], p[2], fy, 20.0, 175.0, 45.0):
                    continue
                if best is None or fy < best[1]:
                    best = (side, fy)
            if best is None:
                continue
            side, bottom = best
            p = mid.copy()                                   # the top: the floor it leads to, behind / over it
            p[axis] = (mn[axis] if side > 0 else mx[axis]) - side * 30.0
            ty = world.floor_at(p[0], p[2], mx[1] + 60.0)
            top = float(ty) if ty is not None and ty > bottom + 100.0 and abs(ty - mx[1]) < 120.0 else float(mx[1])
            if top - bottom < 60.0:
                continue
            depth = None
            for t in [top] + [y for y in bspimport.ladder_tops(world, mn, mx, side, axis, bottom) if abs(y - top) > 10.0]:
                depth = bspimport.ladder_depth(world, mn, mx, side, axis, bottom, t)
                if depth is not None:
                    top = t
                    break
            if depth is None:
                tight += 1
            _bx, fc = bspimport.ladder_stair(mn, mx, side, axis, bottom, top, depth=depth or bspimport.LADDER_DEPTH)
            faces += fc                                      # floors only: one still walks past or under the ladder
            made += 1
            while depth is not None and mx[1] - top > 150.0:     # it goes on past that floor, to the next one or the roof
                bottom, depth = top, None
                for t in bspimport.ladder_tops(world, mn, mx, side, axis, bottom):
                    depth = bspimport.ladder_depth(world, mn, mx, side, axis, bottom, t)
                    if depth is not None:
                        top = t
                        faces += bspimport.ladder_stair(mn, mx, side, axis, bottom, top, depth=depth)[1]
                        break
        if not made:
            return ""
        if undo:
            self.push_undo(True, "ladders as stairs")
        self._walk_key = None
        try:
            hm = self.heightmap_edit()
            hmcopy.add_faces(hm, [hmcopy.make_face(pts, n) for pts, n in faces])
        except ValueError:                                   # no height map to put them in: boxes then
            regioncopy.add_boxes(self.opt, [((p.min(0) + p.max(0)) / 2 - [0, 5.0, 0], (p.max(0) - p.min(0)) / 2 + [0, 5.0, 0], None)
                                            for p, _n in faces])
        self.dirty_map = True
        return (f"{made} ladders of CS as invisible stairs ({len(faces)} steps; the game has no ladders)"
                + (f", {tight} with little room: try them walking" if tight else ""))

    # ================================================================================== minimap (DO)
    def minimap_status(self) -> dict:
        """{'mode_dll', 'radar' (the radar DLL its mode DLL loads, None if it has none), 'settings' (of a minimap)}."""
        from .. import minimap
        out = {"mode_dll": "", "radar": None, "settings": None}
        if self.scene is None:
            return out
        name = str(self.scene.main_module_name).rstrip("\0")
        out["mode_dll"] = name
        p = getattr(self, "custom_dlls", {}).get(name.lower()) or self.find_game_dll(name)
        if not p or not os.path.isfile(p):
            return out
        try:
            out["radar"] = minimap.radar_import(open(p, "rb").read())
            if out["radar"] and out["radar"].lower() != "mp_radar.dll":
                rp = getattr(self, "custom_dlls", {}).get(out["radar"].lower()) or os.path.join(self.export_dir(),
                                                                                               out["radar"])
                if os.path.isfile(rp):
                    out["settings"] = minimap.radar_settings(open(rp, "rb").read())
        except (OSError, ValueError):
            pass
        return out

    def minimap_picture(self, zoom: float = 3000.0, mirror_x: bool = False, mirror_z: bool = False):
        """The map seen from above for the minimap (minimap.radar_picture): (rgba, x0, z1, span)."""
        from .. import floorholes, minimap, navgrid
        if self.opt is None or self.scene is None:
            raise ValueError("open a map first")
        _, faces = self._floor_faces()
        if not faces:
            raise ValueError("this map has no floor collision (.hm)")
        tris, _t = floorholes.map_triangles(self.opt)
        seeds = [p for lst in self.spawn_positions().values() for _n, p in lst]
        zones = []
        for r in self.scene.modules:
            if r.clean_name.lower() == "mp_bombzone" and r.parsed is not None:
                try:
                    pos = np.asarray(r.parsed.transform, np.float64)[3, :3]
                    rad = float(np.frombuffer(bytes(r.parsed.tail[-4:]), "<f4")[0]) if len(r.parsed.tail) >= 4 else 300.0
                    if not (50.0 <= rad <= 3000.0):
                        rad = 300.0
                except Exception:
                    continue
                nm = str(r.object_name).rstrip("\0")
                letter = "A" if nm.lower() == "bombzone" else (nm.split("_")[-1][:1].upper() if "_" in nm else "B")
                zones.append((letter, pos, rad))
                seeds.append(pos)
        if not seeds:
            raise ValueError("no start points to see where one can walk")
        g = navgrid.build(self.walk_world(), seeds, cell=40.0, max_nodes=800000)
        nodes = [g.position(n) for n in range(len(g.nodes))]
        return minimap.radar_picture(faces, tris, nodes, 40.0, zones, zoom, mirror_x=mirror_x, mirror_z=mirror_z)

    def make_minimap(self, zoom: float = 3000.0, mirror_x: bool = False, mirror_z: bool = False,
                     turn_other: bool = False, turn_back: bool = False) -> str:
        """A minimap in the DO radar of this map (minimap.py): the picture of the map from above (texs/<map>-radar.tex
        and the ring vtoy_radar_aro.tex), a copy of the game's mp_Radar.dll that draws it (mp_Radar_<map>.dll) and the
        map's copy of its mode DLL loading that radar.  ``zoom``: cm from the centre of the radar to its edge.
        ``turn_other`` / ``turn_back`` / ``mirror_*``: if in the game the map turns the wrong way or shows mirrored."""
        import math
        import shutil
        from .. import minimap
        from ..tex import Texture
        if self.game_mode() != "DO":
            raise ValueError("the minimap goes in the radar of the DO mode (destroy the target): this map is not DO")
        zoom = float(min(max(zoom, 800.0), 20000.0))
        name = str(self.scene.main_module_name).rstrip("\0")
        src = getattr(self, "custom_dlls", {}).get(name.lower()) or self.find_game_dll(name)
        if not src or not os.path.isfile(src):
            raise ValueError(f"the mode DLL ({name}) was not found: pick it in the game folder")
        if minimap.radar_import(open(src, "rb").read()) is None:
            raise ValueError(f"{name} has no radar (it does not load mp_Radar.dll)")
        rsrc = self.find_game_dll("mp_Radar.dll")
        if not rsrc or not os.path.isfile(rsrc):
            raise ValueError("the game's mp_Radar.dll was not found (in the game folder)")
        stem = self.map_stem()
        rgba, x0, z1, span = self.minimap_picture(zoom, mirror_x, mirror_z)
        tdir = os.path.join(self.fs.root, "texs")
        os.makedirs(tdir, exist_ok=True)
        tex = minimap.texture_name(stem)
        Texture.from_rgba(rgba, mipmaps=True).save(os.path.join(tdir, tex))
        ring = os.path.join(tdir, minimap.RING_TEX)
        if not os.path.exists(ring):
            Texture.from_rgba(minimap.ring_rgba(256), mipmaps=True).save(ring)
        self.fs.rescan()
        self.fs._tex.clear()
        out_dir = self.export_dir()
        os.makedirs(out_dir, exist_ok=True)
        rname = minimap.radar_name(stem)
        rdst = os.path.join(out_dir, rname)
        minimap.make_radar_dll(rsrc, rdst, tex, x0, z1, span, zoom, rot_sign=-1.0 if turn_other else 1.0,
                               rot_add=math.pi if turn_back else 0.0)
        base = os.path.splitext(name)[0]
        if base.lower().endswith("_" + stem.lower()):
            dname = name
        else:
            dname = f"{base}_{stem}.dll"
        ddst = os.path.join(out_dir, dname)
        if os.path.abspath(ddst).lower() == os.path.abspath(src).lower() and src == self.find_game_dll(name) and \
                not getattr(self, "custom_dlls", {}).get(name.lower()):
            raise ValueError("the copy would be written over the game's DLL")
        tmp = ddst + ".tmp"
        shutil.copyfile(src, tmp)
        try:
            minimap.retarget_radar(tmp, tmp, rname)
            os.replace(tmp, ddst)
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)
        self.custom_dlls = dict(getattr(self, "custom_dlls", {}), **{rname.lower(): rdst, dname.lower(): ddst})
        if dname != name:
            self.set_mode_dll(ddst)
        self.dirty_scene = True
        return (f"minimap: {tex} ({rgba.shape[1]} px, {span / 100:.0f} m across), {rname}, {dname} loads it; "
                f"{zoom / 100:.0f} m to the edge of the radar - save the scene and export the map (the zip carries "
                f"them; server and players need the DLLs)")

    def remove_minimap(self) -> str:
        """The map's mode DLL loads the game's radar again (its copy stays, without the minimap)."""
        from .. import minimap
        st = self.minimap_status()
        if not st["radar"] or st["radar"].lower() == "mp_radar.dll":
            return "this map has no minimap"
        p = getattr(self, "custom_dlls", {}).get(st["mode_dll"].lower())
        if not p or not os.path.isfile(p):
            raise ValueError("the map's mode DLL was not found")
        minimap.retarget_radar(p, p, "mp_Radar.dll")
        return f"{st['mode_dll']} loads the game's radar again - export the map"

    # ================================================================================== textures of holes
    def remember_hole_textures(self, names, source: str = "") -> None:
        """Keep these textures (most recent first) for the holes of every map, with a copy of each .tex."""
        from .. import settings
        cur = [d for d in (settings.get(HOLE_TEX_KEY, []) or []) if isinstance(d, dict) and d.get("tex")]
        uniq = {}
        for n in names:
            n = _tex_name(n)
            if n:
                uniq.setdefault(n.lower(), n)
        names = list(uniq.values())
        if not names:
            return
        keep = {d["tex"].lower(): d for d in cur}
        out = []
        for n in names:
            d = dict(keep.get(n.lower(), {}))
            d["tex"] = n
            if source:
                d["from"] = source
            self._cache_hole_texture(n)
            out.append(d)
        out += [d for d in cur if d["tex"].lower() not in {n.lower() for n in names}]
        settings.set(HOLE_TEX_KEY, out[:HOLE_TEX_MAX])

    def _cache_hole_texture(self, name: str) -> None:
        try:
            p = self.fs.find(f"texs/{os.path.splitext(name)[0]}.tex")
            if not p:
                return
            d = hole_tex_dir()
            dst = os.path.join(d, os.path.basename(p))
            if not os.path.exists(dst) or os.path.getsize(dst) != os.path.getsize(p):
                os.makedirs(d, exist_ok=True)
                shutil.copy2(p, dst)
        except OSError:
            pass

    def hole_texture_suggestions(self) -> List[dict]:
        """Textures for the sides of a hole: those of this map's holes first, then the remembered ones.
        [{'tex', 'from' (the map it came from), 'here' (this map's), 'ok' (the game has it or a copy is kept)}]"""
        from .. import settings
        out, seen = [], set()
        mine = getattr(self, "_fh_scene", None) == self.scene_name
        for h in (getattr(self, "floor_holes", None) or []) if mine else []:
            for name, _a in h["textures"][:2]:
                n = _tex_name(name)
                if n and n.lower() not in seen:
                    seen.add(n.lower())
                    out.append({"tex": n, "from": os.path.splitext(self.scene_name or "")[0], "here": True})
        for d in settings.get(HOLE_TEX_KEY, []) or []:
            if not isinstance(d, dict) or not d.get("tex"):
                continue
            n = _tex_name(d["tex"])
            if n.lower() in seen:
                continue
            seen.add(n.lower())
            out.append({"tex": n, "from": str(d.get("from", "")), "here": False})
        for d in out:
            d["ok"] = self.fs.texture(d["tex"]) is not None or os.path.exists(os.path.join(hole_tex_dir(), d["tex"]))
        return out

    def ensure_hole_texture(self, name: str) -> str:
        """``name`` usable in this map: if the game has not got it, the kept copy goes into texs/.  -> the name."""
        n = _tex_name(name)
        if not n or self.fs.texture(n) is not None:
            return n
        src = os.path.join(hole_tex_dir(), n)
        if os.path.exists(src):
            dst = os.path.join(self.fs.root, "texs", n)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            if not os.path.exists(dst):
                shutil.copy2(src, dst)
            self.fs.rescan()
            self.fs._tex.clear()
        return n

    def cut_hole(self, point, normal, shape: str = "rect", w: float = 120.0, h: float = 210.0, mode: str = "through",
                 depth: float = 40.0, ragged: float = 0.0, seed: int = 1, angle: float = 0.0, texture: str = "",
                 tile: float = 128.0, collision: bool = True) -> str:
        """As before, and: 'fall' mode (a hole in a floor a player falls through and dies: its shaft is lined ``depth``
        down, and far under it lies the deadly floor); the texture given is remembered for the holes of every map."""
        tex = _tex_name(texture)
        if tex:
            tex = self.ensure_hole_texture(tex)
        if mode != "fall":
            msg = super().cut_hole(point, normal, shape, w, h, mode, depth, ragged, seed, angle, tex, tile, collision)
        else:
            msg = self._cut_fall_hole(point, normal, shape, w, h, depth, ragged, seed, angle, tex, tile, collision)
        if tex:
            self.remember_hole_textures([tex], os.path.splitext(self.scene_name or "")[0])
        return msg

    def _cut_fall_hole(self, point, normal, shape, w, h, depth, ragged, seed, angle, tex, tile, collision) -> str:
        from .. import bspimport, crop, hmcopy, holecut, meshbox, regioncopy, solids
        n = np.asarray(normal, np.float64)
        n = n / max(np.linalg.norm(n), 1e-12)
        if n[1] < 0.7:
            raise ValueError("a hole to fall into goes in a floor: look down at one")
        p = np.asarray(point, np.float64)
        pts = self.hole_outline(shape, w, h, ragged, seed, angle)
        back = self.wall_thickness(p, n)
        hole = holecut.Hole(p, n, pts, back)
        self.push_undo(True, "cut a hole to fall into")
        res = holecut.cut_meshes(self.opt, hole)
        if not res["meshes"]:
            self.undo_discard_last() if hasattr(self, "undo_discard_last") else None
            raise ValueError("nothing to cut there: look at a floor of the map (its own meshes, not a prop)")
        depth = max(2.0, float(depth))
        lining = holecut.side_faces(hole, 0.0, depth, bottom=False)
        if not tex:
            mesh0 = self.opt.meshes[res["meshes"][0]]
            try:
                tex = _tex_name(mesh0.materials[mesh0.lods[0].parts[0].submeshes[0].material_index].diffuse)
            except Exception:
                tex = "tablones.tex"
        if self.fs.texture(tex) is None:
            tex = "tablones.tex"
        me = solids.mesh_from_faces(self.opt, lining, tex, float(tile))
        crop.add_mesh(self.opt, me)
        bottom = [(hole.to3(pts, -depth - 1.0)[::-1], n.copy())]       # black: the sky does not show at its bottom
        crop.add_mesh(self.opt, solids.mesh_from_faces(self.opt, bottom, self.black_texture(), 128.0))
        drop = float(bspimport.KILL_DROP)
        nf = nb_new = nb_drop = 0
        if collision and not self.opt.old_format:
            hm = self.heightmap_edit()
            faces = hmcopy.unique_faces(hm)
            ky = float(p[1]) - drop

            def pick(f):
                fx, fy, fz = (float(v) for v in f.normal)
                if fy < 0.5:
                    return False
                y = -(float(f.distance) + fx * p[0] + fz * p[2]) / fy
                return ky + 50.0 <= y <= p[1] + 30.0
            faces, nf = holecut.cut_hm_faces(faces, hole, hmcopy.make_face, select=pick)
            for q, nn in lining:
                try:
                    faces.append(hmcopy.make_face(q, nn))
                except ValueError:
                    pass
            ring = hole.to3(pts, 0.0)
            lo, hi = ring[:, [0, 2]].min(0) - 60.0, ring[:, [0, 2]].max(0) + 60.0
            faces.append(hmcopy.floor_quad(lo[0], hi[0], lo[1], hi[1], ky))
            b = list(hmcopy.box(hm.root))
            for f in faces:
                x0, z0, x1, z1 = hmcopy.face_bounds(f)
                b = [min(b[0], x0 - 1), min(b[1], z0 - 1), max(b[2], x1 + 1), max(b[3], z1 + 1)]
            hm.root = hmcopy.build_tree(faces, tuple(b), max(hmcopy.tree_depth(hm.root), 1))
            new, gone = holecut.split_boxes(meshbox.map_boxes(self.opt), hole, drop - 80.0)
            if gone:
                crop.remove_collision_indices(self.opt, gone)
            if new:
                regioncopy.add_boxes(self.opt, new)
            nb_new, nb_drop = len(new), len(gone)
        self.dirty_map = self.needs_rebake = True
        self._walk_key = self._ff_key = None
        try:
            self._changed_geometry()
        except Exception:
            pass
        return (f"hole to fall into: {res['triangles']} triangles cut in {len(res['meshes'])} meshes, its shaft "
                f"{depth:.0f} cm lined ({tex})"
                + (f", {nf} floor faces cut, {nb_drop} boxes split into {nb_new}, a deadly floor {drop / 100:.0f} m "
                   f"under it" if collision else "") + " - save the map")
