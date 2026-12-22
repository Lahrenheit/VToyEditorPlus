"""Batch 32 (1.0.40+): aliases (your own names for meshes, props, lights, decals and modules), hide all / show all by kind,
turning start points left / right in steps and straightening them.  Mixin of ``EditorState``."""
from __future__ import annotations

import math
import os
from typing import Dict, List, Optional, Tuple

import numpy as np

from .state_ext import undoable

KINDS = ("module", "mesh", "prop", "light", "decal")


def _tr(text: str) -> str:
    try:
        from ..language import tr
        return tr(text)
    except Exception:
        return text


class PlusOps7:
    # ---------------------------------------------------------------------------------- aliases
    # An alias is only for the editor (the game files have no place for it): kept per map in vtoy_editor.json
    # ("aliases": {map: {object key: alias}}).  While the map is open it follows the object itself, so it stays when the
    # object is moved; the keys are written again when the map is saved.
    def _alias_map(self) -> dict:
        if getattr(self, "_aliases", None) is None:
            self.load_aliases()
        return self._aliases

    def load_aliases(self) -> None:
        from .. import settings
        self._aliases = {}
        if self.scene is None:
            return
        try:
            stored = {str(k).lower(): str(v) for k, v in
                      ((settings.get("aliases") or {}).get(self.map_stem().lower(), {}) or {}).items()}
        except Exception:
            stored = {}
        if not stored:
            return
        for kind, obj in self._hideable():
            k = self.obj_key(kind, obj)
            if k and k.lower() in stored:
                self._aliases[id(obj)] = (obj, kind, stored[k.lower()])

    def persist_aliases(self) -> int:
        """Write the aliases of this map (with the objects' keys as they are now).  Returns how many."""
        from .. import settings
        if self.scene is None:
            return 0
        self._forget_lock_keys()
        live = {}
        alive = {id(o) for _k, o in self._hideable()}
        for oid, (obj, kind, text) in list(self._alias_map().items()):
            if oid not in alive:
                continue
            k = self.obj_key(kind, obj)
            if k and text:
                live[k.lower()] = text
        d = dict(settings.get("aliases") or {})
        if live:
            d[self.map_stem().lower()] = live
        else:
            d.pop(self.map_stem().lower(), None)
        settings.set("aliases", d)
        return len(live)

    def alias(self, obj) -> str:
        e = self._alias_map().get(id(obj))
        return e[2] if e is not None and e[0] is obj else ""

    def set_alias(self, obj, kind: str, text: str) -> None:
        text = str(text or "").strip()[:80]
        if text:
            self._alias_map()[id(obj)] = (obj, kind, text)
        else:
            self._alias_map().pop(id(obj), None)
        self.persist_aliases()

    def find_alias(self, query: str) -> List[Tuple[str, object, str]]:
        """(kind, object, alias) whose alias contains every word of ``query`` (all of them for an empty query)."""
        words = [w for w in str(query or "").lower().split() if w]
        out = []
        alive = {id(o) for _k, o in self._hideable()}
        for oid, (obj, kind, text) in self._alias_map().items():
            if oid in alive and all(w in text.lower() for w in words):
                out.append((kind, obj, text))
        out.sort(key=lambda t: t[2].lower())
        return out

    def label_with_alias(self, obj, label: str) -> str:
        a = self.alias(obj)
        return f"[{a}] {label}" if a else label

    # ---------------------------------------------------------------------------------- hide all / show all
    def hide_all(self, kind: Optional[str] = None) -> str:
        """Hide every object of ``kind`` (None = meshes, props and modules - the lights and decals stay: they light the
        view).  Shift+H / Show all brings them back."""
        kinds = (kind,) if kind else ("mesh", "prop", "module")
        n = 0
        for k, obj in self._hideable():
            if k in kinds:
                key = self.obj_key(k, obj)
                if key and key not in self._hidden():
                    self._hidden().add(key)
                    n += 1
        if self.selection is not None and self.selection.kind in kinds:
            self.selection = None
        self.multi = [s for s in (getattr(self, "multi", None) or []) if s.kind not in kinds]
        self._save_hidden()
        self.needs_rebake = True
        return f"{n} objects hidden (still in the map) - Show all / Shift+H brings them back"

    def show_all_of(self, kind: str) -> str:
        """Show again the hidden objects of one kind only."""
        n = 0
        for k, obj in self._hideable():
            if k == kind:
                key = self.obj_key(k, obj)
                if key in self._hidden():
                    self._hidden().discard(key)
                    n += 1
        self._save_hidden()
        self.needs_rebake = True
        return f"{n} hidden objects shown again"

    # ---------------------------------------------------------------------------------- turning start points
    def turn_selection(self, step_deg: float = 45.0, right: bool = True) -> str:
        """Turn the selection (a start point: its view; another object: about the vertical) one step left or right.
        A start point ends on a multiple of the step (straight, not a little crooked)."""
        sel = self.selection
        if sel is None:
            return "nothing selected"
        if self.blocked_by_lock(sel):
            return "locked"
        step = abs(float(step_deg)) or 45.0
        p = getattr(sel.ref, "parsed", None) if sel.kind == "module" else None
        if p is not None and hasattr(p, "angle"):
            self.push_undo(False, "turn start point")
            a = math.degrees(float(p.angle))
            snapped = round(a / step) * step
            if abs(snapped - a) > 1e-3:                    # crooked: the first press straightens it towards that side
                new = math.floor(a / step) * step + (step if right else 0.0)
            else:
                new = snapped + (step if right else -step)
            p.angle = float(math.radians(new % 360.0))
            self.dirty_scene = self.needs_rebake = True
            return f"{str(sel.ref.object_name).rstrip(chr(0))}: {new % 360.0:.0f} degrees"
        if not self.can_rotate(sel) and sel.kind != "mesh":
            return "this object cannot be turned"
        self.rotate_any(sel, [0.0, -step if right else step, 0.0])
        return f"turned {step:.0f} degrees {'right' if right else 'left'}"

    def start_points(self):
        return [r for r in self.scene.modules if r.parsed is not None and r.clean_name.lower() == "mp_cstartpoint"]

    def straighten_start_points(self, step_deg: float = 90.0) -> str:
        """Every start point looks along a multiple of ``step_deg`` (90: along the map's axes, no diagonals)."""
        step = abs(float(step_deg)) or 90.0
        self.push_undo(False, "straighten start points")
        n = 0
        for r in self.start_points():
            if self.is_locked(r):
                continue
            a = math.degrees(float(r.parsed.angle))
            new = (round(a / step) * step) % 360.0
            if abs(((new - a + 180.0) % 360.0) - 180.0) > 1e-3:
                r.parsed.angle = float(math.radians(new))
                n += 1
        if n:
            self.dirty_scene = self.needs_rebake = True
        return f"{n} start points straightened (multiples of {step:.0f} degrees)"


# ---------------------------------------------------------------------------------------------- textures
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".bmp", ".tga", ".dds", ".tex", ".gif", ".webp", ".vtf")


def _base(n) -> str:
    import os
    return os.path.splitext(os.path.basename(str(n).rstrip("\0").replace("\\", "/")))[0]


def read_image_rgba(path: str) -> np.ndarray:
    """Any picture the editor reads (PNG / JPG / BMP / TGA / GIF / WEBP, DDS DXT1 / DXT5, the game's .tex) as RGBA uint8."""
    import os
    from PIL import Image
    from ..tex import Texture
    ext = os.path.splitext(path)[1].lower()
    if ext == ".tex":
        try:
            return np.ascontiguousarray(Texture.load(path).decode())
        except Exception:
            from ..tex import Texture1
            return np.ascontiguousarray(Texture1.load(path).decode())
    if ext == ".vtf":                                    # Source engine texture (CS: Source, Garry's Mod)
        from ..vtf import load_rgba
        return np.ascontiguousarray(load_rgba(path))
    if ext == ".dds":
        try:
            return np.ascontiguousarray(Texture.from_dds(path).decode())
        except ValueError:
            pass                                          # other DDS kinds: Pillow reads some of them
    with Image.open(path) as im:
        return np.array(im.convert("RGBA"), np.uint8)


def pow2_size(w: int, h: int, limit: int = 2048) -> tuple:
    """The nearest power-of-two size (4 ... ``limit``) - the sizes every old card draws."""
    def one(v):
        v = max(4, min(int(v), limit))
        lo = 1 << (v.bit_length() - 1)
        hi = lo * 2
        return lo if (v - lo) <= (hi - v) or hi > limit else hi
    return one(w), one(h)


def convert_image(src: str, dst_folder: str, to: str = "tex", dxt: str = "auto", mipmaps: bool = True,
                  pow2: bool = False) -> str:
    """One picture to another format: .tex (the game's), .dds (DXT1 / DXT5), .png, .jpg, .bmp, .tga.  ``dxt``: auto (DXT5 when
    the picture has transparency), dxt1, dxt5.  ``pow2``: resized to a power-of-two size (what old cards draw)."""
    import os
    from PIL import Image
    from ..tex import DXT1, DXT5, Texture
    to = to.lower().lstrip(".")
    rgba = read_image_rgba(src)
    h, w = rgba.shape[:2]
    if to in ("tex", "dds"):
        nw, nh = pow2_size(w, h) if pow2 else (max(4, (w + 3) // 4 * 4), max(4, (h + 3) // 4 * 4))
        if (nw, nh) != (w, h):
            rgba = np.array(Image.fromarray(rgba, "RGBA").resize((nw, nh), Image.LANCZOS), np.uint8)
    elif pow2:
        nw, nh = pow2_size(w, h)
        if (nw, nh) != (w, h):
            rgba = np.array(Image.fromarray(rgba, "RGBA").resize((nw, nh), Image.LANCZOS), np.uint8)
    os.makedirs(dst_folder, exist_ok=True)
    out = os.path.join(dst_folder, _base(src) + "." + to)
    if to in ("tex", "dds"):
        fmt = None if dxt == "auto" else (DXT5 if dxt == "dxt5" else DXT1)
        t = Texture.from_rgba(rgba, fmt, mipmaps=mipmaps)
        t.save(out) if to == "tex" else t.save_dds(out)
    else:
        im = Image.fromarray(rgba, "RGBA")
        if to in ("jpg", "jpeg", "bmp"):
            im = im.convert("RGB")
        im.save(out)
    return out


class TextureOps7:
    def export_all_textures(self, folder: str, fmt: str = "png") -> str:
        """Every texture the map uses (its meshes, props, models and decals) to ``folder`` as PNG (or dds / tex)."""
        import os
        if not folder:
            raise ValueError("choose a folder")
        n, bad = 0, []
        for name in self.scene_textures():
            try:
                self.extract_texture(name, folder, fmt)
                n += 1
            except Exception:
                bad.append(_base(name))
        msg = f"{n} textures written to {folder}"
        if bad:
            msg += f" ({len(bad)} not found: {', '.join(bad[:5])})"
        return msg

    def textures_in_folder(self, folder: str) -> List[Tuple[str, str]]:
        """(picture file, map texture it replaces) for the pictures of ``folder`` named like a texture of this map (the
        name without extension; <map>__name matches name too)."""
        import os
        have = {}
        pre = self.map_stem().lower() + "__"
        for t in self.scene_textures():
            b = _base(t).lower()
            have.setdefault(b, t)
            if b.startswith(pre):
                have.setdefault(b[len(pre):], t)
        out = []
        for f in sorted(os.listdir(folder)):
            p = os.path.join(folder, f)
            if os.path.isfile(p) and os.path.splitext(f)[1].lower() in IMAGE_EXTS:
                b = _base(f).lower()
                if b in have:
                    out.append((p, have[b]))
        return out

    def import_textures_folder(self, folder: str, all_maps: bool = False, keep_size: bool = False,
                               pow2: bool = True) -> str:
        """Every picture of ``folder`` named like a texture of this map replaces it (converted to the game's .tex, in the same
        DXT format as the original).  ``all_maps``: the original .tex files are overwritten (kept once as .tex.bak), every
        map sees the new picture; otherwise this map gets its own <map>__<texture>.tex and the rest stay as they were.
        ``keep_size`` off: the picture keeps its own size (HD textures), rounded to a power of two with ``pow2``."""
        import os
        import tempfile
        from PIL import Image
        pairs = self.textures_in_folder(folder)
        if not pairs:
            raise ValueError("no picture in that folder is named like a texture of this map")
        if not all_maps:
            self.push_undo(True, "import textures")
        old_off = getattr(self, "_undo_off", False)
        self._undo_off = True                              # the whole folder is one undo step
        done, bad = 0, []
        try:
            with tempfile.TemporaryDirectory() as tmp:
                for pic, tex in pairs:
                    try:
                        rgba = read_image_rgba(pic)
                        if not keep_size and pow2:
                            w, h = pow2_size(rgba.shape[1], rgba.shape[0])
                            if (w, h) != (rgba.shape[1], rgba.shape[0]):
                                rgba = np.array(Image.fromarray(rgba, "RGBA").resize((w, h), Image.LANCZOS), np.uint8)
                        png = os.path.join(tmp, _base(tex) + ".png")
                        Image.fromarray(rgba, "RGBA").save(png)
                        if all_maps:
                            self.replace_texture_from_image(tex, png, keep_size)
                        else:
                            self.replace_texture_for_map(tex, png, keep_size)
                        done += 1
                    except Exception as e:
                        bad.append(f"{_base(pic)} ({e})")
        finally:
            self._undo_off = old_off
        self.fs.rescan(); self.fs._tex.clear()
        self.needs_rebake = True
        msg = f"{done} textures replaced ({'every map' if all_maps else 'only this map'})"
        if bad:
            msg += f"; not done: {'; '.join(bad[:4])}"
        return msg

    # ---------------------------------------------------------------------------------- how often a texture repeats
    def _tex_subs(self, tex: str, mesh=None):
        """(mesh, submesh) of the map whose material shows ``tex`` (only ``mesh`` when given)."""
        key = _base(tex).lower()
        for me in ([mesh] if mesh is not None else (self.opt.meshes if self.opt else [])):
            for lod in me.lods:
                for part in lod.parts:
                    for sm in part.submeshes:
                        if sm.vertices is None or sm.indices is None or not len(sm.indices):
                            continue
                        if 0 <= sm.material_index < len(me.materials):
                            mat = me.materials[sm.material_index]
                            if mat.textures and _base(mat.textures[0]).lower() == key:
                                yield me, sm

    @staticmethod
    def _repeat_of(sm) -> Optional[float]:
        """World units (cm) for one repetition of the picture on this submesh (median over its triangles)."""
        P = sm.vertices["pos"].astype(np.float64)
        U = sm.vertices["uv"].astype(np.float64)
        I = np.asarray(sm.indices, np.int64).reshape(-1, 3)
        e_w = np.linalg.norm(P[I[:, 1]] - P[I[:, 0]], axis=1)
        e_u = np.linalg.norm(U[I[:, 1]] - U[I[:, 0]], axis=1)
        ok = (e_u > 1e-6) & (e_w > 1e-3)
        if not ok.any():
            return None
        return float(np.median(e_w[ok] / e_u[ok]))

    def texture_repeat(self, tex: str, mesh=None) -> Optional[float]:
        """How many cm one repetition of ``tex`` covers on the map now (None: not on the map's meshes)."""
        vals = [r for _me, sm in self._tex_subs(tex, mesh) for r in [self._repeat_of(sm)] if r]
        return float(np.median(vals)) if vals else None

    def set_texture_repeat(self, tex: str, every: float, mesh=None) -> str:
        """The picture ``tex`` repeats every ``every`` cm (128, 256 ...) on every mesh of the map that shows it (or only on
        ``mesh``): its texture coordinates are scaled, the geometry does not move."""
        every = float(every)
        if every <= 0:
            raise ValueError("the repeat must be more than 0")
        subs = list(self._tex_subs(tex, mesh))
        if not subs:
            raise ValueError(f"{_base(tex)} is not on the map's meshes (a model's texture repeats as its model says)")
        self.push_undo(True, "texture repeat")
        n = 0
        for _me, sm in subs:
            r = self._repeat_of(sm)
            if not r:
                continue
            k = r / every
            uv = sm.vertices["uv"].astype(np.float64)
            c = np.floor(uv.min(0))                        # scaled about a whole number: the picture does not slide
            sm.vertices["uv"] = ((uv - c) * k + c).astype(np.float32)
            n += 1
        self.dirty_map = self.needs_rebake = True
        return f"{_base(tex)}: repeats every {every:.0f} cm ({n} pieces)"

    # ---------------------------------------------------------------------------------- a picture on a wall (graffiti, a poster)
    def add_image_on_wall(self, point, normal, image: str, width: float = 200.0, height: Optional[float] = None,
                          gap: float = 1.0, roll: float = 0.0) -> str:
        """A picture (PNG / JPG / DDS / .tex ...) as a flat mesh on the wall at ``point`` (engine coordinates), facing out
        along ``normal``, ``width`` cm wide (the height keeps the picture's shape unless given), ``gap`` cm off the wall.
        Transparent parts stay transparent (DXT5).  The picture becomes this map's texture <map>__img_<name>.tex.
        No collision: it is paint on the wall."""
        import os
        from PIL import Image
        from .. import crop as cropmod, solids
        from ..tex import Texture
        rgba = read_image_rgba(image)
        ih, iw = rgba.shape[:2]
        w2, h2 = pow2_size(iw, ih, 1024)
        if (w2, h2) != (iw, ih):
            rgba = np.array(Image.fromarray(rgba, "RGBA").resize((w2, h2), Image.LANCZOS), np.uint8)
        name = self.local_texture_name("img_" + _base(image).replace(" ", "_"))
        dst = os.path.join(self.fs.root, "texs", name + ".tex")
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        Texture.from_rgba(rgba, None, mipmaps=True).save(dst)
        self.fs.rescan(); self.fs._tex.clear()
        n = np.asarray(normal, np.float64)
        n = n / max(np.linalg.norm(n), 1e-9)
        up0 = np.array([0.0, 1.0, 0.0]) if abs(n[1]) < 0.9 else np.array([0.0, 0.0, 1.0])
        right = np.cross(up0, n)
        right /= max(np.linalg.norm(right), 1e-9)
        up = np.cross(n, right)
        if roll:
            c, s = np.cos(np.radians(roll)), np.sin(np.radians(roll))
            right, up = right * c + up * s, -right * s + up * c
        w = float(width)
        h = float(height) if height else w * ih / max(iw, 1)
        c = np.asarray(point, np.float64) + n * float(gap)
        hw, hh = right * w / 2, up * h / 2
        pts = [c - hw - hh, c + hw - hh, c + hw + hh, c - hw + hh]
        uvs = [(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)]
        self.push_undo(True, "picture on the wall")
        me = solids.mesh_from_faces(self.opt, [(pts, n, uvs)], name + ".tex")
        me.materials[0].two_sided = False
        cropmod.add_mesh(self.opt, me)
        self.dirty_map = self.needs_rebake = True
        from .state import Selection
        self.selection = Selection("mesh", me, name)
        return f"picture {name}.tex on the wall ({w:.0f} x {h:.0f} cm)"


    # ------------------------------------------------------------------------- automatic light (lightmaps)
    def auto_light_bake(self, settings=None, progress=None):
        """Compute the light of the open map (sun shadows, lamps): a Bake, the map not touched yet (thread safe)."""
        from .. import autolight
        if self.opt is None:
            raise ValueError("open a map first")
        s = settings or autolight.LightSettings()
        occ = None
        if s.shadows and getattr(s, "models", True):
            T = self.model_occluders()
            if len(T):
                occ = np.concatenate([autolight.occluders(self.opt), T])
        return autolight.bake(self.opt, s, progress, occ=occ)

    # the objects of the scene whose model stays where it is (moving ones - a train on its .KEY, a flag, a weapon that
    # is taken, a physics object - would leave a shadow where they are not)
    STILL_KINDS = ("rendernfo", "mp_ccar", "mp_door", "mp_coxe", "mp_moto", "mp_personaje")

    def model_occluders(self) -> np.ndarray:
        """The triangles of the scene's still .nfo objects (map space), for the shadows of the automatic light."""
        out = []
        for r in self.scene.modules if self.scene is not None else []:
            p = r.parsed
            if p is None or not hasattr(p, "model_name") or r.clean_name.lower() not in self.STILL_KINDS:
                continue
            if b".key" in bytes(getattr(p, "tail", b"") or b"").lower():
                continue
            try:
                t = np.asarray(self.model_triangles(r), np.float64).reshape(-1, 3, 3)
            except Exception:
                continue
            if len(t):
                out.append(t)
        return np.concatenate(out) if out else np.zeros((0, 3, 3))

    def auto_light_apply(self, bake) -> str:
        """Give the map the light of ``bake`` (one undo step).  Meshes lit before (automatic or CS light) get the new
        light; meshes with the game's own glow / gradient textures stay as they are."""
        from .. import autolight
        if not bake.pages:
            return "nothing to light (every mesh has a second texture of its own, or the map has no meshes)"
        self.push_undo(True, "automatic light")
        r = autolight.apply_bake(self.opt, bake, self._lightmap_writer(), self.map_stem() or "map")
        self.dirty_map = self.needs_rebake = True
        i = bake.info
        msg = (f"automatic light: {r['meshes']} meshes, {r['pages']} light pages ({', '.join(r['textures'])}), "
               f"texel {i.get('texel')} cm, {i.get('lamps', 0)} lamps, {i.get('shadowed', 0) * 100:.0f}% in shadow"
               " - save the map")
        self.log(msg)
        return msg

    # ------------------------------------------------------------------------- automatic artificial light (lights)
    def _sky_rgba(self):
        name = str(getattr(self.scene, "sky_texture", "") or "").rstrip("\0")
        t = self.fs.texture(name) if name else None
        return None if t is None else t.decode()

    def _tex_avg(self, name: str):
        t = self.fs.texture(name)
        if t is None:
            raise KeyError(name)
        img = t.decode(min(2, max(0, t.mip_count - 1)) if getattr(t, "has_mips", False) else 0)
        a = img[..., 3] > 40
        return img[..., :3][a].mean(0) if a.any() else img[..., :3].reshape(-1, 3).mean(0)

    def auto_artificial_light(self, spots: bool = False, replace_sun: bool = True, keep_lamps: bool = True) -> str:
        """Lights for the map from its sky (day / night, where the sun or moon is, its colours) and its lamps (glow
        decals, lamp / neon meshes): a key directional light, a fill, a light from above, an ambient light, a point
        (or spot) light per lamp; the players' shadow follows the key light.  One undo step."""
        from .. import autolight
        from ..opt import LightType
        if self.opt is None:
            raise ValueError("open a map first")
        r = autolight.suggest_lights(self.opt, self._sky_rgba(), self._tex_avg, spots=spots, keep_lamps=keep_lamps)
        self.push_undo(True, "artificial light")
        if replace_sun:
            self.opt.lights = [l for l in self.opt.lights if int(l.type) not in (int(LightType.DIRECTIONAL), int(LightType.AMBIENT))]
        if not keep_lamps:
            self.opt.lights = [l for l in self.opt.lights if int(l.type) not in (int(LightType.POINT), int(LightType.SPOT))]
        new = r["lights"] if replace_sun else [l for l in r["lights"] if int(l.type) not in (2, 3)]
        self.opt.lights += new
        self.scene.shadow_light_direction = tuple(float(x) for x in r["shadow"])
        self.dirty_map = self.dirty_scene = self.needs_rebake = True
        msg = "automatic artificial light: " + r["report"] + " - the players' shadow follows the sun; save the map"
        self.log(msg)
        return msg

    SHADOW_MODES = ("map", "sky", "down", "off")

    def set_player_shadow(self, how: str) -> str:
        """The players' shadow (the scene's shadow direction): 'map' = the way the map's main directional light shines,
        'sky' = from the sun / moon of the sky picture, 'down' = noon, 'off' = no shadow (as several shipped maps), or
        the name of a scene whose shadow is copied."""
        from .. import autolight
        if self.scene is None:
            raise ValueError("open a scene first")
        if how == "map":
            t = autolight.map_sun(self.opt) if self.opt is not None else None
            if t is None:
                raise ValueError("this map has no directional light shining down: use the sky or 'straight down'")
            v = -t
        elif how == "sky":
            rgba = self._sky_rgba()
            if rgba is None:
                raise ValueError("the scene has no sky picture")
            v = -autolight.sky_analysis(rgba)["toward_sun"]
        elif how == "down":
            v = np.array([-0.12, -0.99, -0.11])
        elif how == "off":
            v = np.zeros(3)
        else:
            other = self.fs.scene(how)
            v = np.asarray(other.shadow_light_direction, np.float64)
        self.push_undo(False, "players' shadow", env=True)
        self.scene.shadow_light_direction = tuple(float(x) for x in np.round(v, 4))
        self.dirty_scene = True
        return f"players' shadow: {np.round(v, 2).tolist()}"

    def player_shadow_state(self) -> str:
        v = np.asarray(getattr(self.scene, "shadow_light_direction", (0, 0, 0)), np.float64)
        n = np.linalg.norm(v)
        if n < 1e-6:
            return "off"
        if v[1] / n > -0.2:
            return "weak"                         # light not coming from above: no shadow on the floor
        return "on"

    def auto_light(self, settings=None, progress=None) -> str:
        return self.auto_light_apply(self.auto_light_bake(settings, progress))

    def lit_mesh_count(self) -> int:
        from .. import lightmap
        return lightmap.lit_meshes(self.opt) if self.opt is not None else 0

    def remove_light_pages(self) -> str:
        from .. import lightmap
        if self.opt is None or not lightmap.lit_meshes(self.opt):
            return "this map has no light pages"
        self.push_undo(True, "light off")
        n = lightmap.strip(self.opt)
        self.dirty_map = self.needs_rebake = True
        return f"the light taken off {n} meshes - save the map (the light textures stay in texs/, unused)"


# ---------------------------------------------------------------------------------------------- scenes, install, export
FILTER_CODES = ("DO", "DM", "DMT", "B", "CA", "CONT")


class SceneOps7:
    # ---------------------------------------------------------------------------------- scene list by mode
    def map_mode_codes(self) -> dict:
        """{.opt file: {mode codes}}: the modes of the scenes that use each map; a map no scene uses goes by its name
        (mp_do_x.opt -> DO)."""
        import os
        codes = self.scene_mode_codes()
        cache = self.__dict__.setdefault("_mapof_cache", {})
        out = {}
        for name in self.scene_names():
            p = self.fs.find("scns/" + name) or ""
            try:
                key = (p, os.path.getmtime(p)) if p else (name, 0)
            except OSError:
                key = (p, 0)
            hit = cache.get(name)
            if hit is None or hit[0] != key:
                try:
                    mp = str(self.fs.scene(name).map_name).rstrip("\0").replace("\\", "/").split("/")[-1].lower()
                except Exception:
                    mp = ""
                cache[name] = hit = (key, mp)
            if hit[1] and codes.get(name):
                out.setdefault(hit[1], set()).add(codes[name])
        res = {}
        for m in self.map_names():
            got = out.get(m.lower())
            if not got:
                low = m.lower()
                got = {c for c, pre in (("DMT", "mp_dmt_"), ("DM", "mp_dm_"), ("DO", "mp_do_"), ("B", "mp_b_"), ("CA", "mp_ca_"),
                                       ("CONT", "mp_cont_"))
                       if low.startswith(pre)}
                if "DMT" in got:
                    got.discard("DM")
            res[m] = got
        return res

    def scene_mode_codes(self) -> dict:
        """{scene file: mode code (DO, DM, DMT, B, CA, CONT) or ''}: from the DLL the scene runs, else its name (mp_dmt_ ...).
        Read once per file (kept while the file does not change)."""
        import os
        from .. import gamemode
        cache = self.__dict__.setdefault("_mode_cache", {})
        out = {}
        for name in self.scene_names():
            p = self.fs.find("scns/" + name) or ""
            try:
                key = (p, os.path.getmtime(p)) if p else (name, 0)
            except OSError:
                key = (p, 0)
            hit = cache.get(name)
            if hit is not None and hit[0] == key:
                out[name] = hit[1]
                continue
            code = ""
            try:
                code = gamemode.mode_of(self.fs.scene(name)) or ""
            except Exception:
                code = ""
            if not code:
                low = name.lower()
                for c, (_l, _m, pre) in sorted(gamemode.MODES.items(), key=lambda kv: -len(kv[1][2])):
                    if low.startswith(pre):
                        code = c
                        break
            cache[name] = (key, code)
            out[name] = code
        return out

    def scenes_of_mode(self, code: str = "") -> list:
        """The scene files of one mode ('' = all)."""
        if not code:
            return list(self.scene_names())
        m = self.scene_mode_codes()
        return [n for n in self.scene_names() if m.get(n) == code]

    # ---------------------------------------------------------------------------------- the scenes.txt line of a map
    def scenes_txt_line(self, scene_file: str = "") -> str:
        """The line of scenes.txt for this map (MODE MENUNAME SCENE), e.g. 'DMTEAM DMT_PARQUE MP_DMT_PARQUE'."""
        import os
        from .state_plus5 import entry_for, list_text
        sc = scene_file or self.scene_name
        mode = self.scene_list_mode(sc) or "DM"
        e = entry_for(os.path.splitext(os.path.basename(sc))[0], mode)
        return list_text([e], "").strip()

    def install_scene_lines(self, zip_path: str) -> dict:
        """{scene file: scenes.txt line} that an exported zip brings (its manifest), {} for zips without them."""
        import json
        import zipfile
        try:
            with zipfile.ZipFile(zip_path) as z:
                man = json.loads(z.read("vtoy_manifest.json"))
        except Exception:
            return {}
        out = {}
        for line in man.get("scenes_txt", []) or []:
            parts = str(line).split()
            if len(parts) >= 3:
                out[parts[2].lower() + ".scn"] = " ".join(parts[:3])
        return out

    def scenes_txt_entries(self, scene_files) -> list:
        """scenes.txt lines (entries) for these scenes, grouped by mode (DM, team DM, capture, destroy; Carrera Armada with
        DM, Congelados with destroy), a blank line between modes; scenes whose mode is unknown are left out."""
        import os
        from .state_plus5 import entry_for, LIST_MODES
        by = {m: [] for m in LIST_MODES}
        for sc in scene_files:
            mode = self.scene_list_mode(sc)
            if mode in by:
                by[mode].append(entry_for(os.path.splitext(os.path.basename(sc))[0], mode))
        out = []
        for m in LIST_MODES:
            if by[m]:
                if out:
                    out.append({"kind": "blank"})
                out += sorted(by[m], key=lambda e: (e["name"].startswith(("CA_", "FT_")), e["name"]))
        return out

    def write_scenes_txt(self, scene_files, path: str = "") -> str:
        """A scenes.txt with exactly these scenes: the game's (its old one kept as scenes.txt.bak) or ``path``."""
        from .state_plus5 import list_text
        entries = self.scenes_txt_entries(scene_files)
        n = sum(1 for e in entries if e["kind"] == "map")
        if not n:
            raise ValueError("none of these scenes has a known game mode")
        if path:
            with open(path, "wb") as f:
                f.write(list_text(entries, "\r\n").encode("latin-1", "replace"))
            return f"{n} maps written to {path}"
        return f"{n} maps: " + self.save_scenes_list(entries, "\r\n")

    def add_line_to_scenes_list(self, line: str) -> str:
        """Add a ready scenes.txt line (from a map's zip) unless the scene is already listed."""
        from .state_plus5 import insert_entry, parse_list, LIST_NAME
        e = next((x for x in parse_list(line) if x["kind"] == "map"), None)
        if e is None:
            raise ValueError(f"not a scenes.txt line: {line!r}")
        lst = self.scenes_list()
        if any(x["kind"] == "map" and x["scene"].upper() == e["scene"].upper() for x in lst["entries"]):
            return f"{e['scene']} is already in {LIST_NAME}"
        msg = self.save_scenes_list(insert_entry(lst["entries"], e), lst["newline"])
        return f"{e['mode']} {e['name']} {e['scene']} added - " + msg

    def add_installed_to_scenes_list(self, scenes, lines: Optional[dict] = None) -> List[str]:
        """After installing a zip: its scenes into scenes.txt (the zip's own line when it has one, else by its mode)."""
        out = []
        lines = {k.lower(): v for k, v in (lines or {}).items()}
        for sc in scenes:
            try:
                if self.in_scenes_list(sc):
                    fixed = self.fix_cont_line(sc)
                    if fixed:
                        out.append(fixed)
                    continue
                ln = lines.get(sc.lower())
                out.append(self.add_line_to_scenes_list(ln) if ln else self.add_to_scenes_list(sc))
            except Exception as e:
                out.append(f"{sc}: not added ({e})")
        return out

    # ---------------------------------------------------------------------------------- where the DLLs go
    def client_dll_dir(self) -> str:
        """comun/bin/release of the game (where the game loads its DLLs): the folder chosen in the settings, else the
        one found next to the game data."""
        import os
        from .. import settings
        d = str(settings.get("client_dll_dir") or "")
        if d and os.path.isdir(d):
            return d
        gd = getattr(self, "game_dir", "") or os.path.dirname(os.path.abspath(self.fs.root))
        for base in (gd, os.path.dirname(gd)):
            c = os.path.join(base, "comun", "bin", "release")
            if os.path.isdir(c):
                return c
        return self.game_dll_dir()

    @staticmethod
    def release_dir_of(folder: str) -> str:
        """The comun/bin/release folder of an installation (the folder itself when it already is one); '' if none."""
        import os
        if not folder:
            return ""
        f = os.path.abspath(folder)
        for c in (f, os.path.join(f, "comun", "bin", "release"), os.path.join(f, "bin", "release"),
                  os.path.join(f, "release")):
            if os.path.isdir(c) and os.path.basename(c).lower() == "release":
                return c
        return ""

    def server_dll_dir(self) -> str:
        """comun/bin/release of the SERVER installation (settings 'server_dir'), '' when not chosen / not found."""
        from .. import settings
        return self.release_dir_of(str(settings.get("server_dir") or ""))

    def set_server_dir(self, folder: str) -> str:
        from .. import settings
        r = self.release_dir_of(folder)
        if not r:
            raise ValueError("that folder has no comun/bin/release (the server's DLL folder)")
        settings.set("server_dir", folder)
        return f"server DLLs go to {r}"

    def zip_server_dlls(self, zip_path: str) -> list:
        import zipfile
        try:
            with zipfile.ZipFile(zip_path) as z:
                return [n for n in z.namelist() if n.replace("\\", "/").lower().startswith(self.SERVER_DLL_DIR + "/")
                        and n.lower().endswith(".dll")]
        except Exception:
            return []

    def install_server_dlls(self, zip_path: str) -> str:
        """The zip's serverdll/ DLLs into the server's comun/bin/release (a different file there is kept as .vtoybak)."""
        import os
        import zipfile
        from .. import freezetag
        dst_dir = self.server_dll_dir()
        if not dst_dir:
            return "server folder not chosen: its DLLs were not installed"
        n = 0
        with zipfile.ZipFile(zip_path) as z:
            for name in self.zip_server_dlls(zip_path):
                data = z.read(name)
                dst = os.path.join(dst_dir, os.path.basename(name))
                if os.path.exists(dst):
                    with open(dst, "rb") as f:
                        old = f.read()
                    if old == data:
                        continue
                    if os.path.basename(dst).lower() == freezetag.STANDARD.lower() and \
                            freezetag.version(data) < freezetag.version(old):      # Congelados: the newer one, for all its maps
                        continue
                    if not os.path.exists(dst + ".vtoybak"):
                        with open(dst + ".vtoybak", "wb") as f:
                            f.write(old)
                with open(dst, "wb") as f:
                    f.write(data)
                n += 1
        return f"{n} server DLLs installed in {dst_dir}"

    # ---------------------------------------------------------------------------------- .opt / .hm of this scene
    def heightmap_names(self) -> list:
        return [p.split("/")[-1] for p in self.fs.list("nfos", ".hm")]

    def set_scene_heightmap(self, name: str) -> str:
        """Use another floor collision (.hm) with this scene."""
        from ..binutil import VStr
        if not name.lower().endswith(".hm"):
            name += ".hm"
        if self.fs.find("nfos/" + name) is None:
            raise ValueError(f"nfos/{name} not found")
        self.push_undo(False, "height map")
        self.scene.heightmap_name = VStr(("nfos\\" + name + "\0").encode("cp1252"))
        self.hm_edit = None
        self.dirty_scene = True
        return f"floor collision -> {name}"

    def unused_map_files(self) -> List[Tuple[str, int, str]]:
        """(file, bytes, kind) of the .opt / .hm in nfos/ that no scene uses: candidates to delete.  The game's own files
        and the files of the open scene are never listed."""
        import os
        from .. import gamemode
        used = set()
        for name in self.scene_names():
            try:
                sc = self.fs.scene(name)
            except Exception:
                continue
            for f in (sc.map_name, sc.heightmap_name):
                b = os.path.basename(str(f).rstrip("\0").replace("\\", "/")).lower()
                if b:
                    used.add(b)
        if self.scene is not None:
            for f in (self.scene.map_name, self.scene.heightmap_name):
                used.add(os.path.basename(str(f).rstrip("\0").replace("\\", "/")).lower())
        stock = {s + ext for s in gamemode.STOCK_SCENES for ext in (".opt", ".hm")}
        out = []
        for ext, kind in ((".opt", "opt"), (".hm", "hm")):
            for rel in self.fs.list("nfos", ext):
                b = rel.split("/")[-1]
                if b.lower() in used or b.lower() in stock:
                    continue
                p = self.fs.find(rel)
                try:
                    size = os.path.getsize(p) if p else 0
                except OSError:
                    size = 0
                out.append((rel, size, kind))
        return sorted(out, key=lambda t: t[0].lower())

    def delete_unused_map_files(self, rels) -> str:
        """Move the chosen unused .opt / .hm into vtoy_deleted/ next to the data (not gone: they can be put back)."""
        import os
        import shutil
        import time
        unused = {r for r, _s, _k in self.unused_map_files()}
        dst = os.path.join(os.path.dirname(os.path.abspath(self.fs.root)), "vtoy_deleted", time.strftime("%Y%m%d_%H%M%S"))
        n = 0
        for rel in rels:
            if rel not in unused:
                continue
            p = self.fs.find(rel)
            if not p:
                continue
            os.makedirs(dst, exist_ok=True)
            shutil.move(p, os.path.join(dst, os.path.basename(p)))
            n += 1
        self.fs.rescan()
        return f"{n} unused files moved to {dst} (repackage the VPK to take them out of the game)"


# ---------------------------------------------------------------------------------------------- new models (.nfo)
MODEL_DIR = "Objetos_vtoy"          # nfos/Objetos_vtoy/: the models the editor makes (seasonal ones, converted meshes / .mdl)
# what each module kind does with its model (shown when a model is placed)
KIND_HELP = {
    "rendernfo": "a model that is only drawn (decoration)",
    "animatedrendernfo": "a model that plays its animation (.KEY)",
    "mp_cosa": "an object of the game (can be pushed / shot)",
    "cglass": "breakable glass",
    "mp_door": "a door",
    "mp_ccar": "a car",
    "mp_moto": "a motorbike",
    "torocar": "the bull car",
    "ventilador": "a fan that turns",
    "vagonmetro": "a train that moves along its animation",
    "mp_boton": "a button",
    "mp_salud": "a health pack",
    "mp_botikin": "a first-aid kit",
    "mp_flag": "a flag (capture the flag)",
    "mp_bombzone": "a bomb zone",
    "mp_bomba": "the bomb",
    "mp_coxe": "a car (coxe)",
    "mp_personaje": "a character",
}




class ModelOps7:

    # ------------------------------------------------------------------ maps exported without opening them
    def export_scene_zips(self, names, out_dir: str = "", info: Optional[dict] = None, progress=None,
                          cancel=None) -> List[dict]:
        """File > Export maps as .zip (without opening them): each scene (scns/<name>.scn) in its own zip, as Export
        map makes it - the files on disk (the open map: its last save), its DLLs, sounds, pictures - read in an
        editor of its own (the open map stays as it is; nothing drawn).  ``out_dir``: the folder of the zips (empty:
        the export folder), each <map>.zip.  -> one {'scene', 'zip', 'files', 'missing', 'error'} a map."""
        from .. import legacy
        from ..opt import OptMap
        names = [n for n in (names or []) if n]
        out, n = [], max(1, len(names))
        for i, name in enumerate(names):
            if cancel is not None and cancel():
                break
            res = {"scene": name, "zip": "", "files": [], "missing": [], "error": ""}
            try:
                other = type(self).__new__(type(self))
                other.__dict__.update(fs=self.fs, log=self.log, scene=None, scene_name="", opt=None, geometry=None,
                                      selection=None, dirty_scene=False, dirty_map=False, needs_rebake=False,
                                      library=None, _catalog=None)
                for k in ("game_dir", "dll_dirs"):
                    if k in self.__dict__:
                        other.__dict__[k] = self.__dict__[k]
                if name.lower() == str(getattr(self, "scene_name", "") or "").lower():
                    other.__dict__["_custom_dlls"] = dict(self.custom_dlls)    # the DLLs made this session
                other.scene = self.fs.scene(name)
                other.scene_name = name
                try:
                    other.opt = self.fs.map(legacy.resolve_map(other.scene, lambda x: self.fs.find(x) is not None))
                except FileNotFoundError:
                    other.opt = OptMap()
                    self.log(f"WARNING: {name}: its map '{other.scene.map_name}' was not found")
                z = other.export_zip_path(os.path.join(out_dir, other.map_stem() + ".zip") if out_dir else "")

                def sub(f, w, i=i):
                    if progress:
                        progress((i + float(f)) / n, f"{name}: {w}")
                r = other.export_map_zip(z, info, sub)
                res.update(zip=z, files=list(r.get("files", [])), missing=list(r.get("missing", [])))
                self.log(_tr("exported {0} files -> {1}").replace("{0}", str(len(res["files"]))).replace("{1}", z))
            except Exception as e:                       # one map that fails does not stop the others
                res["error"] = repr(e)
                self.log(f"export of {name} failed: {e!r}")
            out.append(res)
            if progress:
                progress((i + 1.0) / n, name)
        return out

    def _write_pictures(self, pics: dict, overwrite: bool = False) -> int:
        """{texture name: RGBA} -> texs/<name>.tex (DXT5 when transparent, mipmaps, power-of-two size)."""
        import os
        from PIL import Image
        from ..tex import Texture
        import shutil
        n = 0
        for name, rgba in pics.items():
            dst = os.path.join(self.fs.root, "texs", name + ".tex")
            if os.path.exists(dst) and not overwrite:
                continue
            if isinstance(rgba, str):                          # a .tex ready made (the editor's Christmas models)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copyfile(rgba, dst)
                n += 1
                continue
            a = np.asarray(rgba, np.uint8)
            w, h = pow2_size(a.shape[1], a.shape[0], 1024)
            if (w, h) != (a.shape[1], a.shape[0]):
                a = np.array(Image.fromarray(a, "RGBA").resize((w, h), Image.LANCZOS), np.uint8)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            Texture.from_rgba(a, None, mipmaps=True).save(dst)
            n += 1
        return n

    def _write_model(self, model, name: str) -> str:
        """The model as nfos/Objetos_vtoy/<name>.NFO; returns the path relative to nfos/."""
        import os
        from .. import nfobuild
        safe = "".join(ch if ch.isalnum() or ch in "_-" else "_" for ch in name) or "model"
        rel = f"{MODEL_DIR}/{safe}.NFO"
        nfobuild.save(model, os.path.join(self.fs.root, "nfos", *rel.split("/")))
        self.fs.rescan(); self.fs._tex.clear()
        return rel

    def _solid_box(self, rec, model) -> None:
        """A collision box round a placed model (RenderNFO and the like do not collide by themselves)."""
        from .. import regioncopy
        lo, hi = model.bounds()
        T = np.asarray(rec.parsed.transform, np.float64)
        c = (lo + hi) / 2
        centre = c @ T[:3, :3] + T[3, :3]
        regioncopy.add_box(self.opt, centre, (hi - lo) / 2 * np.linalg.norm(T[:3, :3], axis=1), T[:3, :3] /
                           np.maximum(np.linalg.norm(T[:3, :3], axis=1)[:, None], 1e-9))
        self.dirty_map = True

    def make_decoration(self, kind: str, variant: int = 0) -> str:
        """A seasonal decoration (seasonal.KINDS) written as a model + its textures (once; later calls reuse them).
        ``variant``: the wrapping paper of a present of the Christmas pack (seasonal.variants)."""
        import os
        from .. import seasonal
        model, pics = seasonal.make(kind, variant)
        self._write_pictures(pics)
        name = seasonal.model_name(kind, variant)
        rel = f"{MODEL_DIR}/{name}.NFO"
        if not os.path.exists(os.path.join(self.fs.root, "nfos", *rel.split("/"))):
            rel = self._write_model(model, name)
        return rel

    def place_decoration(self, kind: str, module_kind: str = "rendernfo", at=None, solid: bool = True, variant: int = 0):
        """Make (if needed) and place a seasonal decoration as a module (in front of the camera, or at ``at``, engine
        coordinates, standing on it).  ``solid``: a collision box round it."""
        from .. import seasonal
        rel = self.make_decoration(kind, variant)
        self.push_undo(True, "decoration")
        old = getattr(self, "_undo_off", False)
        self._undo_off = True
        try:
            rec = self.place_model(rel, module_kind)
            if at is not None:
                rec.parsed.transform[3, :3] = np.asarray(at, np.float32)
            if solid:                                     # its own shape, not a box round it
                try:
                    from .state import Selection
                    keep = (self.selection, list(self.multi_list()))
                    self.selection, self.multi = None, [Selection("module", rec)]
                    try:
                        self.fine_collision(6.0, 150, 0.0, 0.0, 0.0, False, False, False)
                    finally:
                        self.selection, self.multi = keep
                except ValueError:
                    self._solid_box(rec, seasonal.make(kind, variant)[0])
        finally:
            self._undo_off = old
        self.dirty_scene = self.needs_rebake = True
        return rec

    def place_weapon(self, kind: str, ammo: int = -1, at=None, respawn: float = 0.0, copies: int = 10):
        """A weapon lying on the floor (``modules.WEAPONS``: mp_cetme, mp_rifle...) in front of the camera, or at ``at``
        (engine coordinates).  ``ammo`` < 0: the weapon's usual load.  ``respawn`` > 0: it comes back that many seconds
        after it is taken, like the health packs, ``copies`` - 1 times (see set_weapon_respawn).  -> the record."""
        from .. import modules as M
        kind = kind.lower()
        if kind not in M.WEAPONS:
            raise ValueError(f"not a weapon: {kind}")
        model, usual, _ = M.WEAPONS[kind]
        if model.lower() not in {n.lower() for n in self.nfo_names()}:
            raise ValueError(f"{model} is not in the game folder")
        self.push_undo(True, "weapon")
        old = getattr(self, "_undo_off", False)
        self._undo_off = True
        try:
            rec = self.place_model(model[5:], kind)
            rec.parsed.tail = M.weapon_tail(usual if ammo is None or ammo < 0 else ammo)
            if at is not None:
                rec.parsed.transform[3, :3] = np.asarray(at, np.float32)
            if respawn and respawn > 0:
                self._weapon_stack(rec, float(respawn), int(copies))
            else:
                self.prepare_floor_weapons([rec])
        finally:
            self._undo_off = old
        self.dirty_scene = self.needs_rebake = True
        return rec

    # ---- what the network needs of a weapon on the floor
    # The game names a weapon over the network by atoi(its object name): "cetme_1" is weapon 0 for everybody, and a
    # client looks up the object called "0" - a player (players are "0" .. "31")... the game closes.  Weapons on the
    # floor are called by a number of their own (WEAPON_ID_FIRST..., a short; the server numbers the weapons it makes
    # from 0, far below).  They use the game's DLL (a weapon that comes back: its patched copy, @r<s>); taking one of
    # a group the player carries drops the old one, as in the game.
    WEAPON_ID_FIRST = 30001
    WEAPON_ID_LAST = 32767
    WEAPON_GUARD_TAG = "@g"                 # 1.0.44's copies (no longer made: back to the game's DLL when saving)

    def is_weapon_id(self, name: str) -> bool:
        name = str(name).rstrip("\0")
        return name.isdigit() and str(int(name)) == name and self.WEAPON_ID_FIRST <= int(name) <= self.WEAPON_ID_LAST

    def _next_weapon_id(self, taken: set) -> str:
        for i in range(self.WEAPON_ID_FIRST, self.WEAPON_ID_LAST + 1):
            if str(i) not in taken:
                taken.add(str(i))
                return str(i)
        raise ValueError("too many weapons on the floor")

    def prepare_floor_weapons(self, recs=None) -> list:
        """Every weapon on the floor (or ``recs``) gets a number of its own as its name; the game's DLL (one that comes
        back keeps its ``@r<s>`` copy; a ``@g`` copy of 1.0.44 goes back to the game's).  Done when placing and before
        saving.  -> [what changed]."""
        from .. import modules as M
        from ..binutil import VStr
        if self.scene is None:
            return []
        weapons = [r for r in self.scene.modules if r.parsed is not None and r.clean_name.lower() in M.WEAPONS]
        todo = weapons if recs is None else [r for r in recs if r in weapons]
        names = {str(m.object_name).rstrip("\0").lower() for m in self.scene.modules}
        ok, good = set(), set()
        for r in weapons:                           # numbers already right (and not used twice) stay
            nm = str(r.object_name).rstrip("\0")
            if self.is_weapon_id(nm) and nm not in ok:
                ok.add(nm)
                good.add(id(r))
        taken = set(names) | ok
        out = []
        for r in todo:
            old = str(r.object_name).rstrip("\0")
            if id(r) not in good:
                new = self._next_weapon_id(taken)
                r.object_name = VStr((new + "\0").encode("cp1252"))
                out.append(f"{old} -> {new}")
            key = M.weapon_key(bytes(r.parsed.tail))
            if key is None or key:                  # no .KEY on the floor (the game moves it); a broken tail: rebuilt
                ammo = M.weapon_ammo(bytes(r.parsed.tail)) if key else -1
                r.parsed.tail = M.weapon_tail(ammo if ammo >= 0 else M.WEAPONS[r.clean_name.lower()][1])
                out.append(f"{str(r.object_name).rstrip(chr(0))}: .KEY taken off (the game turns weapons by itself)")
            dll = str(r.module_name).rstrip("\0")
            if self.WEAPON_GUARD_TAG + "." in dll.lower():
                r.module_name = VStr((M.WEAPON_DLL.get(r.clean_name.lower(), r.clean_name) + ".dll\0").encode("cp1252"))
                out.append(f"{r.clean_name}: {str(r.module_name).rstrip(chr(0))}")
        if out:
            self.dirty_scene = True
        return out

    # ---- weapons that come back (dllpatch.patch_weapon_respawn): a stack of copies, one shown at a time
    WEAPON_RESPAWN_TAG = "@r"

    def weapon_respawn_dll(self, kind: str, seconds: float) -> str:
        """The copy of the weapon's DLL whose stacked copies come back ``seconds`` after they are taken:
        ``<DLL>@r<seconds>.dll`` in the export folder (made once; the game's DLL is not touched).  -> its file name."""
        return self.floor_weapon_dll(kind, max(1.0, float(seconds)))

    def floor_weapon_dll(self, kind: str, seconds: float = 0.0) -> str:
        """The patched copy of the weapon's DLL for weapons on the floor: ``<DLL>@g.dll`` (``seconds`` 0) or
        ``<DLL>@r<seconds>.dll`` (they come back), in the export folder, registered as a DLL of the map.  -> its name."""
        import os
        from .. import dllpatch, modules as M
        kind = kind.lower()
        base = M.WEAPON_DLL.get(kind, kind)
        src = ""
        for d in self.dll_search_dirs():
            p = os.path.join(d, base + ".dll")
            if os.path.isfile(p):
                src = p
                break
        if not src:
            src = self.find_game_dll(base + ".dll")
        if not src or "@" in os.path.basename(src):
            raise ValueError(f"{base}.dll not found: it comes with the game (comun/bin/release)")
        secs = int(round(max(1.0, min(3600.0, float(seconds))))) if seconds and seconds > 0 else 0
        name = f"{base}{self.WEAPON_RESPAWN_TAG}{secs}.dll" if secs else f"{base}{self.WEAPON_GUARD_TAG}.dll"
        out_dir = self.export_dir() or os.path.join(os.path.dirname(os.path.abspath(self.fs.root)), "export")
        os.makedirs(out_dir, exist_ok=True)
        dst = os.path.join(out_dir, name)
        if not (os.path.isfile(dst) and dllpatch.weapon_respawn(open(dst, "rb").read()) == float(secs)):
            dllpatch.patch_floor_weapon(src, dst, secs)
        self.custom_dlls = dict(getattr(self, "custom_dlls", {}), **{name.lower(): dst})
        return name

    def weapon_stack(self, rec) -> list:
        """The weapons of the same kind at the very same place as ``rec`` (the copies of one weapon that comes back)."""
        from .. import modules as M
        if rec is None or rec.parsed is None or rec.clean_name.lower() not in M.WEAPONS:
            return []
        p = np.asarray(rec.parsed.transform, np.float64)[3, :3]
        return [r for r in self.scene.modules if r.parsed is not None and r.clean_name.lower() == rec.clean_name.lower()
                and np.all(np.abs(np.asarray(r.parsed.transform, np.float64)[3, :3] - p) < 0.5)]

    def weapon_respawn_of(self, rec) -> tuple:
        """(seconds, copies) of the weapon ``rec``: seconds 0 = it does not come back (the game's DLL)."""
        name = str(rec.module_name).rstrip("\0") if rec is not None else ""
        stem = name.rsplit(".", 1)[0]
        tag = stem.split("@", 1)[1] if "@" in stem else ""
        if not tag.startswith(self.WEAPON_RESPAWN_TAG[1:]):
            return 0.0, len(self.weapon_stack(rec)) if rec is not None else 0
        try:
            secs = float(tag[1:])
        except ValueError:
            secs = 0.0
        return secs, len(self.weapon_stack(rec))

    def _weapon_stack(self, rec, seconds: float, copies: int) -> list:
        from .. import modules as M
        from ..binutil import VStr
        kind = rec.clean_name.lower()
        stack = self.weapon_stack(rec)
        copies = max(1, min(64, int(copies)))
        if seconds > 0:
            dll = self.weapon_respawn_dll(kind, seconds)
        else:
            dll = M.WEAPON_DLL.get(kind, kind) + ".dll"
            copies = 1
        while len(stack) > copies:                  # fewer copies: the last ones go
            r = stack.pop()
            self.scene.modules.remove(r)
        while len(stack) < copies:                  # more: the same weapon again at the same place
            r = self.place_model(str(rec.parsed.model_name).replace("\\", "/")[5:], kind)
            r.parsed.transform = np.array(rec.parsed.transform, np.float32, copy=True)
            r.parsed.tail = bytes(rec.parsed.tail)
            stack.append(r)
        for r in stack:
            r.module_name = VStr((dll + "\0").encode("cp1252"))
        self.prepare_floor_weapons(stack)
        return stack

    @undoable(True, "weapon comes back")
    def set_weapon_respawn(self, rec, seconds: float, copies: int = 10) -> str:
        """The weapon ``rec`` comes back ``seconds`` after it is taken, like the health packs: ``copies`` copies of it are
        stacked at its place; the game shows one at a time (the next one ``seconds`` after the one before was taken),
        so it comes back ``copies`` - 1 times a round.  ``seconds`` 0: back to a plain weapon (one copy, the game's
        DLL).  Every player needs the DLL copy (it goes with the map's zip, and its server copy in serverdll/)."""
        from .. import modules as M
        if rec is None or rec.parsed is None or rec.clean_name.lower() not in M.WEAPONS:
            raise ValueError("select a weapon on the floor first")
        stack = self._weapon_stack(rec, float(seconds), int(copies))
        self.dirty_scene = self.needs_rebake = True
        if seconds <= 0:
            return f"{rec.clean_name}: a plain weapon again (taken once)"
        dll = str(stack[0].module_name).rstrip("\0")
        return (f"{rec.clean_name}: comes back {int(round(seconds))} s after it is taken, {len(stack) - 1} times a round "
                f"({len(stack)} copies stacked, {dll}) - save the scene; the DLL goes with the map's zip")

    def weapon_ammo_of(self, rec) -> int:
        from .. import modules as M
        if rec is None or rec.clean_name.lower() not in M.WEAPONS or rec.parsed is None:
            return -1
        return M.weapon_ammo(rec.parsed.tail)

    # ---- the module that shows an object can be changed (RenderNFO -> mp_Door ...): same model, place and name
    _KEY_TAIL_KINDS = ("rendernfo", "mp_cosa", "mp_coxe", "mp_moto", "mp_personaje", "mp_ccar")   # tail = flags + .KEY name

    @undoable(True, "module type")
    def change_module_kind(self, rec, new_kind: str) -> str:
        """The object ``rec`` shown by another kind of module (``kinds_with_models``): same model, position, rotation,
        scale and name; the fields of the new kind start as in the game's maps (an animation .KEY is kept between the
        kinds that carry one the same way).  A weapon gets its network number and DLL copy.  -> what was done."""
        from .. import modules as M
        from ..binutil import VStr
        from ..scn import Scene
        if rec is None or rec.parsed is None or not hasattr(rec.parsed, "model_name"):
            raise ValueError("select an object that shows a model")
        new_kind = str(new_kind).lower()
        kinds = {k.lower() for k in self.kinds_with_models()}
        if new_kind not in kinds:
            raise ValueError(f"{new_kind} does not show a model")
        old_kind = rec.clean_name.lower()
        if old_kind == new_kind:
            return f"{rec.object_name}: already {rec.clean_name}"
        tmp = Scene()
        nr = M.new_module(tmp, new_kind, "x")
        self._template_tail(nr)
        p, old = nr.parsed, rec.parsed
        p.model_name = old.model_name
        p.transform = np.array(old.transform, np.float32, copy=True)
        if old_kind in self._KEY_TAIL_KINDS and new_kind in self._KEY_TAIL_KINDS and len(getattr(old, "tail", b"")) >= 10:
            p.tail = bytes(old.tail)
        rec.module_name = VStr((type(p).KIND + ".dll\0").encode("cp1252"))
        rec.parsed = p
        rec.data = b""
        if new_kind in M.WEAPONS:
            self.prepare_floor_weapons([rec])
        self.dirty_scene = self.needs_rebake = True
        return f"{str(rec.object_name).rstrip(chr(0))}: {old_kind} -> {rec.clean_name} - save the scene"

    @undoable(True, "weapon ammo")
    def set_weapon_ammo_of(self, rec, ammo: int) -> None:
        from .. import modules as M
        rec.parsed.tail = M.set_weapon_ammo(rec.parsed.tail, ammo)
        self.dirty_scene = True

    def bsp_decoration(self, bsp_path: str, texture: str, how: str = "card", glow: bool = False, repeats: float = 1.0,
                       width_cm: float = 0.0, module_kind: str = "rendernfo", place: bool = True):
        """A decoration out of a CS 1.6 map (.bsp): its texture ``texture`` as a picture standing up ('card', or 'strip'
        ``repeats`` long: lights, garlands) or the map's own piece drawn with it ('piece').  ``glow``: its black made
        see-through (lights drawn on black).  Written to nfos/Objetos_vtoy (+ texs/), placed in front of the camera."""
        import os
        from ..bsp import BspMap
        from .. import bspdeco
        b = BspMap.load(bsp_path)
        pics = bspdeco.map_pictures(bsp_path)
        mip = pics.get(texture.lower())
        if mip is None:
            raise ValueError(f"the picture of {texture} is not in the map nor in its .wad files")
        stem = os.path.splitext(os.path.basename(bsp_path))[0]
        tname = bspdeco.safe_name(texture.lower(), "bd_")
        if how == "piece":
            got = bspdeco.pieces(b, texture, pics, max_pieces=1, tex_name=tname)
            if not got:
                raise ValueError(f"no piece of the map is drawn with {texture}")
            model, pc = got[0]
        else:
            rgba = mip.rgba()
            if glow:
                rgba = bspdeco.glow_alpha(rgba)
            w, _h, _r = bspdeco.natural_size(b, texture)
            if width_cm <= 0:
                ph, pw = rgba.shape[:2]
                w = min(w, 300.0, 300.0 * pw / max(ph, 1))
            else:
                w = float(width_cm)
            model, pc = bspdeco.card(rgba, tname, w, True, float(repeats) if how == "strip" else 1.0)
        self._write_pictures(pc, overwrite=True)
        rel = self._write_model(model, f"bd_{stem}_{tname[3:]}"[:40])
        rec = None
        if place:
            self.push_undo(True, "decoration from a map")
            old = getattr(self, "_undo_off", False)
            self._undo_off = True
            try:
                rec = self.place_model(rel, module_kind)
            finally:
                self._undo_off = old
            self.dirty_scene = self.needs_rebake = True
        return rec, rel

    def models_to_meshes(self, recs=None, remove: bool = True, collision: str = "model") -> str:
        """model_to_mesh for many modules at once (``recs``; None: every module of the selection and its group that
        shows a model), one undo step."""
        if recs is None:
            recs = [s.ref for s in self._selected() if s.kind == "module"]
        recs = [r for r in recs if getattr(r, "parsed", None) is not None and hasattr(r.parsed, "transform")
                and str(getattr(r.parsed, "model_name", "") or "").strip("\0")]
        if not recs:
            raise ValueError("select modules that show a model (cars, decorations): Ctrl+click adds more")
        done, boxes, bad = 0, 0, []
        with self._batch("models to meshes"):
            for r in recs:
                try:
                    me = self.model_to_mesh(r, remove, collision)
                except ValueError as e:
                    bad.append(f"{str(r.object_name).rstrip(chr(0))}: {e}")
                    continue
                done += 1
                boxes += int(getattr(me, "vtoy_boxes", 0) or 0)
        if remove:
            self.selection = None
            self.multi = []
        return (f"{done} models now part of the map ({boxes} collision boxes) - save the map and the scene"
                + (f"; not made: {'; '.join(bad[:4])}" if bad else ""))

    def model_to_mesh(self, rec, remove: bool = True, collision: str = "model"):
        """A placed model (.nfo of a module: a car, a decoration...) becomes part of the map: a static mesh where it
        stands, with its textures.  ``collision``: 'model' - the model's own collision boxes (cars have them), else
        an exact fine collision of its shape; 'fine' - always the fine collision; 'none'.  ``remove``: the module
        leaves the scene.  Returns the new mesh."""
        from .. import crop as cropmod, meshbox, objimport, regioncopy
        from ..opt import Lod, Material, MeshPart, StaticMesh, SubMesh, VERTEX_DTYPE
        from ..opt import STOCK_MATERIAL
        from .state import Selection
        p = rec.parsed
        name = str(getattr(p, "model_name", "") or "").rstrip("\0")
        model = self.fs.model(name) if name else None
        if model is None:
            raise ValueError(f"{name or 'this module'}: no model to turn into a mesh")
        T = np.asarray(p.transform, np.float64)
        R, t = T[:3, :3], T[3, :3]
        groups: Dict[str, list] = {}
        for obj, me in model.lod0_meshes():
            M = np.asarray(getattr(obj, "matrix", None) if getattr(obj, "matrix", None) is not None else np.eye(4),
                           np.float64)                       # (the vertices are already where the model shows them)
            for mi, v, ind, _src in me.build():
                mat = obj.materials[mi] if mi < len(obj.materials) else None
                stem = os.path.splitext(os.path.basename((mat.texture if mat else "") or "white"))[0]
                tex = stem + ".tex"
                if self.fs.texture(tex) is None:
                    hit = next((k for k in (stem.lower() + ".tex", stem.upper() + ".tex") if self.fs.texture(k) is not None), None)
                    tex = hit or "white.tex"
                pos = (v[:, :3].astype(np.float64) @ M[:3, :3] + M[3, :3]) @ R + t
                nrm = v[:, 3:6].astype(np.float64) @ M[:3, :3] @ R
                nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
                groups.setdefault(tex, []).append((pos, nrm, v[:, 6:8].astype(np.float64), ind.reshape(-1, 3).astype(np.int64)))
        if not groups:
            raise ValueError(f"{name}: the model has no triangles")
        donor = next((m for me in self.opt.meshes for m in me.materials if m.textures), None)
        mats, subs, first = [], [], 0
        for tex, pieces in groups.items():
            off, P, N, U, TR = 0, [], [], [], []
            for pos, nrm, uv, tri in pieces:
                P.append(pos); N.append(nrm); U.append(uv); TR.append(tri + off); off += len(pos)
            g = objimport.ObjGroup(np.concatenate(P), np.concatenate(N), np.concatenate(U), np.concatenate(TR))
            mi = len(mats)
            mats.append(Material(name=os.path.splitext(tex)[0][:60], textures=[tex], two_sided=False,
                                 uv_map=donor.uv_map if donor is not None and any(donor.uv_map[:48]) else STOCK_MATERIAL,
                                 unk_float=donor.unk_float if donor else 100.0))
            for pos, nrm, uv, tris in objimport._chunks(g):
                vv = np.zeros(len(pos), VERTEX_DTYPE)
                vv["pos"], vv["nrm"], vv["uv"] = pos.astype(np.float32), nrm.astype(np.float32), uv.astype(np.float32)
                idx = tris.astype(np.uint16).reshape(-1)
                subs.append(SubMesh(stride_type=0, material_id=0, material_index=mi, unk=first, vertices=vv, indices=idx))
                first += len(idx)
        allp = np.concatenate([s_.vertices["pos"] for s_ in subs])
        lo, hi = allp.min(0), allp.max(0)
        corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])], np.float32)
        part = MeshPart(active=True, corners=corners.astype("<f4").tobytes(), submeshes=subs)
        from ..fill import LOD_FAR
        mesh = StaticMesh(materials=mats, lods=[Lod(unk=LOD_FAR, parts=[part])], corners=corners)
        mesh.world_transform = np.eye(4, dtype=np.float32)
        mesh.world_transform[3, :3] = (lo + hi) / 2
        self.push_undo(True, "model to mesh")
        old = getattr(self, "_undo_off", False)
        self._undo_off = True
        try:
            cropmod.add_mesh(self.opt, mesh)
            nb = 0
            own = [b for obj in model.objects for b in (getattr(obj, "boxes", None) or [])]
            if collision == "model" and own:
                for corners8 in own:
                    q = np.asarray(corners8, np.float64).reshape(-1, 3) @ R + t
                    c, h, Rb = meshbox.oriented_box(q, 0.0)
                    regioncopy.add_box(self.opt, c, h, Rb)
                    nb += 1
            elif collision in ("model", "fine"):
                self.selection = Selection("mesh", mesh, name)
                self.multi = []
                n0 = len(cropmod.read_block(self.opt).boxes)
                self.fine_collision(detail=8.0, max_boxes=40, margin=0.0, replace=False, layers=True)
                nb = len(cropmod.read_block(self.opt).boxes) - n0
            if remove:
                self.delete_module(rec)
            self.selection = Selection("mesh", mesh, name)
            self.multi = []
            self.dirty_map = self.dirty_scene = self.needs_rebake = True
        finally:
            self._undo_off = old
        mesh.vtoy_boxes = nb
        return mesh

    def mesh_to_model(self, mesh, name: str, module_kind: str = "rendernfo", replace: bool = True):
        """A map mesh becomes a model (.nfo) shown by a module of ``module_kind`` standing where the mesh was.  The map's
        collision stays as it is (the mesh's boxes and floor stay in the .opt / .hm), so it collides the same.
        ``replace``: the mesh leaves the map (the module draws it now)."""
        from .. import crop as cropmod, nfobuild
        i = next((k for k, m in enumerate(self.opt.meshes) if m is mesh), None)
        if i is None:
            raise ValueError("that mesh is not in the map")
        if any(p.mesh_index == i for p in self.opt.props):
            raise ValueError("this mesh is shared by props: convert one of them instead")
        lo, hi = cropmod.mesh_bounds(mesh)
        origin = np.array([(lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2])
        model = nfobuild.from_static_mesh(mesh, origin, name)
        self.push_undo(True, "mesh to model")
        old = getattr(self, "_undo_off", False)
        self._undo_off = True
        try:
            rel = self._write_model(model, name)
            rec = self.place_model(rel, module_kind)
            rec.parsed.transform = np.eye(4, dtype=np.float32)
            rec.parsed.transform[3, :3] = origin.astype(np.float32)
            if replace:
                cropmod.remove_meshes(self.opt, {i}, collision=False)
            self.dirty_map = self.dirty_scene = self.needs_rebake = True
        finally:
            self._undo_off = old
        return rec, rel

    def mdl_to_model(self, path: str, module_kind: str = "rendernfo", scale: float = 2.54, place: bool = True,
                     solid: bool = False):
        """A Half-Life / CS 1.6 model (.mdl) becomes a model of the game (.nfo + its textures); placed in front of the
        camera as ``module_kind`` with ``place``."""
        import os
        from .. import nfobuild
        model, pics = nfobuild.from_mdl(path, scale)
        stem = os.path.splitext(os.path.basename(path))[0].lower().replace(" ", "_")
        self._write_pictures(dict(pics), overwrite=True)
        rel = self._write_model(model, "mdl_" + stem)
        rec = None
        if place:
            self.push_undo(True, "model from .mdl")
            old = getattr(self, "_undo_off", False)
            self._undo_off = True
            try:
                rec = self.place_model(rel, module_kind)
                if solid:
                    self._solid_box(rec, model)
            finally:
                self._undo_off = old
            self.dirty_scene = self.needs_rebake = True
        return rec, rel
