"""Carrera Armada (gun game): mp_CarreraArmada.dll is the game's deathmatch DLL asking mp_CArmas.dll for the player's weapons
instead of mp_player.dll; mp_CArmas.dll (made by players of the game, with a compiler of today) gives the weapon of his level.

What mp_CArmas.dll does (read in it): 12 levels, each with a weapon, its rounds and how many kills it takes; the level comes
from the player's points (the sum of the kills of the levels before), and the server's limit of points is always the sum of
all of them (50).  From the second weapon on nobody has anything but that weapon and the knife.  A kill with the knife gives
no point and takes the victim one level down - but in the last level, whose weapon is the knife (a golden one), it counts.
Nobody goes up more than one level at once.

Here: those tables read and changed, and the title of the table of points (the game's own "DEATH MATCH"), in copies: a map's
own pair is mp_CarreraArmada_<map>.dll + mp_CArmas_<map>.dll, each with the other's name in it."""
from __future__ import annotations

import json
import os
import re
import struct
from typing import List, Optional

from . import dllpatch as D
from .freezetag import _bytes, clean_text

MODE, ARMAS = "mp_CarreraArmada.dll", "mp_CArmas.dll"
TITLE = "CARRERA ARMADA"
LEVELS = 12
KNIFE = 2
WEAPONS = (5, 7, 8, 6, 16, 11, 15, 13, 10, 9, 12, KNIFE)      # the ones the mode gives: it is known to work with these
# (weapon, kills, rounds) of each level in the mode as it comes
STOCK = [(5, 3, 50), (7, 4, 30), (8, 4, 20), (6, 5, 210), (16, 5, 120), (11, 5, 50), (15, 2, 10), (13, 5, 20), (10, 5, 20),
         (9, 5, 10), (12, 5, 200), (KNIFE, 2, 0)]
MAX_POINTS = 127                                              # (the server keeps its limit in one byte)
SEC = b".vtoyg"
_TAG = b"VTOY-GUN1"


def _sites(data: bytes) -> dict:
    """File offsets of the tables and of the limit of points in mp_CArmas.dll (ValueError: another DLL)."""
    pe = D._PE(bytearray(data))

    def one(rx: bytes, what: str, n: int = 1) -> list:
        m = list(re.finditer(rx, data, re.S))
        if len(m) != n:
            raise ValueError(f"this is not the {ARMAS} the editor knows ({what})")
        return m

    def at(m) -> int:
        o = D._rva_to_off(pe, struct.unpack("<I", m.group(1))[0] - pe.base)
        if o is None or o + 4 * LEVELS > len(data):
            raise ValueError(f"this is not the {ARMAS} the editor knows (tables)")
        return o
    ids = at(one(rb"\x8b\x1c\x95(....)\x8b\x90\xe0\x01\x00\x00", "weapons")[0])
    rounds = {at(m) for m in one(rb"\x8b\x04\xbd(....)", "rounds", 2)}
    names = at(one(rb"\x8b\x14\xbd(....)\x89\x44\x24\x04", "names")[0])
    kills = {at(m) for m in re.finditer(rb"\x03[\x04\x0c\x14\x1c\x2c\x34\x3c][\x85\x8d\x95\xbd](....)\x83[\xc0\xc1\xc2\xc7]\x01", data, re.S)}
    if len(rounds) != 1 or len(kills) != 1:
        raise ValueError(f"this is not the {ARMAS} the editor knows (tables)")
    lim = [m.start(1) for m in one(rb"\x0f\xb6\x03\x83\xf8(.)\x0f[\x84\x85]", "limit", 2)]
    m = one(rb"\xc7\x44\x24\x08(.)\x00\x00\x00\x89\x44\x24\x04\xc7\x04\x24....\xe8....\xc6\x03(.)\xa1", "limit")[0]
    lim += [m.start(1), m.start(2)]
    return {"ids": ids, "rounds": rounds.pop(), "names": names, "kills": kills.pop(), "limit": lim}


def levels(data: bytes) -> Optional[List[tuple]]:
    """[(weapon, kills, rounds)] of the 12 levels, None: not a mp_CArmas.dll."""
    try:
        s = _sites(data)
    except (ValueError, struct.error):
        return None
    t = [struct.unpack_from(f"<{LEVELS}i", data, s[k]) for k in ("ids", "kills", "rounds")]
    return list(zip(*t))


def check(lv) -> List[tuple]:
    """The levels as numbers; ValueError says what cannot be."""
    lv = [(int(w), int(k), int(r)) for w, k, r in lv]
    if len(lv) != LEVELS:
        raise ValueError(f"the mode has {LEVELS} levels")
    for n, (w, k, r) in enumerate(lv, 1):
        if w not in WEAPONS:
            raise ValueError(f"level {n}: the mode cannot give that weapon")
        if not 0 <= k <= 50 or not 0 <= r <= 999:
            raise ValueError(f"level {n}: 0 to 50 kills, 0 to 999 rounds")
        if w == KNIFE and n < LEVELS and k:
            raise ValueError(f"level {n}: the knife can only be the last level's weapon (before it, a kill with the knife gives no point: "
                             "nobody would go on)")
        if w != KNIFE and k and not r:
            raise ValueError(f"level {n}: without rounds nobody would go on")
    if not lv[-1][1]:
        raise ValueError("the last level needs at least one kill")
    n = sum(k for _w, k, _r in lv)
    if n > MAX_POINTS:
        raise ValueError(f"{n} kills to win: the game counts up to {MAX_POINTS}")
    return lv


def _new_section(data: bytearray, blob: bytes) -> tuple:
    """-> (its VA, its file offset)"""
    D._add_section(data, SEC, (len(blob) + 0xFFF) // 0x1000 * 0x1000)
    pe = D._PE(data)
    sec = D._section(pe, SEC)
    data[sec["ro"]:sec["ro"] + len(blob)] = blob
    return pe.base + sec["va"], sec["ro"]


def patch_armas(src: str, dst: str, lv, mode: str = MODE) -> List[tuple]:
    """``dst``: mp_CArmas.dll ``src`` with those levels, for the mode DLL called ``mode``.  -> the levels."""
    lv = check(lv)
    data = bytearray(open(src, "rb").read())
    s = _sites(bytes(data))
    old = levels(bytes(data))
    word = {w: struct.unpack_from("<I", data, s["names"] + 4 * k)[0] for k, (w, _k, _r) in enumerate(old)}
    for k, (w, n, r) in enumerate(lv):
        struct.pack_into("<i", data, s["ids"] + 4 * k, w)
        struct.pack_into("<i", data, s["kills"] + 4 * k, n)
        struct.pack_into("<i", data, s["rounds"] + 4 * k, r)
        if w in word:                                         # (its name, for the mode's log)
            struct.pack_into("<I", data, s["names"] + 4 * k, word[w])
    for at in s["limit"]:
        data[at] = sum(n for _w, n, _r in lv)
    if mode.lower() != MODE.lower():
        at = data.find(MODE.encode() + b"\0")
        pe = D._PE(data)
        va = pe.va_of(at) if at >= 0 else 0
        m = [x.start(1) for x in re.finditer(rb"\xc7\x04\x24(....)\xff\xd3", bytes(data), re.S) if struct.unpack("<I", x.group(1))[0] == va]
        if at < 0 or len(m) != 1:
            raise ValueError(f"this is not the {ARMAS} the editor knows (the mode's name)")
        base, _ro = _new_section(data, mode.encode("cp1252") + b"\0")
        struct.pack_into("<I", data, m[0], base)              # (its .reloc entry moves it as it did the other)
    D._write_dll(dst, data)
    return lv


_LEN = rb"\x8b\x87(....)\x6b\xc0\x11"


def settings(data: bytes) -> Optional[dict]:
    """{"title", "armas" ("was": the bytes changed)} of a mode DLL changed here, None: as it came."""
    try:
        sec = D._section(D._PE(bytearray(data)), SEC)
    except (ValueError, struct.error):
        return None
    if not sec or data[sec["ro"] + 0x200:sec["ro"] + 0x200 + len(_TAG)] != _TAG:
        return None
    try:
        return json.loads(data[sec["ro"] + 0x210:sec["ro"] + sec["rs"]].split(b"\0")[0].decode("utf-8"))
    except ValueError:
        return None


def armas_of(data: bytes) -> str:
    """The DLL of weapons a Carrera Armada mode DLL asks for ("": it is not one)."""
    r = settings(data)
    if r:
        return r["armas"]
    return ARMAS if ARMAS.lower().encode() + b"\0" in data.lower() else ""


def patch_mode(src: str, dst: str, title: str = TITLE, armas: str = ARMAS) -> dict:
    """``dst``: the mode DLL ``src`` with ``title`` in its table of points (empty: the game's) and asking ``armas`` for the
    weapons.  The title is a text of Main.dll the DLL puts there; its two uses (its length, the text) get ours."""
    title = clean_text(title)[:40]
    data = bytearray(open(src, "rb").read())
    old = settings(bytes(data))
    if old is not None:                                       # a mode DLL with a title of ours already: as it was, first
        for at, was in old["was"]:
            data[at:at + len(was) // 2] = bytes.fromhex(was)
    pe = D._PE(data)
    imp = D._rva_to_off(pe, struct.unpack_from("<I", data, pe.pe + 24 + 104)[0])
    desc = None
    while struct.unpack_from("<I", data, imp + 12)[0]:
        no = D._rva_to_off(pe, struct.unpack_from("<I", data, imp + 12)[0])
        if data[no:data.index(0, no)].decode("latin-1").lower().startswith(ARMAS[:-4].lower()):
            desc = imp
        imp += 20
    if desc is None:
        raise ValueError(f"this is not {MODE}: it does not use {ARMAS}")
    text = _bytes(title) + b"\0"
    blob = bytearray(0x1000)
    r = {"title": title, "armas": armas, "was": [(desc + 12, bytes(data[desc + 12:desc + 16]).hex())]}
    # 0: the title's code; 0x40: a CString (its text's address, its length); 0x50: the text; 0x100: the DLL's name; 0x200: ours
    blob[0x50:0x50 + len(text)] = text
    struct.pack_into("<I", blob, 0x44, len(text))
    blob[0x100:0x100 + len(armas) + 1] = armas.encode("cp1252") + b"\0"
    blob[0x200:0x200 + len(_TAG)] = _TAG
    # call $+5 / pop edx / push eax / lea eax,[edx+text] / lea edx,[edx+cstring] / mov [edx],eax / pop eax / ret
    blob[:22] = b"\xe8\0\0\0\0\x5a\x50\x8d\x82" + struct.pack("<i", 0x50 - 5) + b"\x8d\x92" + struct.pack("<i", 0x40 - 5) + b"\x89\x02\x58"
    blob[22] = 0xC3
    a = b = None
    if title:
        for m in re.finditer(_LEN, bytes(data), re.S):        # (the first of the table is its title)
            v = struct.unpack("<I", m.group(1))[0]
            n = re.compile(rb"\x8d\x97" + re.escape(struct.pack("<I", v - 4)) + rb"\x52\x50", re.S).search(bytes(data), m.end())
            if n and n.start() - m.end() < 0x100:
                a, b = m.start(), n.start()
                break
        if a is None:
            raise ValueError("the title of the table of points was not found in this DLL")
        r["was"] += [(k, bytes(data[k:k + 6]).hex()) for k in (a, b)]
    j = json.dumps(r).encode()
    blob[0x210:0x210 + len(j)] = j
    if old is None:
        base, ro = _new_section(data, bytes(blob))
    else:
        sec = D._section(pe, SEC)
        base = pe.base + sec["va"]
        data[sec["ro"]:sec["ro"] + len(blob)] = blob
    pe = D._PE(data)
    if title:
        data[a:a + 6] = b"\xb8" + struct.pack("<I", len(text)) + b"\x90"
        data[b:b + 6] = b"\xe8" + struct.pack("<i", base - (pe.va_of(b) + 5)) + b"\x90"
    struct.pack_into("<I", data, desc + 12, base - pe.base + 0x100)
    D._write_dll(dst, data)
    return r


def relink(mode: str, armas_src: str) -> str:
    """The copy of a mode DLL at ``mode`` has a new name (its map was renamed): its own mp_CArmas_ copy (``armas_src``) is
    copied beside it under that name too, each with the other's name.  -> the new one's path ("": it uses the common one)."""
    data = bytearray(open(mode, "rb").read())
    r = settings(bytes(data))
    if r is None or r["armas"].lower() == ARMAS.lower():
        return ""
    name = os.path.basename(mode)
    r["armas"] = ARMAS[:-4] + name[len(MODE) - 4:]
    sec = D._section(D._PE(data), SEC)
    j = json.dumps(r).encode()
    for at, room, text in ((0x100, 0x100, r["armas"].encode("cp1252")), (0x210, 0xDF0, j)):
        data[sec["ro"] + at:sec["ro"] + at + room] = text + b"\0" * (room - len(text))
    a = bytearray(open(armas_src, "rb").read())
    sec = D._section(D._PE(a), SEC)
    if not sec:
        raise ValueError(f"{os.path.basename(armas_src)} is not a copy made here")
    word = name.encode("cp1252") + b"\0"
    a[sec["ro"]:sec["ro"] + 0x100] = word + b"\0" * (0x100 - len(word))
    dst = os.path.join(os.path.dirname(mode), r["armas"])
    D._write_dll(dst, a)
    D._write_dll(mode, data)
    return dst
