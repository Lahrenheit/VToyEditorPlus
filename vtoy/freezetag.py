"""Congelados (Freeze Tag) for Torrente Online: a copy of the game's team deathmatch DLL (mp_deathMatchTeam.dll) with its
own rules - who is beaten does not die: he is held in a solid block of ice of his team's colour, with 1 of life; a team mate
that stays next to him breaks it and he gets all his life back; the team whose players are all in the ice loses the round, and
the map ends when a team has won the match's number of rounds.

The rules are C code (tools/freeze/freeze.c -> assets/freezetag.bin, tools/freeze/build.sh) in a new section ".vtoyf"; the
scene's vtable calls it before the scene's own Run, every frame, on every PC and the server.  The server decides: it sends
the life each shot leaves (Servidor::SendHit), and there a life under 1 becomes 1; its own SendRestartMsg / SendReStartAll
bring players back.  The players' PCs show the ice, the words and the sounds.  Nothing else of the game changes: its DLLs
stay as they are."""
from __future__ import annotations

import json
import os
import struct
import unicodedata
from typing import Optional

from . import dllpatch as D

SEC = b".vtoyf"
SIZE = 0x9000
IMPORTS = 0x8000                    # (after everything: the code has all of the first 0x4000)
VIEW = 0x4000                       # what the bots read (tools/freeze/freeze.h)
PARAMS = 0x7000
TEXTS = 0x5000                      # the words, the names of the ice, of the sounds
RULES = 0x6000                      # the rules as the editor reads them (json)
TAG = b"VTOY-FREEZE4"
TAG_AT = 0x6FE0
BASE_DLL = "mp_deathMatchTeam.dll"
NAME = "mp_FreezeTag"               # the mode's DLL, the same for every map with the usual rules: mp_FreezeTag.dll; a map with
STANDARD = NAME + ".dll"            # its own (rules, weapons, weather): mp_FreezeTag_<map>.dll (maps: mp_cont_...)
OLD_NAME = "mp_Congelados"          # (what they were called in 1.0.58 and 1.0.59)
VERSION = 21                        # of the mode: one more with every change of its code, rules or texts (after TAG): of two
#                                     mp_FreezeTag.dll the installer keeps the newer one
BOTS_READ = 7                       # the version BOTS.DLL asks for, the byte after TAG: what it reads (VIEW) stays as it was in that
#                                     one, whatever ours is.  The section has to be at 0x12000 of the DLL, too
PREFIX = "mp_cont_"
# the blocks of ice: each team's in the colour chosen (the red team, 0, and the yellow one, 1); whole, and cracked from
# half the thaw on.  The colours: its darkest part, its body, its light parts, its brightest
ICE = {"amarillo": ((0, 150, 100, 0), (0.45, 252, 196, 18), (0.8, 255, 232, 120), (1, 255, 251, 226)),
       "rojo": ((0, 118, 2, 10), (0.45, 236, 24, 38), (0.8, 255, 138, 146), (1, 255, 240, 242)),
       "azul": ((0, 14, 40, 78), (0.45, 62, 132, 196), (0.8, 165, 215, 245), (1, 242, 251, 255))}


def ice_nfos(colour: str) -> tuple:
    return tuple(f"nfos\\Objetos_vtoy\\hielo_{colour}{x}.NFO" for x in ("", "_roto"))


def ice_texs(colour: str) -> tuple:
    return tuple(f"texs\\vtoy_hielo_{colour}{x}.tex" for x in ("", "_roto"))
# the words of the mode, by their name (tools/freeze/freeze.h has them in this order; an empty one is not said).  {1} .. {4}:
# what the game fills in; {rojo} {amarillo} {verde} {celeste} {blanco}: from there on in that colour
MESSAGES = {
    "frozen": "¡CONGELADO! Que alguien de tu equipo se acerque", "thawed": "¡Descongelado!", "thawing": "Descongelando... {1}",
    "red": "Gana el equipo ROJO: amarillos congelados", "yellow": "Gana el equipo AMARILLO: rojos congelados",
    "draw": "Empate: todos congelados",
    "count": "Congelados: rojos {1} de {2}, amarillos {3} de {4}", 
    "rounds": "",                    # (the table of points shows them; "Rondas: rojo {1}, amarillo {2}", who wants it)
    "rescue": "{1} rescató a {2}", "last": "¡Sos el último! Descongelá a tu equipo",
    "last_red": "Al equipo ROJO le queda uno solo", "last_yellow": "Al equipo AMARILLO le queda uno solo",
    "time_red": "Se acabó el tiempo: gana el equipo ROJO", "time_yellow": "Se acabó el tiempo: gana el equipo AMARILLO",
    "time_draw": "Se acabó el tiempo: empate", "sudden": "¡Muerte súbita! Ya no hay rescates",
    "rescue2": "{1} y {2} rescataron a {3}"}
# the table of points (the key TAB): empty = the game's own words
BOARD = {"title": "CONGELADOS", "team_red": "", "team_yellow": "", "points": "", "deaths": ""}
BLANKS = {"thawing": 1, "count": 4, "rounds": 2, "rescue": 2, "rescue2": 3}      # how many {n} each has
COLOURS = {"rojo": 1, "amarillo": 2, "verde": 3, "celeste": 4, "blanco": 5}      # (the game's own bytes for them)
GLYPHS = set(map(chr, range(0x20, 0x7b))) | set("¡¿Ñáçéíñóú")           # what fontgrande.tex has
SOUNDS = ("vtoy_hielo_congelar", "vtoy_hielo_romper", "vtoy_hielo_cruje")       # assets/sounds (tools/make_ice_sounds.py)
CLOCK = ("ContadorTiempo", "mp_ContadorTiempo.dll")         # the game's own clock of a round (Destroy the Target)
# auto 0: only a team mate gets him out.  rounds: what ends the map on a dedicated server (0: its MAX_POINTS); in a match
# made from the game's menu, the number of points chosen there is the rounds
# (always: those rounds there too, whatever the menu says)
# clock: a round's minutes (0: no clock); together: two mates free him in half the time; creak: every how many seconds the
# ice of a frozen mate is heard (0: never); names: the colour of the frozen in the table of points; size: of the letters
# orbit: who is frozen turns the camera round his ice with the mouse; points / round_points: for the player who freezes a rival
# (a mate: taken off) and for each player of the team that wins a round; rescue_points: for who frees a team mate that a rival froze; shared_points: when two or more do it, for each one of them (all 0: only the
# teams have points, their rounds)
# hold: his mate went away: the seconds a whole thaw takes to be lost (0: at once); sudden: the last seconds of a round, when
# nobody can be freed (0: none; it needs the clock).  shielded: who has just come back can free others while nobody can hurt him (4 s)
DEFAULTS = {"thaw": 5.0, "auto": 0.0, "rounds": 5, "always": False, "radius": 200, "win": 5.0, "no_death": True,
            "ice0": "rojo", "ice1": "amarillo",              # the ice of the red team and of the yellow one
            "clock": 5.0, "together": True, "creak": 8.0, "names": "880000", "size": 20,
            "orbit": True, "points": 1, "round_points": 0, "rescue_points": 2, "shared_points": 1, "hold": 5.0, "sudden": 0, "shielded": False,
            "sounds": SOUNDS, "texts": {}}                   # texts: only the changed ones, of MESSAGES and BOARD
# in the order of tools/freeze/freeze.h
_SCRIPT = (b"?server@CGame@@0HA", b"?client@CGame@@0HA", b"?mainCharacter@CGame@@0HA", b"?main@CGame@@0HA",
           b"?camera@CGame@@0HA", b"?StartAnimation@CAnimation@@QAEXHHI@Z", b"?mouse@CMouse@@2Umouse_info@@A",
           b"?INPUT_ROT_LEFT@CInputDevice@@2_NA", b"?INPUT_ROT_RIGHT@CInputDevice@@2_NA",
           b"?INPUT_ROT_UP@CInputDevice@@2_NA", b"?INPUT_ROT_DOWN@CInputDevice@@2_NA")
_CAMERA = (b"?SetThirdPerson@Camera@@QAEXXZ",)
_KERNEL = (b"?ObjectByName@@YAPBVCObject@@AAVCString@@@Z", b"?ActorGetPosition@@YAAAUvtVector@@H@Z",
           b"?ActorSetPosition@@YAXHAAUvtVector@@@Z", b"?ActorSetVisible@@YAXH_N@Z", b"?ActorSetCollide@@YAXH_N@Z",
           b"?ActorSetHull@@YAXH_N@Z", b"?ActorSetShadow@@YAXH_N@Z",
           b"?AddActor@@YAHPAVCObject@@AAVCString@@AAUvtMatrix@@@Z", b"?RemoveRenderObject@@YAXH@Z", D._PACK_IMPORT,
           b"?ActorSetMotionTime@@YAXHM@Z", b"?LoadSound@@YAHABVCString@@_NMM@Z", b"?ReleaseSound@@YAXH@Z",
           b"?PlaySoundA@@YAXI_N@Z", b"?Play3DSound@@YAXHABUvtVector@@_N@Z", b"?LabelSetColor@@YAXHH@Z",
           b"?LabelChangeText@@YAXHAAVCString@@@Z", b"?LabelSetVisible@@YAXH_N@Z", b"?SpriteSetVisible@@YAXH_N@Z",
           b"?NewObject@@YAPBVCObject@@AAVCString@@0I@Z", b"?vtDeleteObject@@YAXPBVCObject@@@Z", b"?GetTime@@YAMXZ",
           b"?CameraSetPosition@@YAXHAAUvtVector@@@Z", b"?CameraSetLookAt@@YAXHAAUvtVector@@@Z", b"?CameraSetRoll@@YAXHM@Z",
           b"?CameraSetFov@@YAXHM@Z", b"?SetListener@@YAXABUvtVector@@00@Z",
           b"?WorldCheckLineCollision@@YA_NHABUvtVector@@0AAU1@AAV?$CArray@UvtVector@@@@M1@Z",
           b"?GetHeightMapCollision@@YA_NABUvtVector@@0AAU1@@Z", b"?IsPaused@@YA_NXZ",
           b"?CheckCollisions@@YA_NHHAAUvtVector@@ABU1@MAAPAVCObject@@@Z")
_CRT = (b"??2@YAPAXI@Z", b"??3@YAXPAX@Z")
_WIN = (b"GetTickCount", b"EnterCriticalSection", b"LeaveCriticalSection", b"GetModuleFileNameA", b"LoadLibraryA", b"FreeLibrary")
_SERVER = (b"?SendRestartMsg@Servidor@@QAEXH@Z", b"?SendReStartAll@Servidor@@UAEXXZ",
           b"?UpdatePlayerMessages@Servidor@@QAEXXZ",
           b"?SendHit@Servidor@@UAEXHHUvtVector@@0MC_NAAUvtMatrix@@AAU2@@Z", b"?SendDead@Servidor@@UAEXHAAVCString@@C@Z",
           b"?SendMatchInfoMsg@Servidor@@QAEXH@Z")
_CLIENT = (b"?ShowBigMsg@Cliente@@QAEXAAVCString@@HH@Z",)
_ORDER = _SCRIPT + _CAMERA + _KERNEL + _CRT + _WIN + _SERVER + _CLIENT
_RUN_AT = 4 * len(_ORDER)


def code() -> bytes:
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "freezetag.bin"), "rb") as f:
        return f.read()


_RULES_AT = _RUN_AT + 12
_RULES_N = 22                                               # numbers, then where the texts are


def clean_text(t: str, blanks: int = 0) -> str:
    """A text as the game can write it: letters its font does not have become the nearest one ("Á" -> "A")."""
    out, i, t = "", 0, str(t).replace("\n", " ")
    while i < len(t):
        j = t.find("}", i) if t[i] == "{" else -1
        w = t[i + 1:j].strip().lower() if j > 0 else ""
        if w in COLOURS or w.isdigit() and 1 <= int(w) <= blanks:
            out += "{" + w + "}"
            i = j + 1
            continue
        c = t[i]
        if c not in GLYPHS:
            c = next((x for x in unicodedata.normalize("NFD", c) if x in GLYPHS), "")
        out += c
        i += 1
    return out


def shown_length(t: str) -> int:
    """How many letters it takes on the screen (the blanks: 2 each, a name 10)."""
    n, i = 0, 0
    while i < len(t):
        j = t.find("}", i) if t[i] == "{" else -1
        if j > 0:
            n += 2 if t[i + 1:j].isdigit() else 0
            i = j + 1
        else:
            n, i = n + 1, i + 1
    return n


def _bytes(t: str) -> bytes:
    for k in range(1, 5):
        t = t.replace("{%d}" % k, chr(0x10 + k))
    for w, k in COLOURS.items():
        t = t.replace("{%s}" % w, chr(k))
    return t.encode("cp1252")


def full(rules: Optional[dict]) -> dict:
    """``rules`` with what they do not say as usual; their texts cleaned, only the ones that are not the usual."""
    r = dict(DEFAULTS, **{k: v for k, v in (rules or {}).items() if k in DEFAULTS and v is not None})
    usual = {**MESSAGES, **BOARD}
    texts = {k: clean_text(v, BLANKS.get(k, 0)) for k, v in (r["texts"] or {}).items() if k in usual}
    r["texts"] = {k: v for k, v in texts.items() if v != usual[k]}
    s = tuple(str(x or "") for x in tuple(r["sounds"] or ())[:3])
    r["sounds"] = s + SOUNDS[len(s):]
    return r


def _old_settings(data: bytes, o: int) -> Optional[dict]:
    """The rules of the versions before 6 (1.0 to 2.3)."""
    if data[o + 0x3FE0:o + 0x3FEC] == b"VTOY-FREEZE3":
        rules, names, nd = o + 0x3000 + 144, o + 0x3000 + 240, True
    elif data[o + 0x3FE0:o + 0x3FEC] == b"VTOY-FREEZE2":                     # (2.0: he got out by himself; no rounds)
        rules = o + 0x3000 + 4 * 31 + 12
        names, nd = rules + 32 + 4 * 13, True
    elif data[o + 0x2FE0:o + 0x2FEC] == b"VTOY-FREEZE1":                     # (the first ones, 1.0 to 1.2: they died)
        rules, names, nd = o + 0x2000 + 96, o + 0x2000 + 96 + 28 + 36, False
    else:
        return None
    three = data[o + 0x3FE0:o + 0x3FEC] == b"VTOY-FREEZE3"
    th, au, ra, _h, wi, _rp, _tp = struct.unpack_from("<7I", data, rules)
    ice = {}
    for t, d in ((0, "rojo"), (1, "amarillo")):
        q = struct.unpack_from("<i", data, names + 8 * t)[0]
        n = data[o + q:o + q + 80].split(b"\0")[0].decode("latin-1").lower()
        ice[f"ice{t}"] = next((c for c in ICE if n.endswith(f"hielo_{c}.nfo")), d) if nd else d
    if not three and au == 60000:                            # (what the first versions had by default)
        au = 0
    return full({**ice, "thaw": th / 1000.0, "auto": au / 1000.0, "radius": ra, "win": wi / 1000.0,
                 "no_death": bool(struct.unpack_from("<I", data, rules + 28)[0]) if nd else True,
                 "rounds": n if three and (n := struct.unpack_from("<I", data, rules + 32)[0]) != 3 else DEFAULTS["rounds"]})      # (3: the usual then)


def settings(data: bytes) -> Optional[dict]:
    """The rules of a Congelados copy (the keys of DEFAULTS), None: not one."""
    try:
        sec = D._section(D._PE(bytearray(data)), SEC)
    except (ValueError, struct.error):
        return None
    if not sec:
        return None
    o = sec["ro"]
    if data[o + TAG_AT:o + TAG_AT + len(TAG)] != TAG:
        return _old_settings(data, o)
    try:
        return full(json.loads(data[o + RULES:o + TAG_AT].split(b"\0")[0].decode("utf-8")))
    except ValueError:
        return full(None)


def version(data: bytes) -> int:
    """The version of the mode in a DLL (0: from before they had one; -1: it does not play it)."""
    if settings(data) is None:
        return -1
    o = D._section(D._PE(bytearray(data)), SEC)["ro"]
    for at, tag in ((TAG_AT, TAG), (0x3FE0, b"VTOY-FREEZE3")):
        if data[o + at:o + at + len(tag)] == tag:
            v = struct.unpack_from("<I", data, o + at + len(tag))[0]
            return v >> 8 or v                                 # (before 12: the number alone)
    return 0


def strip(data: bytes) -> Optional[bytes]:
    """The DLL a Congelados copy was made from (with what its author had done to it), None: it cannot be told."""
    d = bytearray(data)
    try:
        pe = D._PE(d)
        sec = D._section(pe, SEC)
        if not sec:
            return None
        base = pe.base + sec["va"]
        run_va = pe.va_of(D._scene_run(bytes(d), pe))
        at = d.find(struct.pack("<II", base + 8, base), pe.secs[1]["ro"], pe.secs[1]["ro"] + pe.secs[1]["rs"])
        q = d.find(struct.pack("<i", run_va - base), sec["ro"] + 0x1000, sec["ro"] + sec["rs"])       # (after it: the scene's end)
        if at < 0 or q < 0:
            return None
        dtor_va = base + struct.unpack_from("<i", d, q + 4)[0]
        off = lambda rva: next(s["ro"] + rva - s["va"] for s in pe.secs if s["va"] <= rva < s["va"] + max(s["vs"], s["rs"]))   # noqa: E731
        o = off(struct.unpack_from("<I", d, pe.pe + 24 + 104)[0])
        old, best, i = -1, 0, d.find(d[o:o + 20], 0, sec["ro"])      # the table of before: the same lines, still in its place.  With weather
        while i >= 0:                                         # there are two, the game's and the weather's (longer, the last one): that one.  Until
            n = 0                                             # 1.0.92 it was the game's, and the weather was left without its functions
            while any(d[i + 20 * n + 12:i + 20 * n + 16]) and d[i + 20 * n:i + 20 * n + 20] == d[o + 20 * n:o + 20 * n + 20]:
                n += 1
            if n >= best:
                old, best = i, n
            i = d.find(d[o:o + 20], i + 1, sec["ro"])
        n = 0
        if old < 0 or not pe.secs[0]["va"] <= dtor_va - pe.base < pe.secs[0]["va"] + pe.secs[0]["rs"]:
            return None
        while any(d[old + 20 * n + 12:old + 20 * n + 16]):
            n += 1
        struct.pack_into("<II", d, pe.pe + 24 + 104, pe.va_of(old) - pe.base, 20 * (n + 1))
        struct.pack_into("<II", d, at, dtor_va, run_va)
        d[sec["ro"]:sec["ro"] + sec["rs"]] = bytes(sec["rs"])
        return bytes(d) if D._drop_section(d, SEC) else None
    except (ValueError, struct.error, StopIteration, IndexError):
        return None


def updated(data: bytes, base: Optional[bytes] = None) -> Optional[bytes]:
    """The same Congelados copy (a game's or a server's one) with the mode as it is now: its rules, and the DLL it was made from
    (``base`` when that cannot be told).  None: it cannot be told and there is no ``base``."""
    import os
    import tempfile
    from . import lightning
    r, bolts = settings(data), lightning.settings(data)
    if r is None:
        return None
    try:
        data = lightning.strip(data)                          # (what falls on the map: put back over the new one)
    except ValueError:
        return None
    server = D.imports_of(data, D.SERVER_IMPORT)
    b = strip(data) or base
    if b is None:
        return None
    b = _for_game(b)
    with tempfile.TemporaryDirectory() as d:
        src, dst = os.path.join(d, "a.dll"), os.path.join(d, "b.dll")
        with open(src, "wb") as f:
            f.write(b)
        patch(src, dst, r)
        if bolts is not None:
            lightning.patch(dst, dst, bolts)
        with open(dst, "rb") as f:
            out = f.read()
    return D.server_dll(out) if server else out


def _for_game(data: bytes) -> bytes:
    """A server's copy importing the game's engine again (what dllpatch.server_dll changes)."""
    if not D.imports_of(data, D.SERVER_IMPORT):
        return data
    d = bytearray(data)
    pe = D._PE(d)
    o = D._rva_to_off(pe, struct.unpack_from("<I", d, pe.pe + 24 + 96 + 8)[0])
    while o is not None and struct.unpack_from("<I", d, o + 12)[0]:
        n = D._rva_to_off(pe, struct.unpack_from("<I", d, o + 12)[0])
        if n is None:
            break
        if bytes(d[n:d.index(0, n)]).split(b".")[0].lower() == D.SERVER_IMPORT.lower():
            d[n:n + len(D.SERVER_IMPORT)] = b"vtKernel"
        o += 20
    return bytes(d)


def is_usual(rules: Optional[dict]) -> bool:
    return full(rules) == full(None)


def patch(src: str, dst: str, rules: Optional[dict] = None) -> dict:
    """``dst``: the team deathmatch DLL ``src`` (the game's own) playing Congelados.  -> its rules."""
    r = full(rules)
    if r["ice0"] not in ICE or r["ice1"] not in ICE:
        raise ValueError("the ice can be " + " / ".join(ICE))
    data = bytearray(open(src, "rb").read())
    if b"SceneDeathMatchTeam@@" not in data:
        raise ValueError(f"Congelados (Freeze Tag) is made from the game's {BASE_DLL}")
    pe = D._PE(data)
    if D._section(pe, SEC):
        raise ValueError("this copy plays Congelados already: make it from the game's DLL")
    run = D._scene_run(bytes(data), pe)
    at = data.find(struct.pack("<I", pe.va_of(run)), pe.secs[1]["ro"], pe.secs[1]["ro"] + pe.secs[1]["rs"])
    if at < 0 or data.count(struct.pack("<I", pe.va_of(run))) != 1:
        raise ValueError("the scene's functions were not found in this DLL")
    run_va = pe.va_of(run)
    dtor_va = struct.unpack_from("<I", data, at - 4)[0]       # the entry before it: the scene's deleting destructor
    if not any(s["va"] <= dtor_va - pe.base < s["va"] + s["rs"] for s in pe.secs[:1]):
        raise ValueError("the scene's functions were not found in this DLL")
    D._add_section(data, SEC, SIZE)
    pe = D._PE(data)
    sec = D._section(pe, SEC)
    base = pe.base + sec["va"]
    blob = bytearray(SIZE)
    c = code()
    assert len(c) <= VIEW
    blob[:len(c)] = c
    slots = D._imports_with(data, pe, sec, blob, _KERNEL, {"scr": _SCRIPT, "kernel32": _WIN, "msvcrt": _CRT, "mp_cliente": _CLIENT, "mp_camera": _CAMERA,
                                                           "+mp_Servidor.dll": _SERVER}, limit=SIZE, at=IMPORTS)
    for k, name in enumerate(_ORDER):
        struct.pack_into("<i", blob, PARAMS + 4 * k, slots[name] - base)
    struct.pack_into("<ii", blob, PARAMS + _RUN_AT, run_va - base, dtor_va - base)
    ms = lambda s: int(round(max(0.0, float(s)) * 1000))                                       # noqa: E731
    p = PARAMS + _RULES_AT
    struct.pack_into(f"<{_RULES_N}I", blob, p, max(200, ms(r["thaw"])), ms(r["auto"]), int(max(50, min(2000, r["radius"]))), 150,
                     max(2000, ms(r["win"])), int(bool(r["always"])), sec["va"], int(bool(r["no_death"])), int(max(0, min(99, r["rounds"]))),
                     int(max(0, min(99, round(float(r["clock"]) * 60) / 60.0)) * 60 + 0.5) * 1000, int(bool(r["together"])),
                     ms(r["creak"]), 0xFF000000 | int(str(r["names"]), 16) & 0xFFFFFF, int(max(10, min(32, r["size"]))),
                     int(bool(r["orbit"])), int(max(0, min(20, r["points"]))), int(max(0, min(20, r["round_points"]))), int(max(0, min(20, r["rescue_points"]))), ms(min(60, r["hold"])), ms(min(600, r["sudden"])), int(bool(r["shielded"])), int(max(0, min(20, r["shared_points"]))))
    q = TEXTS
    texts = {**MESSAGES, **BOARD, **r["texts"]}
    for k, t in enumerate([_bytes(texts[x]) for x in (*MESSAGES, *BOARD)] + [x.encode("cp1252") for x in (
            CLOCK + ice_texs(r["ice0"]) + ice_texs(r["ice1"]) + ice_nfos(r["ice0"]) + ice_nfos(r["ice1"])
            + tuple(f"wavs/{n}.wav" for n in r["sounds"]) + tuple(f"{d}/{n}.ogg" for n in r["sounds"] for d in ("hqwavs", "lqwavs")))]):
        if t:                                                 # (an empty text: 0, not said)
            struct.pack_into("<i", blob, p + 4 * _RULES_N + 4 * k, q)
            blob[q:q + len(t) + 1] = t + b"\0"
            q += len(t) + 1
    j = json.dumps({k: v for k, v in r.items() if v != DEFAULTS[k]}, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if q > RULES or len(j) >= TAG_AT - RULES:
        raise ValueError("the texts of Congelados are too long")
    blob[RULES:RULES + len(j)] = j
    blob[TAG_AT:TAG_AT + len(TAG) + 4] = TAG + struct.pack("<I", VERSION << 8 | BOTS_READ)
    data[sec["ro"]:sec["ro"] + SIZE] = blob
    struct.pack_into("<II", data, at - 4, base + 8, base)     # the vtable's end and Run (their .reloc entries move them)
    D._write_dll(dst, data)
    return r


# ------------------------------------------------------------------------------------------------ the blocks of ice
def ice_picture(colour: str, cracked: bool, n: int = 512):
    """The ice's picture (n x n RGBA, drawn here): cloudy, streaked and with bubbles, brighter to its rims; its cracks."""
    import numpy as np
    rng = np.random.default_rng(11)
    fy, fx = np.meshgrid(np.fft.fftfreq(n), np.fft.fftfreq(n), indexing="ij")

    def noise(e, sx=1.0, sy=1.0):
        a = np.real(np.fft.ifft2(np.fft.fft2(rng.standard_normal((n, n))) / np.maximum(np.hypot(fx * sx, fy * sy), 1.0 / n) ** e))
        return (a - a.min()) / np.ptp(a)
    cloud, streak, fine = noise(1.9), noise(1.5, 0.35, 2.2), noise(1.0)          # (the streaks go across)
    ridge = np.clip(1 - np.abs(noise(1.9) - 0.5) * 34, 0, 1) * np.clip(noise(1.7) * 2.2 - 0.9, 0, 1)      # veins
    yy, xx = np.mgrid[0:n, 0:n] / (n - 1.0)
    edge = np.minimum(np.minimum(xx, 1 - xx), np.minimum(yy, 1 - yy)) + (fine - 0.5) * 0.05
    rim = np.clip(1 - edge / 0.10, 0, 1) ** 1.6
    lum = 0.10 + 0.42 * streak ** 2 + 0.38 * cloud ** 2 + 0.12 * fine + 0.45 * ridge + 0.75 * rim
    for _ in range(170):                                   # bubbles
        x, y, q = rng.random() * n, (0.25 + 0.6 * rng.random()) * n, 0.8 + 2.2 * rng.random() ** 3
        x0, y0 = int(x), int(y)
        sub = np.s_[max(0, y0 - 8):y0 + 9, max(0, x0 - 8):x0 + 9]
        lum[sub] += 0.7 * np.exp(-((xx[sub] * (n - 1) - x) ** 2 + (yy[sub] * (n - 1) - y) ** 2) / (q * q))
    crack = np.zeros((n, n))
    if cracked:
        halo = np.zeros((n, n))

        def go(x, y, a, w, left):
            while left > 0 and 0 <= x < n and 0 <= y < n:
                a += rng.normal(0, 0.22)
                x, y, left = x + np.cos(a) * 2, y + np.sin(a) * 2, left - 2
                x0, y0 = int(x), int(y)
                sub = np.s_[max(0, y0 - 14):y0 + 15, max(0, x0 - 14):x0 + 15]
                d2 = (xx[sub] * (n - 1) - x) ** 2 + (yy[sub] * (n - 1) - y) ** 2
                crack[sub] = np.maximum(crack[sub], np.exp(-d2 / (w * w)))
                halo[sub] = np.maximum(halo[sub], 0.30 * np.exp(-d2 / (30.0 * w)))
                if rng.random() < 0.02 and w > 0.8:
                    go(x, y, a + rng.choice((-1, 1)) * rng.uniform(0.5, 1.1), w * 0.7, left * 0.6)
        for cx, cy in ((0.34, 0.27), (0.68, 0.62)):
            for k in range(7):
                go(cx * n, cy * n, k * 2 * np.pi / 7 + rng.normal(0, 0.25), 1.9, n * rng.uniform(0.3, 0.6))
            lum += 0.5 * np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / 0.0022)
        lum = lum + halo
        crack = np.clip(crack, 0, 1)
    lum = np.clip(lum, 0, 1)
    ramp = ICE[colour]
    rgba = np.zeros((n, n, 4), np.uint8)
    white = np.maximum(crack, 0)
    for c in range(3):
        v = np.interp(lum, [q[0] for q in ramp], [q[c + 1] for q in ramp])
        rgba[..., c] = v * (1 - white) + 252 * white
    rgba[..., 3] = 255 * np.clip(0.24 + 0.58 * lum ** 1.5 + 0.55 * white, 0, 0.93)       # seen through, the player inside
    return rgba


def ice_model(tex: str):
    """A rough block of ice round a standing player (cm, his feet at 0): its corners cut off and uneven, a skirt of
    frozen drops at its foot; drawn from inside too."""
    import numpy as np
    from . import nfobuild as nb
    rng = np.random.default_rng(3)
    # rings of 8 points (a square with its corners cut), from the floor up: (height, half side, cut)
    rings = [(-6, 60, 21), (7, 55, 18), (24, 51, 14), (75, 49, 13), (135, 50, 14), (181, 47, 15), (194, 37, 15)]
    P = []
    for k, (h, a, c) in enumerate(rings):
        ring = [(a, -a + c), (a, a - c), (a - c, a), (-a + c, a), (-a, a - c), (-a, -a + c), (-a + c, -a), (a - c, -a)]
        P.append([(x + rng.normal(0, 1.8), h + rng.normal(0, 2.0 if 0 < k else 0), z + rng.normal(0, 1.8)) for x, z in ring])
    P = np.array(P, float)
    pos, nrm, uv, tri = [], [], [], []

    def face(pts, uvs):
        pts = np.array(pts, float)
        c = np.cross(pts[1] - pts[0], pts[2] - pts[0])
        c /= max(np.linalg.norm(c), 1e-9)
        mid = pts.mean(0) - np.array([0, 95.0, 0])
        if c @ mid < 0:
            c = -c
        for side in (1, -1):
            k = len(pos)
            pos.extend(pts); nrm.extend([c * side] * len(pts)); uv.extend(uvs)
            g = np.cross(pts[1] - pts[0], pts[2] - pts[0]) @ c > 0
            for q in range(1, len(pts) - 1):
                tri.append((k, k + q, k + q + 1) if g == (side > 0) else (k, k + q + 1, k + q))
    around = np.array([0, 0.22, 0.25, 0.47, 0.5, 0.72, 0.75, 0.97, 1.0]) * 2.0      # the picture twice round
    top = rings[-1][0]
    for k in range(len(rings) - 1):
        for q in range(8):
            r2 = (q + 1) % 8
            v0, v1 = 1 - (rings[k][0] + 6) / (top + 6), 1 - (rings[k + 1][0] + 6) / (top + 6)
            a, b, c, d = P[k][q], P[k][r2], P[k + 1][r2], P[k + 1][q]
            u0, u1 = around[q], around[q + 1]
            face([a, b, c], [(u0, v0), (u1, v0), (u1, v1)])
            face([a, c, d], [(u0, v0), (u1, v1), (u0, v1)])
    peak = P[-1].mean(0) + (3, 4, -2)
    for q in range(8):
        a, b = P[-1][q], P[-1][(q + 1) % 8]
        face([a, b, peak], [(0.5 + a[0] / 110, 0.5 + a[2] / 110), (0.5 + b[0] / 110, 0.5 + b[2] / 110), (0.5, 0.5)])
    f = lambda a: np.array(a, np.float32)                                                      # noqa: E731
    return nb.Model([nb.ModelMaterial("hielo", tex, alpha=True, color=(220, 235, 255))],
                    [nb.ModelPart("hielo", f(pos), f(nrm), f(uv), np.array(tri, int), np.zeros(len(tri), int))])


_MADE = set()                                               # (files made by this program since it was opened)


def make_ice(root: str, rules: Optional[dict] = None) -> list:
    """The blocks of ice of both teams (``rules``: ice0, ice1) in the game's data, made here:
    nfos/Objetos_vtoy/hielo_<colour>.NFO, _roto.NFO and texs/vtoy_hielo_*.tex; and its sounds.  -> the files."""
    import shutil
    from . import nfobuild as nb
    from .tex import Texture
    r = full(rules)
    out = []
    for colour in dict.fromkeys((r["ice0"], r["ice1"])):
        for k, rel in enumerate(ice_nfos(colour)):
            name = ice_texs(colour)[k].split("\\")[-1][:-4]
            tex, nfo = os.path.join(root, "texs", name + ".tex"), os.path.join(root, *rel.split("\\"))
            if not os.path.isfile(tex) or tex not in _MADE:      # (an older version's colours were duller)
                os.makedirs(os.path.dirname(tex), exist_ok=True)
                Texture.from_rgba(ice_picture(colour, bool(k)), None, mipmaps=True).save(tex)
            if not os.path.isfile(nfo) or nfo not in _MADE:
                nb.save(ice_model(name), nfo)
            _MADE.update((tex, nfo))
            out += [nfo, tex]
    for n in dict.fromkeys(r["sounds"]):                     # freezing, the ice when it breaks, and when it creaks
        src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "sounds", n + ".ogg")
        for d in ("hqwavs", "lqwavs"):
            dst = os.path.join(root, d, n + ".ogg")
            if n in SOUNDS and (not os.path.isfile(dst) or os.path.getsize(dst) != os.path.getsize(src)):
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copyfile(src, dst)
            if n and os.path.isfile(dst):                    # (another sound, chosen by the map's author: if it is there)
                out.append(dst)
    return out
