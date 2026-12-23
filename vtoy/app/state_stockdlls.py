"""The standard DLLs of the game modes: a copy of them kept by the editor, and putting them back when something replaced one in
the game's folder (or the server's).  Mixin of EditorState.

The copies live in ``vtoy_dlls/`` next to the game data: ``game/`` (comun/bin/release of the game), ``server/`` (the server's),
and ``replaced/`` (what a restore took out).  mp_FreezeTag.dll needs no copy: the editor makes it from the team deathmatch one."""
from __future__ import annotations

import os
import shutil
from typing import List, Optional, Sequence

from .. import dllpatch, freezetag, gamemode

FOLDERS = ("game", "server")
_CHANGED = (b".vtoyw", b".vtoyz", b".vtoyr", b".vtmm", b".vtrn")         # sections the editor adds to its copies for a map


def standard_names() -> List[str]:
    """The mode DLLs of the game, of Carrera Armada and of Congelados, as the game's folder writes them."""
    return list(gamemode.STOCK_MODE_NAMES) + ["mp_DestroyTheGothic.dll", "mp_CarreraArmada.dll", "mp_CArmas.dll", freezetag.STANDARD]


def not_standard(name: str, data: bytes, where: str = "game") -> str:
    """Why this file cannot be the standard ``name`` ('' when nothing says so)."""
    try:
        pe = dllpatch._PE(bytearray(data))
        secs = {s["name"] for s in pe.secs}
    except Exception:
        return "it is not a DLL"
    if where == "game" and dllpatch.imports_of(data, dllpatch.SERVER_IMPORT):
        return "it is the server's copy"
    if name.lower() == freezetag.STANDARD.lower():
        r = freezetag.settings(data)
        return "" if r is not None and freezetag.is_usual(r) and not secs & set(_CHANGED) else "it is not the usual Congelados"
    if freezetag.SEC in secs:
        return "it plays Congelados"
    if secs & set(_CHANGED):
        return "it is a copy the editor made for a map"
    try:
        if not all(dllpatch.weapon_groups(data)) or any(dllpatch.weapon_choice(data)) or any(dllpatch.weapon_sets(data)):
            return "its weapons were changed"
    except Exception:
        pass
    return ""


def _read(path: str) -> Optional[bytes]:
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError:
        return None


class StockDllOps:
    def std_dlls_dir(self, where: str = "") -> str:
        return os.path.join(os.path.dirname(os.path.abspath(self.fs.root)), "vtoy_dlls", where).rstrip("/\\")

    def std_dlls_folder(self, where: str) -> str:
        """The folder of the installation that ``where`` ('game' / 'server') names; '' when it is not there or not chosen."""
        g = self.client_dll_dir()
        if where == "game":
            return g
        s = self.server_dll_dir()
        return "" if not s or (g and os.path.normcase(os.path.abspath(s)) == os.path.normcase(os.path.abspath(g))) else s

    def _std_saved(self, where: str, name: str) -> Optional[bytes]:
        """The standard ``name`` for that folder: the copy kept, or the one the editor makes (mp_FreezeTag.dll)."""
        if name.lower() != freezetag.STANDARD.lower():
            return _read(os.path.join(self.std_dlls_dir(where), name))
        try:
            p = self.standard_freeze_dll()
            return _read(p if where == "game" else self.write_server_dll(p))
        except (OSError, ValueError):
            return None

    def std_dlls_status(self) -> List[dict]:
        """[{'where', 'name', 'state', 'why', 'saved'}], state: 'ok' (as the copy kept), 'changed' (another file), 'missing' (gone
        from the folder; there is a copy), 'newer' (mp_FreezeTag.dll of a newer editor), 'unsaved' (no copy yet) or 'bad' (no
        copy, and what is there is not the standard one: ``why``).  What is neither there nor saved is left out."""
        out = []
        for where in FOLDERS:
            folder = self.std_dlls_folder(where)
            if not folder:
                continue
            for name in standard_names():
                now, kept, why = _read(os.path.join(folder, name)), self._std_saved(where, name), ""
                freeze = name.lower() == freezetag.STANDARD.lower()
                if now is None and kept is None:
                    continue
                if now is None:
                    state = "missing"
                elif kept is None:
                    why = not_standard(name, now, where)
                    state = "bad" if why else "unsaved"
                elif now == kept:
                    state = "ok"
                elif freeze and freezetag.version(now) > freezetag.VERSION:
                    state = "newer"
                else:
                    state, why = "changed", not_standard(name, now, where)
                out.append({"where": where, "name": name, "state": state, "why": why, "saved": kept is not None})
        return out

    def save_standard_dlls(self, replace: bool = False) -> str:
        """Keep a copy of the standard mode DLLs of the game (and of the server, when its folder is chosen).  One that is not
        the standard one is left out, and a copy already kept stays unless ``replace``."""
        new, same, kept, bad = [], 0, [], []
        for where in FOLDERS:
            folder = self.std_dlls_folder(where)
            if not folder:
                continue
            for name in standard_names()[:-1]:                       # (mp_FreezeTag.dll: made here)
                data = _read(os.path.join(folder, name))
                if data is None:
                    continue
                dst = os.path.join(self.std_dlls_dir(where), name)
                old = _read(dst)
                label = name if where == "game" else f"{name} ({where})"
                if old == data:
                    same += 1
                    continue
                why = not_standard(name, data, where)
                if why:
                    bad.append(f"{label}: {why}")
                    continue
                if old is not None and not replace:
                    kept.append(label)
                    continue
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with open(dst + ".tmp", "wb") as f:
                    f.write(data)
                os.replace(dst + ".tmp", dst)
                new.append(label)
        if not (new or same or kept or bad):
            raise ValueError("the game's mode DLLs were not found: pick the game folder")
        msg = f"standard mode DLLs: {len(new)} saved, {same} already saved ({self.std_dlls_dir()})"
        if kept:
            msg += "; the game has another file, the copy kept was not touched: " + ", ".join(kept)
        if bad:
            msg += "; NOT saved, not the standard ones: " + "; ".join(bad)
        return msg

    def restore_standard_dlls(self, rows=None) -> str:
        """Put the standard DLLs back in the folder: ``rows`` of std_dlls_status, or every one that is changed or missing
        (a missing mp_FreezeTag.dll only when asked for by name).  What was there goes to vtoy_dlls/replaced."""
        every = rows is None
        done, failed = [], []
        for r in (self.std_dlls_status() if every else rows):
            if every and (r["state"] not in ("changed", "missing")
                          or r["state"] == "missing" and r["name"].lower() == freezetag.STANDARD.lower()):
                continue
            label = r["name"] if r["where"] == "game" else f"{r['name']} ({r['where']})"
            data, folder = self._std_saved(r["where"], r["name"]), self.std_dlls_folder(r["where"])
            if data is None or not folder:
                failed.append(f"{label}: there is no copy of it")
                continue
            dst = os.path.join(folder, r["name"])
            try:
                self._put_dll(dst, data, r["where"])
                done.append(label)
            except OSError as e:
                failed.append(f"{label}: {e.strerror or e} (close the game and the server, and try again)")
        if not done and not failed:
            return "standard mode DLLs: nothing to put back"
        msg = f"standard mode DLLs: {len(done)} put back" + (": " + ", ".join(done) if done else "")
        if failed:
            msg += "; NOT put back: " + "; ".join(failed)
        return msg

    # ----------------------------------------------------------------------------------- every copy of Congelados there is
    def freeze_copies(self) -> List[dict]:
        """[{'where', 'name', 'version', 'state'}] of the DLLs that play Congelados in the game's folder and in the server's,
        whatever their name.  state: 'ok' (the mode as it is now), 'old', 'newer' (of a newer editor) or 'unknown' (old, and the
        DLL it was made from cannot be told)."""
        out = []
        for where in FOLDERS:
            folder = self.std_dlls_folder(where)
            if not folder or not os.path.isdir(folder):
                continue
            for name in sorted(os.listdir(folder), key=str.lower):
                if not name.lower().endswith(".dll"):
                    continue
                data = self._freeze_copy(os.path.join(folder, name))
                v = freezetag.version(data) if data else -1
                if v < 0:
                    continue
                state = "ok" if v == freezetag.VERSION else "newer" if v > freezetag.VERSION else "old"
                if state == "old" and freezetag.strip(data) is None and self._freeze_base(name, data) is None:
                    state = "unknown"
                out.append({"where": where, "name": name, "version": v, "state": state})
        return out

    @staticmethod
    def _freeze_copy(path: str) -> Optional[bytes]:
        """The DLL when it has the section of the mode (without reading the others whole)."""
        try:
            with open(path, "rb") as f:
                head = f.read(4096)
                sec = freezetag.SEC if isinstance(freezetag.SEC, bytes) else str(freezetag.SEC).encode()
                return head + f.read() if sec.rstrip(b"\0") in head else None
        except OSError:
            return None

    def _freeze_base(self, name: str, data: bytes) -> Optional[bytes]:
        """What a copy that does not tell it was made from: only mp_FreezeTag.dll is known, the game's team deathmatch."""
        if name.lower() != freezetag.STANDARD.lower():
            return None
        src = self.find_game_dll(freezetag.BASE_DLL)
        base = _read(src) if src else None
        return base if base and freezetag.settings(base) is None else None

    def update_freeze_copies(self, rows: Optional[Sequence[dict]] = None) -> str:
        """Bring the old copies of Congelados (``rows`` of freeze_copies, or all) up to date: each keeps its rules and what the
        DLL it was made from had.  What was there goes to vtoy_dlls/replaced."""
        done, failed = [], []
        for r in (self.freeze_copies() if rows is None else rows):
            if r["state"] in ("ok", "newer"):
                continue
            label = r["name"] if r["where"] == "game" else f"{r['name']} ({r['where']})"
            dst = os.path.join(self.std_dlls_folder(r["where"]), r["name"])
            try:
                data = self._freeze_copy(dst)
                new = freezetag.updated(data, self._freeze_base(r["name"], data)) if data else None
                if new is None or freezetag.settings(new) != freezetag.settings(data) or freezetag.version(new) != freezetag.VERSION:
                    failed.append(f"{label}: the DLL it was made from cannot be told; convert the map again")
                    continue
                self._put_dll(dst, new, r["where"])
                done.append(label)
            except OSError as e:
                failed.append(f"{label}: {e.strerror or e} (close the game and the server, and try again)")
            except ValueError as e:
                failed.append(f"{label}: {e}")
        if not done and not failed:
            return "Congelados: every copy is up to date"
        msg = f"Congelados: {len(done)} copies updated" + (": " + ", ".join(done) if done else "")
        return msg + ("; NOT updated: " + "; ".join(failed) if failed else "")

    def _put_dll(self, dst: str, data: bytes, where: str) -> None:
        """Write a DLL of the installation; the one that was there goes to vtoy_dlls/replaced."""
        try:
            if os.path.isfile(dst) and _read(dst) != data:
                out = os.path.join(self.std_dlls_dir("replaced"), where)
                os.makedirs(out, exist_ok=True)
                shutil.copyfile(dst, os.path.join(out, os.path.basename(dst)))
            with open(dst + ".vtoytmp", "wb") as f:
                f.write(data)
            os.replace(dst + ".vtoytmp", dst)
        except OSError:
            try:
                os.remove(dst + ".vtoytmp")
            except OSError:
                pass
            raise
