"""Editor tools (batch 27): saved camera views per map, replacing every copy of an object by another one and the map's
information sheet that goes into the exported zip.  Mixin of EditorState."""
from __future__ import annotations

import os
import time
from typing import List, Optional

import numpy as np

VIEW_SLOTS = 9
INFO_NAME = "LEEME_{0}.txt"         # the sheet inside the zip (Spanish: the game's players)


class PlusOps3:
    # ================================================================================== saved views
    def _views_all(self) -> dict:
        from .. import settings
        v = settings.get("saved_views") or {}
        return dict(v) if isinstance(v, dict) else {}

    def saved_views(self) -> list:
        """[None | {'name', 'pos' (display), 'yaw', 'pitch'}] x VIEW_SLOTS of this map."""
        lst = list(self._views_all().get(self.map_stem().lower(), []))[:VIEW_SLOTS]
        lst += [None] * (VIEW_SLOTS - len(lst))
        return [v if isinstance(v, dict) and "pos" in v else None for v in lst]

    def save_view(self, slot: int, name: str = "") -> str:
        from .. import settings
        if not 0 <= int(slot) < VIEW_SLOTS:
            raise ValueError("slot 1 to 9")
        cam = self.camera
        allv = self._views_all()
        lst = self.saved_views()
        lst[int(slot)] = {"name": str(name or f"view {int(slot) + 1}"), "pos": [float(x) for x in cam.pos],
                          "yaw": float(cam.yaw), "pitch": float(cam.pitch)}
        allv[self.map_stem().lower()] = lst
        settings.set("saved_views", allv)
        return f"view {int(slot) + 1} saved: {lst[int(slot)]['name']}"

    def go_view(self, slot: int) -> str:
        v = self.saved_views()[int(slot)] if 0 <= int(slot) < VIEW_SLOTS else None
        if v is None:
            return f"no view saved in {int(slot) + 1} (Ctrl+Shift+{int(slot) + 1} saves this one)"
        self.camera.pos = np.asarray(v["pos"], np.float64)
        self.camera.yaw, self.camera.pitch = float(v["yaw"]), float(v["pitch"])
        return f"view {int(slot) + 1}: {v['name']}"

    def delete_view(self, slot: int) -> None:
        from .. import settings
        allv = self._views_all()
        lst = self.saved_views()
        lst[int(slot)] = None
        allv[self.map_stem().lower()] = lst
        settings.set("saved_views", allv)

    def rename_view(self, slot: int, name: str) -> None:
        from .. import settings
        allv = self._views_all()
        lst = self.saved_views()
        if lst[int(slot)] is not None:
            lst[int(slot)]["name"] = str(name)
            allv[self.map_stem().lower()] = lst
            settings.set("saved_views", allv)

    # ================================================================================== replace every copy
    def _copy_key(self, sel):
        """What makes two objects "the same one": a module's kind and model, a prop's mesh."""
        from .state import Selection  # noqa: F401
        if sel is None:
            return None
        if sel.kind == "module":
            p = getattr(sel.ref, "parsed", None)
            model = str(getattr(p, "model_name", "") or "").rstrip("\0").replace("\\", "/").lower()
            return ("module", sel.ref.clean_name.lower(), model)
        if sel.kind == "prop":
            return ("prop", int(sel.ref.mesh_index))
        return None

    def copies_of(self, sel) -> list:
        """Every object that is a copy of ``sel`` (itself too): modules of the same kind and model, props of the same
        mesh.  Meshes are each one of a kind: []."""
        from .state import Selection
        key = self._copy_key(sel)
        if key is None:
            return []
        out = []
        if key[0] == "module":
            for r in self.scene.modules:
                s = Selection("module", r, "")
                if r.parsed is not None and self._copy_key(s) == key:
                    out.append(s)
        else:
            for pr in self.opt.props:
                if int(pr.mesh_index) == key[1]:
                    out.append(Selection("prop", pr, ""))
        return out

    def replace_everywhere(self, what, by) -> str:
        """Every copy of ``what`` (copies_of) becomes a copy of ``by``, in its place and turned like it; the old ones
        go with their collision, the new ones bring the collision of ``by``.  One undo step."""
        if what is None or by is None:
            raise ValueError("choose what to replace and what to put")
        targets = self.copies_of(what)
        if not targets:
            raise ValueError("only objects that repeat can be replaced everywhere: modules (cars, barrels, health ...) "
                             "and props (copies of a mesh)")
        if self._copy_key(by) == self._copy_key(what):
            raise ValueError("it is the same object")
        if by.kind not in ("module", "prop", "mesh"):
            raise ValueError("put a module, a prop or a mesh")
        if by.kind == "module" and any(t.kind != "module" for t in targets) or \
                by.kind != "module" and any(t.kind == "module" for t in targets):
            raise ValueError("a module is replaced by a module, a prop by a prop or a mesh")
        targets = [t for t in targets if t.ref is not by.ref and not self.blocked_by_lock(t)]
        self.push_undo(True, "replace everywhere")
        was = getattr(self, "_undo_off", False)
        self._undo_off = True
        n = 0
        try:
            src_pos = np.asarray(self.position_of(by), np.float64)
            for t in targets:
                pos = np.asarray(self.position_of(t), np.float64)
                rot = self.rotation_of(t) if self.has_matrix(t) else None
                new = self.duplicate_selection(by, pos - src_pos)
                if new is not None and rot is not None and self.has_matrix(new):
                    try:
                        self.set_rotation(new, rot)
                    except Exception:
                        pass
                self.delete_selection(t)
                n += 1
        finally:
            self._undo_off = was
        self.selection = None
        self.dirty_map = self.dirty_scene = self.needs_rebake = True
        return f"{n} replaced - save the scene and the map"

    # ================================================================================== the map's information sheet
    def map_info_text(self, author: str = "", version: str = "", notes: str = "") -> str:
        """The sheet that goes with the exported map: name, author, version, game mode, start points per team, size,
        what it needs and how to install it."""
        from .. import APP_REV, gamemode
        stem = self.map_stem()
        mode = ""
        try:
            m = self.game_mode()
            mode = f"{m} - {gamemode.MODES.get(m, (m,))[0]}" if m else ""
        except Exception:
            pass
        teams = {}
        for r in self.scene.modules:
            if r.clean_name.lower() == "mp_cstartpoint" and r.parsed is not None:
                teams[int(r.parsed.team)] = teams.get(int(r.parsed.team), 0) + 1
        size = ""
        try:
            insts = [i for i in self.geometry.instances if i.kind in ("mesh", "prop")]
            small = [i for i in insts if max(i.hi[0] - i.lo[0], i.hi[2] - i.lo[2]) < 12000.0] or insts
            if small:
                lo = np.min([i.lo for i in small], 0)
                hi = np.max([i.hi for i in small], 0)
                size = f"{(hi[0] - lo[0]) / 100:.0f} x {(hi[2] - lo[2]) / 100:.0f} m"
        except Exception:
            pass
        custom = []
        try:
            for d in (self.custom_dlls or []):
                custom.append(os.path.basename(str(d)))
        except Exception:
            pass
        L = [f"{stem}", "=" * max(10, len(stem)), ""]
        if author:
            L.append(f"Autor: {author}")
        if version:
            L.append(f"Versión: {version}")
        L.append(f"Fecha: {time.strftime('%d/%m/%Y')}")
        if mode:
            fz = self.freeze_settings()
            L.append("Modo de juego: Congelados (Freeze Tag, por equipos)" if fz else f"Modo de juego: {mode}")
            if fz:
                L.append(f"- Al que le ganan queda encerrado en un bloque de hielo. Un compañero que se queda {fz['thaw']:g} s a menos de "
                         f"{fz['radius'] / 100:g} m lo rescata con toda la vida" + (f"; solo, a los {fz['auto']:g} s." if fz["auto"] else "."))
                L.append("- El equipo que congela a todos los rivales gana la ronda. El marcador del equipo son las rondas ganadas.")
                if fz["clock"]:
                    L.append(f"- Cada ronda dura {fz['clock']:g} minutos: a las 00:00 la gana el equipo con más jugadores sin congelar.")
                if fz["hold"]:
                    L.append(f"- Si el compañero se aleja, el rescate no vuelve a cero: se pierde de a poco (entero, en {fz['hold']:g} s).")
                if not fz["shielded"]:
                    L.append("- El que recién vuelve no puede rescatar a nadie hasta que se le va la protección (4 s).")
                if fz["clock"] and fz["sudden"]:
                    L.append(f"- Muerte súbita: en los últimos {fz['sudden']:g} segundos de la ronda no se puede rescatar a nadie.")
                if fz["orbit"]:
                    L.append("- El congelado gira la cámara alrededor de su hielo con el mouse.")
                pts = [f"{fz['points']} por congelar a un rival (a un compañero se restan)"] if fz["points"] else []
                pts += [f"{fz['round_points']} cuando su equipo gana la ronda"] if fz["round_points"] else []
                pts += [f"{fz['rescue_points']} por rescatar a un compañero" + (f" ({fz['shared_points']} a cada uno si lo rescatan entre dos o más)" if fz["shared_points"] != fz["rescue_points"] else "")] if fz["rescue_points"] else []
                L.append("- Cada ronda ganada es un punto para el equipo. " + (
                    "Cada jugador suma " + ", ".join(pts) + "." if pts else "Los jugadores no suman puntos."))
                if fz["always"] and fz["rounds"]:
                    L.append(f"- El mapa termina a las {fz['rounds']} rondas, sin importar los puntos que diga el menú del juego.")
                else:
                    L.append("- En el menú del juego está con los mapas de Deathmatch por equipos. " + (
                        f"El mapa termina a las {fz['rounds']} rondas (los 99 puntos que pone solo el menú); si elegís otro número de puntos, "
                        "a esas rondas." if fz["rounds"] else "El mapa termina a los puntos elegidos ahí; en un servidor dedicado, a los de "
                        "MAX_POINTS (server.cfg)."))
        if mode and self.game_mode() == "CA":
            lv, _title = self.gun_levels()
            if lv:
                from ..language.es import TEXT
                from ..dllpatch import WEAPON_IDS
                L.append("- Arma de cada nivel y muertes que pide: " + ", ".join(
                    f"{TEXT.get(WEAPON_IDS[w], WEAPON_IDS[w])} {k}" for w, k, _r in lv if k and w in WEAPON_IDS) + ".")
                L.append(f"- Gana el que completa todos los niveles ({sum(k for _w, k, _r in lv)} muertes).")
        if teams:
            if len(teams) > 1:
                L.append("Puntos de inicio: " + ", ".join(f"equipo {k}: {v}" for k, v in sorted(teams.items())))
            else:
                L.append(f"Puntos de inicio: {sum(teams.values())}")
        if size:
            L.append(f"Tamaño: {size}")
        if custom:
            L.append("DLL de modo propias: " + ", ".join(custom) + " (el servidor usa las de la carpeta serverdll)")
        from .. import settings
        bots = bool(settings.load().get("bots_zip"))
        if notes.strip():
            L += ["", "Cambios / notas:", notes.strip()]
        L += ["", "Cómo instalarlo:",
              "- Con VToyEditor Plus+: File > Instalar mapa desde zip..., y elegir este zip (no pisa archivos del juego).",
              "- A mano: scns, nfos, texs, keys, hqwavs y lqwavs van dentro de los datos del juego (demo.vpk, que hay que volver a"
              " empaquetar); dll en la carpeta del juego; musica en la carpeta de música del juego.",
              *(["- Bots de TOL Revival: el archivo de data\\dev\\maps va en esa misma carpeta del juego (dónde pueden caminar)."]
                if bots else []),
              "- Servidor dedicado: además, lo que hay en serverdll va en la carpeta del juego del servidor.",
              "", f"Hecho con VToyEditor Plus+ {APP_REV}"]
        return "\n".join(L) + "\n"

    def info_pictures(self) -> list:
        """[(name in the zip, png bytes)]: the map's menu picture (texs/<map>-tbn.tex) and the newest screenshot of it
        (screenshots/<map>_*.png next to demo.vpk), when there are."""
        import io
        out = []
        try:
            t = self.fs.texture(self.preview_name() + ".tex")
            if t is not None:
                from PIL import Image
                b = io.BytesIO()
                Image.fromarray(np.asarray(t.decode(0))).convert("RGB").save(b, "PNG")
                out.append((f"vista_previa_{self.map_stem()}.png", b.getvalue()))
        except Exception:
            pass
        try:
            d = os.path.join(getattr(self, "game_dir", "") or os.getcwd(), "screenshots")
            shots = [os.path.join(d, f) for f in os.listdir(d)
                     if f.lower().startswith(self.map_stem().lower() + "_") and f.lower().endswith(".png")]
            if shots:
                newest = max(shots, key=os.path.getmtime)
                out.append((f"captura_{self.map_stem()}.png", open(newest, "rb").read()))
        except Exception:
            pass
        return out
