"""Lightning that falls on the map (the "Falling lightning" of a storm): a copy of a mode DLL whose scene lets a bolt fall now and
then under the open sky.  A second of sparks on the spot first, then the bolt: a flash, the thunder, a burnt mark on the floor that
smokes and fades; who is next to it is burnt to death as by the flamethrower (nobody gets a point, nor loses one); in Congelados
he is left in the ice.

The code is C (tools/bolt/bolt.c -> assets/bolt.bin, tools/bolt/build.sh) in a new section ".vtoyl", over whatever the DLL has
(weapons, weather); the scene's vtable calls it before the scene's own Run.  The server chooses the place and sends it to
all with a message of the game that nothing in it uses, so every player sees the same bolt.  No other DLL of the game changes.

The same part of the DLL has the tornado (tools/bolt/tornado.c), with the bolts or without them: "tornado" in the settings
(TORNADO; None: none) and "bolts": False for no lightning."""
from __future__ import annotations

import json
import os
import struct
from typing import Optional

from . import dllpatch as D

SEC = b".vtoyl"
SIZE = 0xC000                       # (what it keeps of the bots: 0xB000)
PARAMS = 0x9000
TEXTS = 0x9C00
TORNADO_TEXTS = 0x8C00              # (up to PARAMS: the code ends before)
TAG_AT = 0x9E00                     # TAG, the version, then what strip() puts back; the settings (json) after it
IMPORTS = 0xA000
_TAGS_AT = (TAG_AT, 0x7E00, 0x5E00)      # (versions 6 to 9, and before)
TAG = b"VTOY-BOLT"
VERSION = 12                        # 2: not next to the start points; 3: seen also when demo.vpk has not its picture; 4: without sparks; 5: what it takes off is that much, not four times it, and never the last point; 6: the tornado (one picture, one sound); 7: a sound for each strength, several pictures; 8: up to three at the same time; 9: the giant one; 10: it takes the bots too; 11: two that meet become a stronger one; 12: who comes in late sees it too, the siren
TEXTURE = "vtoy_rayo.tex"
SPARE = "HUMO-03.tex"               # a smoke every player of the game loads: it is always in demo.vpk
NOTES = "vtoy_rayo.txt"             # what patch(notes=True) writes, in the game's folder (its numbers: tools/bolt/bolt.c, note)
SOUNDS = ("vtoy_rayo_aviso", "vtoy_rayo_cae")              # assets/sounds (tools/make_bolt_assets.py)
# every: seconds between bolts, from - to; near: of 100, how many fall near somebody who is outdoors; damage False: only to be seen;
# sparks False: nothing is seen on the spot before it falls, only its sound is heard; starts: metres round each start point where none falls; radius: metres where it kills; hurt: up to where it takes some life off (``most`` next to the first ones); mark: seconds it is seen
DEFAULTS = {"every": [20.0, 40.0], "near": 30, "damage": True, "radius": 2.5, "hurt": 5.0, "most": 60, "warn": 1.0, "mark": 40.0, "first": 8.0, "starts": 6.0, "sparks": True,
            "bolts": True, "tornado": None}
# the tornado.  force: which strengths, 1 to 5, and looks: which pictures (LOOKS) - one of each, by chance, each time; every: seconds from the end of one to
# the next, from - to (0, 0: there is always one); first: to the first one; lasts: seconds; fall: the fall takes life off, by its height;
# more: of 100 times, how many two are born together, and how many three (the rest of them, one);
# giant: of 100 that are born, how many are the giant one, three times as wide as F5, whatever ``force`` says;
# merge: of 100 that are born while there is another one, how many meet it: the stronger of the two takes the other one in and is one strength more (F5: the giant one);
# siren: seconds before the first one of each time is born that a siren is heard all over the map (0: none)
TORNADO = {"force": [3], "looks": ["earth"], "every": [120.0, 180.0], "first": 20.0, "lasts": 40.0, "fall": True, "more": [0, 0], "giant": 0, "merge": 0, "siren": 0}
# its pictures (tools/make_tornado_assets.py) and their colour
LOOKS = {"earth": ("vtoy_tornado.tex", 0x8c7f6c), "gray": ("vtoy_tornado_nube.tex", 0x8f959e), "sand": ("vtoy_tornado_arena.tex", 0xc4a570),
         "water": ("vtoy_tornado_agua.tex", 0x9db4c0), "snow": ("vtoy_tornado_nieve.tex", 0xd4dce6)}
SIREN = "vtoy_sirena"
TORNADO_SOUNDS = ("vtoy_tornado_f1", "vtoy_tornado_f2", "vtoy_tornado", "vtoy_tornado_f4", "vtoy_tornado_f5", "vtoy_tornado_gigante")
# F1 .. F5 and the giant one, as Level in tools/bolt/bolt.h, in metres and metres a second: core (lifted), reach (drawn to it), ring, turn, rise, lift, out, up, soft (of the height
# of the fall, what does not hurt, over the game's own 3.7 m), pull, wide (the funnel), tall, speed, roam; dark: of its colour; its sound: whole up to,
# heard up to (metres); hold: seconds going round
LEVELS = ((1.5, 3.0, 1.2, 7.0, 1.5, 1.6, 7.0, 5.0, 6.0, 1.5, 0.9, 16.0, 3.0, 22.0, 1.10, 6.0, 60.0, 1.0),
          (2.5, 5.0, 2.0, 10.0, 2.0, 3.0, 12.0, 8.0, 4.0, 2.0, 1.5, 24.0, 3.5, 25.0, 1.06, 10.0, 100.0, 2.2),
          (4.0, 8.0, 3.2, 14.0, 2.6, 6.0, 19.0, 11.0, 2.6, 2.8, 2.4, 36.0, 4.0, 28.0, 1.00, 15.0, 140.0, 3.8),
          (6.0, 12.5, 4.6, 18.0, 3.5, 9.5, 24.0, 14.0, 7.0, 3.4, 3.6, 50.0, 4.5, 30.0, 0.90, 22.0, 200.0, 4.6),
          (9.0, 20.0, 6.5, 22.0, 4.5, 14.0, 32.0, 17.0, 1.0, 4.2, 5.5, 70.0, 5.0, 32.0, 0.78, 32.0, 300.0, 5.5),
          (27.0, 40.0, 16.0, 26.0, 7.0, 25.0, 24.0, 20.0, 0.0, 5.0, 16.5, 150.0, 5.0, 30.0, 1.08, 80.0, 700.0, 6.5))
GIANT = len(LEVELS)
_BEFORE_5 = {"radius": 1.5, "hurt": 4.0}                    # what a DLL of before does when it says nothing of it
_SCRIPT = (b"?server@CGame@@0HA", b"?client@CGame@@0HA", b"?mainCharacter@CGame@@0HA", b"?main@CGame@@0HA")      # as in tools/bolt/bolt.h
_KERNEL = (b"?ObjectByName@@YAPBVCObject@@AAVCString@@@Z", b"?ActorGetPosition@@YAAAUvtVector@@H@Z", b"?GetHeight@@YA_NABUvtVector@@AAU1@@Z",
           b"?RemoveRenderObject@@YAXH@Z", D._PACK_IMPORT, b"?AddSprite3D@@YAHAAVCString@@AAUvtVector@@MM@Z", b"?LoadSound@@YAHABVCString@@_NMM@Z",
           b"?ReleaseSound@@YAXH@Z", b"?Play3DSound@@YAXHABUvtVector@@_N@Z")
_CRT = (b"??2@YAPAXI@Z", b"??3@YAXPAX@Z")
_MOVE = (b"?ActorSetPosition@@YAXHAAUvtVector@@@Z", b"?GetHeightMapCollision@@YA_NABUvtVector@@0AAU1@@Z", b"?CheckCollisions@@YA_NHHAAUvtVector@@ABU1@MAAPAVCObject@@@Z",
         b"?GetFps@@YAHXZ", b"?SetSoundPosition@@YAXHABUvtVector@@@Z", b"?SetSoundVolume@@YAXHM@Z", b"?StopSound@@YAXI@Z", b"?SoundIsPlaying@@YA_NH@Z")
_CLIENT = (b"?SendFallMsg@Cliente@@QAE_NAAUFALL_MSG@@@Z",)
_RELAY = (b"?AddSend@Servidor@@QAEXHPAEH_N@Z",)
_OTHERS = (b"?FallMessage@Oponente@@QAEXPAUFALL_MSG@@@Z",)
_WIN = (b"GetTickCount", b"EnterCriticalSection", b"LeaveCriticalSection")
_SERVER = (b"?SendBallMsg@Servidor@@UAEXHH@Z",)
_NOTES = (b"fopen", b"fprintf", b"fclose")
_ORDER = _SCRIPT + _KERNEL + _CRT + _WIN + _SERVER + _NOTES + _MOVE + _CLIENT + _RELAY + _OTHERS


def _assets(*p) -> str:
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", *p)


def code() -> bytes:
    with open(_assets("bolt.bin"), "rb") as f:
        return f.read()


def full(s: Optional[dict]) -> dict:
    """The settings, whole and within what the code takes."""
    r = dict(DEFAULTS, **{k: v for k, v in (s or {}).items() if k in DEFAULTS and v is not None})
    lo, hi = (float(max(2.0, min(3600.0, v))) for v in r["every"])
    r["every"] = [min(lo, hi), max(lo, hi)]
    r["near"], r["damage"] = int(max(0, min(100, r["near"]))), bool(r["damage"])
    r["sparks"] = bool(r["sparks"])
    r["radius"] = float(max(0.5, min(10.0, r["radius"])))
    r["hurt"] = float(max(r["radius"] + 0.1, min(20.0, r["hurt"])))
    r["most"] = int(max(0, min(99, r["most"])))
    r["warn"] = float(max(0.2, min(5.0, r["warn"])))
    r["mark"] = float(max(3.0, min(300.0, r["mark"])))
    r["first"] = float(max(0.5, min(600.0, r["first"])))
    r["starts"] = float(max(0.0, min(50.0, r["starts"])))
    r["bolts"] = bool(r["bolts"])
    r["tornado"] = None if r["tornado"] is None else _full_tornado(r["tornado"])
    return r


def chosen(bolts: Optional[dict], tornado: Optional[dict], storm: bool = True) -> Optional[dict]:
    """The settings for a map with those bolts (None: none; they only fall in a storm) and that tornado (None: none).  None: it has neither."""
    r = full({**(bolts or {}), "bolts": bolts is not None and storm and (bolts or {}).get("bolts", True), "tornado": tornado})
    return r if r["bolts"] or r["tornado"] else None


def _full_tornado(s: dict) -> dict:
    r = dict(TORNADO, **{k: v for k, v in (s or {}).items() if k in TORNADO and v is not None})
    r["force"] = sorted({int(max(1, min(5, f))) for f in r["force"]}) or list(TORNADO["force"])
    r["looks"] = [k for k in LOOKS if k in r["looks"]] or list(TORNADO["looks"])
    lo, hi = (float(max(0.0, min(3600.0, v))) for v in r["every"])
    r["every"] = [min(lo, hi), max(lo, hi)]
    r["first"] = float(max(1.0, min(3600.0, r["first"])))
    r["lasts"] = float(max(12.0, min(300.0, r["lasts"])))
    r["fall"] = bool(r["fall"])
    r["giant"], r["merge"] = (int(max(0, min(100, r[k]))) for k in ("giant", "merge"))
    r["siren"] = int(max(3, min(30, r["siren"]))) if r["siren"] else 0
    three = int(max(0, min(100, r["more"][1])))
    r["more"] = [int(max(0, min(100 - three, r["more"][0]))), three]
    return r


def strengths(tornado: dict) -> list:
    """The strengths that tornado can come with, or grow to when two meet (6: the giant one)."""
    born = ([] if tornado["giant"] >= 100 else tornado["force"]) + ([GIANT] if tornado["giant"] else [])
    return sorted(set(born) | ({min(f + 1, GIANT) for f in born} if tornado["merge"] and sum(tornado["more"]) else set()))


def _spot(data: bytes) -> Optional[int]:
    """Where its TAG is in the file."""
    try:
        sec = D._section(D._PE(bytearray(data)), SEC)
    except (ValueError, struct.error):
        return None
    for at in _TAGS_AT if sec else ():
        if data[sec["ro"] + at:sec["ro"] + at + len(TAG)] == TAG:
            return sec["ro"] + at
    return None


def settings(data: bytes) -> Optional[dict]:
    """The settings of a DLL with falling lightning or a tornado, None: it has neither."""
    o = _spot(data)
    if o is None:
        return None
    try:
        return full({**(_BEFORE_5 if version(data) < 5 else {}), **json.loads(data[o + 64:o + 512].split(b"\0")[0].decode("utf-8"))})
    except ValueError:
        return full(None)


def version(data: bytes) -> int:
    o = _spot(data)
    return -1 if o is None else struct.unpack_from("<I", data, o + 12)[0]


def strip(data: bytes) -> bytes:
    """The DLL as it was before patch() (the same bytes when it has no lightning)."""
    o = _spot(data)
    if o is None:
        return data
    d = bytearray(data)
    rva, size, at, dtor, run = struct.unpack_from("<5I", d, o + 16)
    struct.pack_into("<II", d, D._PE(d).pe + 24 + 104, rva, size)
    struct.pack_into("<II", d, at, dtor, run)
    if not D._drop_section(d, SEC):
        raise ValueError("the lightning of this DLL is not its last part: make the copy again from the game's DLL")
    return bytes(d)


def can_have(data: bytes) -> bool:
    """Is it a mode DLL whose scene this can go into?"""
    try:
        _vtable(strip(data))
        return True
    except (ValueError, struct.error, StopIteration, IndexError):
        return False


def _vtable(data: bytes) -> tuple:
    pe = D._PE(bytearray(data))
    ice = D._section(pe, b".vtoyf")
    if ice:                                                   # over Congelados: its Run and its end after ours
        base = pe.base + ice["va"]
        at = data.find(struct.pack("<II", base + 8, base), pe.secs[1]["ro"], pe.secs[1]["ro"] + pe.secs[1]["rs"])
        if at < 0:
            raise ValueError("the scene's functions were not found in this DLL")
        return at, base + 8, base
    run_va = pe.va_of(D._scene_run(data, pe))
    at = data.find(struct.pack("<I", run_va), pe.secs[1]["ro"], pe.secs[1]["ro"] + pe.secs[1]["rs"])
    if at < 0 or data.count(struct.pack("<I", run_va)) != 1:
        raise ValueError("the scene's functions were not found in this DLL")
    dtor_va = struct.unpack_from("<I", data, at - 4)[0]       # the entry before it: the scene's deleting destructor
    if not pe.secs[0]["va"] <= dtor_va - pe.base < pe.secs[0]["va"] + pe.secs[0]["rs"]:
        raise ValueError("the scene's functions were not found in this DLL")
    return at - 4, dtor_va, run_va


def patch(src: str, dst: str, what: Optional[dict] = None, notes: bool = False) -> dict:
    """``dst``: the mode DLL ``src`` with bolts that fall (made again, when it had them).  -> its settings.
    ``notes``: a copy to look for a fault with; it writes what it does in NOTES."""
    r = full(what)
    with open(src, "rb") as f:
        data = bytearray(strip(f.read()))
    at, dtor_va, run_va = _vtable(bytes(data))
    pe = D._PE(data)
    imp = struct.unpack_from("<II", data, pe.pe + 24 + 104)
    D._add_section(data, SEC, SIZE)
    pe = D._PE(data)
    sec = D._section(pe, SEC)
    base = pe.base + sec["va"]
    blob = bytearray(SIZE)
    c = code()
    assert len(c) <= TORNADO_TEXTS
    blob[:len(c)] = c
    slots = D._imports_with(data, pe, sec, blob, _KERNEL + _MOVE, {"scr": _SCRIPT, "kernel32": _WIN, "msvcrt": _CRT + _NOTES, "mp_cliente": _CLIENT, "+mp_Servidor.dll": _SERVER + _RELAY,
                                                                  "+mp_Oponente.dll": _OTHERS}, limit=0xB000, at=IMPORTS)
    p = PARAMS
    for k, name in enumerate(_ORDER):
        struct.pack_into("<i", blob, p + 4 * k, slots[name] - base)
    p += 4 * len(_ORDER)
    ms = lambda s: int(round(float(s) * 1000))                                                # noqa: E731
    struct.pack_into("<ii5I3fIIfI", blob, p, run_va - base, dtor_va - base, *(ms(v) if r["bolts"] else 0 for v in r["every"]), ms(r["warn"]), ms(r["mark"]), r["near"],
                     r["radius"] * 100, r["hurt"] * 100, float(r["most"]), int(r["damage"]), ms(r["first"]), r["starts"] * 100, int(not r["sparks"]))
    p += 56
    q = TEXTS
    for k, t in enumerate(["texs/" + TEXTURE, *(f"wavs/{n}.wav" for n in SOUNDS), *(f"{d}/{n}.ogg" for n in SOUNDS for d in ("hqwavs", "lqwavs")), TEXTURE, "X-3", "X-4", SPARE,
                           NOTES, "a", "%u %d  %d %d %d %d\n"]):
        struct.pack_into("<i", blob, p + 4 * k, q if t != NOTES or notes else 0)
        blob[q:q + len(t) + 1] = t.encode("ascii") + b"\0"
        q += len(t) + 1
    p += 4 * 14
    w = r["tornado"]
    if w:
        struct.pack_into("<11I", blob, p, sum(1 << (f - 1) for f in w["force"]), ms(w["every"][0]), ms(w["every"][1]), ms(w["first"]), ms(w["lasts"]), int(w["fall"]), *w["more"], w["giant"], w["merge"], ms(w["siren"]))
        struct.pack_into("<6I", blob, p + 44, sum(1 << k for k, n in enumerate(LOOKS) if n in w["looks"]), *(c for _t, c in LOOKS.values()))
        o = TORNADO_TEXTS
        texts = ["texs/" + t if n in w["looks"] else "" for n, (t, _c) in LOOKS.items()]
        used = strengths(w)
        texts += [f"wavs/{n}.wav" if k in used else "" for k, n in enumerate(TORNADO_SOUNDS, 1)]
        texts += [f"{d}/{n}.ogg" if k in used else "" for k, n in enumerate(TORNADO_SOUNDS, 1) for d in ("hqwavs", "lqwavs")]
        texts += [t if w["siren"] else "" for t in (f"wavs/{SIREN}.wav", f"hqwavs/{SIREN}.ogg", f"lqwavs/{SIREN}.ogg")]
        for k, t in enumerate(texts):
            if t:
                struct.pack_into("<i", blob, p + 68 + 4 * k, o)
                blob[o:o + len(t) + 1] = t.encode("ascii") + b"\0"
                o += len(t) + 1
        assert o <= PARAMS
        for k, v in enumerate(LEVELS):
            struct.pack_into("<17fI", blob, p + 68 + 4 * len(texts) + 72 * k, *(x * 100 for x in v[:14]), v[14], v[15] * 100, v[16] * 100, ms(v[17]))
    assert q <= TAG_AT
    j = json.dumps({k: v for k, v in r.items() if v != DEFAULTS[k]}, separators=(",", ":")).encode("utf-8")
    assert len(j) < 448
    blob[TAG_AT:TAG_AT + len(TAG)] = TAG
    struct.pack_into("<6I", blob, TAG_AT + 12, VERSION, *imp, at, dtor_va, run_va)
    blob[TAG_AT + 64:TAG_AT + 64 + len(j)] = j
    data[sec["ro"]:sec["ro"] + SIZE] = blob
    struct.pack_into("<II", data, at, base + 8, base)         # the vtable's end and Run (their .reloc entries move them)
    D._write_dll(dst, data)
    return r


def files(what: Optional[dict] = None) -> list:
    """What the game has to have in demo.vpk for it (paths in data); ``what``: its settings (None: lightning alone)."""
    r = full(what)
    tex = ([TEXTURE] if r["bolts"] else []) + ([LOOKS[k][0] for k in r["tornado"]["looks"]] if r["tornado"] else [])
    snd = (list(SOUNDS) if r["bolts"] else []) + ([TORNADO_SOUNDS[f - 1] for f in strengths(r["tornado"])] + [SIREN] * bool(r["tornado"]["siren"]) if r["tornado"] else [])
    return ["texs/" + t for t in tex] + [f"{d}/{n}.ogg" for n in snd for d in ("hqwavs", "lqwavs")]


def put_files(root: str, what: Optional[dict] = None) -> list:
    """Its textures and its sounds in the game's data.  -> the files."""
    import shutil
    out = []
    for rel in files(what):
        src = _assets("sounds", rel.split("/")[-1]) if rel.endswith(".ogg") else _assets(rel.split("/")[-1])
        dst = os.path.join(root, *rel.split("/"))
        if not os.path.isfile(dst) or open(dst, "rb").read() != open(src, "rb").read():
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(src, dst)
        out.append(dst)
    return out
