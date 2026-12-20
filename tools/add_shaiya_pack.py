"""Adds the Christmas and Halloween decorations of Shaiya's holiday maps (.SMOD models + .dds textures) to the
editor's seasonal pack (vtoy/assets/xmas), next to the ones made by build_xmas_pack.py (nothing of those is touched).

    python3 tools/add_shaiya_pack.py "<...>/Holiday Maps/Christmas/Entity" [out folder]

Each model keeps Shaiya's ground as its 0 (a tombstone goes a little into the floor, balloons float).
.SMOD (Shaiya static model): 10 floats (centre, radius, box min, box max), then per texture: name, vertices (position,
normal, colour, uv: 36 bytes), triangles (uint16 x3); then a collision mesh (box, count, vertices, triangles).
Shaiya's units are metres (x100 = cm); its triangles turn the other way round (the engine shows the -cross side).
The Halloween maps (.wld) only name their models (pumpkins, candles...): those files are not in the maps' folder.
"""
from __future__ import annotations

import json
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import numpy as np
from PIL import Image

from vtoy import nfobuild as nb
from build_xmas_pack import write_tex, save_entry  # noqa: E402  (same folder)

VDT = np.dtype([("pos", "<f4", 3), ("nrm", "<f4", 3), ("col", "<u4"), ("uv", "<f4", 2)])


def parse_smod(data: bytes) -> list:
    """[(texture name, vertices, triangles)] of a .SMOD."""
    o = 40
    nt = struct.unpack_from("<I", data, o)[0]; o += 4
    out = []
    for _ in range(nt):
        ln = struct.unpack_from("<I", data, o)[0]; o += 4
        name = data[o:o + ln].split(b"\0")[0].decode("latin-1"); o += ln
        nv = struct.unpack_from("<I", data, o)[0]; o += 4
        v = np.frombuffer(data, VDT, nv, o).copy(); o += nv * VDT.itemsize
        nf = struct.unpack_from("<I", data, o)[0]; o += 4
        f = np.frombuffer(data, "<u2", nf * 3, o).reshape(-1, 3).astype(np.int64); o += nf * 6
        if len(f) and int(f.max()) >= nv:
            raise ValueError("bad triangle")
        out.append((name, v, f))
    return out


XM, HW = "Christmas (models)", "Halloween (models)"
# key: (label, group, [(file, variant label)], height cm or None (x100))
MODELS = {
    "sh_xmas_tree_big": ("Shaiya: big Christmas tree with a star (a square's)", XM, [("Tree/Xmas_Tree.SMOD", "")], 700),
    "sh_xmas_tree_deco": ("Shaiya: tree trunk with ribbons and lights", XM, [("Tree/Xmas_tree01a.SMOD", "")], 350),
    "sh_xmas_tree_socks": ("Shaiya: tree with ribbons and a star", XM, [("Tree/Xmas_tree01b.SMOD", "")], 340),
    "sh_xmas_tree_giant": ("Shaiya: giant tree trunk with ribbons and lights", XM, [("Tree/christmas_ob_tree.SMOD", "")], 800),
    "sh_snowman_muffler": ("Shaiya: snowman with a cap and a shovel", XM, [("Shape/Xmas_snowman2_01.SMOD", "")], None),
    "sh_snowman_hat": ("Shaiya: snowman with a broom", XM, [("Shape/Xmas_snowman2_02.SMOD", "")], None),
    "sh_snowman_hat_arms": ("Shaiya: snowman with a top hat", XM, [("Shape/Xmas_snowman2_03.SMOD", "")], None),
    "sh_snowman_arms": ("Shaiya: snowman with a mitten", XM, [("Shape/Xmas_snowman2_04.SMOD", "")], None),
    "sh_snowman_tall": ("Shaiya: snowman with a pitchfork", XM, [("Shape/Xmas_snowman3_01.SMOD", "")], None),
    "sh_snowman_tall_hat": ("Shaiya: tall snowman with a top hat", XM, [("Shape/Xmas_snowman3_02.SMOD", "")], None),
    "sh_snowman_tall_hat2": ("Shaiya: snowman with a Santa hat", XM, [("Shape/Xmas_snowman3_03.SMOD", "")], None),
    "sh_snowman_tall_hat3": ("Shaiya: snowman with a Santa hat 2", XM, [("Shape/Xmas_snowman3_04.SMOD", "")], None),
    "sh_snowman_giant": ("Shaiya: giant snowman with a cap and a shovel", XM, [("Shape/Xmas_snowmanL01.SMOD", "")], None),
    "sh_snowman_giant_hat": ("Shaiya: giant snowman with a top hat", XM, [("Shape/Xmas_snowmanL02.SMOD", "")], None),
    "sh_snowman_giant_hat2": ("Shaiya: giant snowman with a Santa hat", XM, [("Shape/Xmas_snowmanL03.SMOD", "")], None),
    "sh_sleigh": ("Shaiya: sleigh", XM, [("Shape/Xmas_sleigh01a.SMOD", "colour 1"), ("Shape/Xmas_sleigh01b.SMOD", "colour 2"),
                                        ("Shape/Xmas_sleigh010c.SMOD", "colour 3"), ("Shape/Xmas_sleigh01d.SMOD", "colour 4")], None),
    "sh_gifts_1": ("Shaiya: presents on the floor 1", XM, [("Shape/Xmas_Gift_01.SMOD", "")], None),
    "sh_gifts_2": ("Shaiya: presents on the floor 2", XM, [("Shape/Xmas_Gift_02.SMOD", "")], None),
    "sh_gifts_3": ("Shaiya: presents on the floor 3", XM, [("Shape/Xmas_Gift_03.SMOD", "")], None),
    "sh_gifts_4": ("Shaiya: presents on the floor 4", XM, [("Shape/Xmas_Gift_04.SMOD", "")], None),
    "sh_gift_pile_1": ("Shaiya: pile of presents 1", XM, [("Shape/Xmas_gift_L01.SMOD", "")], None),
    "sh_gift_pile_2": ("Shaiya: pile of presents with a teddy bear", XM, [("Shape/Xmas_gift_L02.SMOD", "")], None),
    "sh_gift_pile_3": ("Shaiya: pile of presents 3", XM, [("Shape/Xmas_gift_L03.SMOD", "")], None),
    "sh_present_bear": ("Shaiya: Santa's sack with a teddy bear (red)", XM, [("Tree/Xmas_presentpack.SMOD", "")], None),
    "sh_present_red": ("Shaiya: Santa's sack (red)", XM, [("Tree/Xmas_presentpack01.SMOD", "")], None),
    "sh_present_green": ("Shaiya: Santa's sack (green)", XM, [("Tree/Xmas_presentpack03.SMOD", "")], None),
    "sh_present_stack": ("Shaiya: Santa's sack with a teddy bear (green)", XM, [("Tree/Xmas_presentpack04.SMOD", "")], None),
    "sh_bell": ("Shaiya: bell with a bow", XM, [("Shape/Xmas_bell.SMOD", "")], None),
    "sh_hanging_deco": ("Shaiya: Christmas wreath 1", XM, [("Shape/Xmas_deco01.SMOD", "")], None),
    "sh_sock_1": ("Shaiya: Christmas sock (red)", XM, [("Shape/Xmas_socks01a.SMOD", "")], None),
    "sh_sock_2": ("Shaiya: Christmas sock (green)", XM, [("Shape/Xmas_socks01b.SMOD", "")], None),
    "sh_sock_3": ("Shaiya: Christmas sock (pink)", XM, [("Shape/Xmas_socks01c.SMOD", "")], None),
    "sh_ornament_1": ("Shaiya: Christmas wreath 2", XM, [("Tree/Xmas_hangerdeco01a.SMOD", "")], None),
    "sh_ornament_2": ("Shaiya: Christmas wreath 3", XM, [("Tree/Xmas_hangerdeco01b.SMOD", "")], None),
    "sh_ornament_3": ("Shaiya: Christmas wreath 4", XM, [("Tree/Xmas_hangerdeco01c.SMOD", "")], None),
    "sh_mistletoe": ("Shaiya: poinsettia", XM, [("Tree/Xmas_mistletoe01b.SMOD", "")], None),
    "sh_candy_stick_1": ("Shaiya: candy cane with a bow 1", XM, [("Tree/Xmas_stick01a.SMOD", "")], None),
    "sh_candy_stick_2": ("Shaiya: candy cane with a bow 2", XM, [("Tree/Xmas_stick01b.SMOD", "")], None),
    "sh_star": ("Shaiya: Christmas star", XM, [("Grass/Xmas_Star.SMOD", "")], None),
    "sh_poinsettia": ("Shaiya: Merry Christmas sign (flat)", XM, [("Grass/Xmas_Flower_01.SMOD", "")], None),
    "sh_ribbon": ("Shaiya: bow with a bell (flat)", XM, [("Grass/Xmas_Ribon_01.SMOD", "")], None),
    "sh_garland_line": ("Shaiya: hanging garland (vertical)", XM, [("Grass/Xmas_Line01.SMOD", "")], None),
    "sh_balloon": ("Shaiya: Christmas balloons", XM, [("Building/christmas_balloon.SMOD", "")], None),
    "sh_balloon_big": ("Shaiya: Christmas balloons (big)", XM, [("Building/christmas_balloon_big.SMOD", "")], None),
    "sh_santa_hat_1": ("Shaiya: reindeer head (brown)", XM, [("Shape/christmas_hat01.SMOD", "")], None),
    "sh_santa_hat_2": ("Shaiya: reindeer head (pink)", XM, [("Shape/christmas_hat02.SMOD", "")], None),
    "sh_santa_hat_1_big": ("Shaiya: giant reindeer head (brown)", XM, [("Shape/christmas_hat01_big.SMOD", "")], None),
    "sh_santa_hat_2_big": ("Shaiya: giant reindeer head (pink)", XM, [("Shape/christmas_hat02_big.SMOD", "")], None),
    "sh_christmas_arch": ("Shaiya: Christmas arch of candy canes (17 m)", XM, [("Building/christmas_door.SMOD", "")], None),
    "sh_garland_long": ("Shaiya: long garland with decorations", XM, [("Grass/christmas_ob01.SMOD", "")], None),
    "sh_wall_deco_socks": ("Shaiya: hanging Christmas socks", XM, [("Grass/christmas_ob02.SMOD", "")], None),
    "sh_tree_base": ("Shaiya: base of a Christmas tree", XM, [("Shape/Xmas_Treedown.SMOD", "")], None),
    "sh_banner_flags": ("Shaiya: banner of little flags (flat)", XM, [("Grass/r1_trade_christmas01.SMOD", "")], None),
    "sh_banner_snowflakes": ("Shaiya: snowflakes (flat)", XM, [("Grass/r1_trade_christmas02.SMOD", "")], None),
    "sh_banner_balloons": ("Shaiya: big snowflake (flat)", XM, [("Grass/r1_trade_christmas02_01.SMOD", "")], None),
    "sh_floor_snowflakes": ("Shaiya: snowflakes on the floor", XM, [("Grass/r1_trade_christmas_down.SMOD", "")], None),
    "sh_snow_patch_big": ("Shaiya: patch of snow (big, flat)", XM, [("Grass/snow_plane_a.SMOD", "")], None),
    "sh_snow_patch": ("Shaiya: patch of snow (flat)", XM, [("Grass/snow_plane_b.SMOD", "1"), ("Grass/snow_plane_c.SMOD", "2")], None),
    "sh_tombstone_1": ("Shaiya: tombstone 1", HW, [("Shape/tombstone_01.SMOD", "")], None),
    "sh_tombstone_2": ("Shaiya: tombstone 2", HW, [("Shape/tombstone_02.SMOD", "")], None),
    "sh_tombstone_3": ("Shaiya: tombstone 3", HW, [("Shape/tombstone_03.SMOD", "")], None),
    "sh_tombstone_stone": ("Shaiya: stone tomb", HW, [("Shape/L_L1_Tombstone.SMOD", "")], None),
}


def find_ci(folder: str, name: str) -> str:
    low = name.lower()
    for f in os.listdir(folder):
        if f.lower() == low:
            return os.path.join(folder, f)
    return ""


def load_model(root: str, rel: str, tex_name):
    """(Model, [(texture name, RGBA)]) of one .SMOD, in cm, standing on its 0, visible side = -cross."""
    d, f = os.path.split(rel)
    path = find_ci(os.path.join(root, d), f)
    parts = parse_smod(open(path, "rb").read())
    mats, mparts, pics, seen = [], [], [], {}
    for k, (tname, v, tri) in enumerate(parts):
        stem = os.path.splitext(tname)[0]
        if stem.lower() not in seen:
            tp = find_ci(os.path.join(root, "Texture"), stem + ".dds") or find_ci(os.path.join(root, "Texture"), stem + ".tga")
            rgba = np.asarray(Image.open(tp).convert("RGBA"), np.uint8)
            alpha = bool((rgba[..., 3] < 128).mean() > 0.002)
            seen[stem.lower()] = len(mats)
            mats.append(nb.ModelMaterial(f"m{len(mats)}", tex_name(stem), alpha=alpha))
            pics.append((tex_name(stem), nb.bleed_alpha(rgba) if alpha else rgba))
        mi = seen[stem.lower()]
        q = v["pos"].astype(np.float64)[tri]
        tri = tri[np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1) > 1e-9]   # no zero-area ones
        if not len(tri):
            continue
        mparts.append(nb.ModelPart(f"p{k}", v["pos"].astype(np.float64) * 100.0, v["nrm"].astype(np.float64),
                                   v["uv"].astype(np.float64), nb.orient(v["pos"].astype(np.float64), v["nrm"].astype(np.float64), tri[:, [0, 2, 1]]),
                                   np.full(len(tri), mi, np.int64)))   # (some Shaiya triangles are wound the other way)
    m = nb.merge([nb.Model(mats, mparts)], recenter=False)
    lo, hi = m.bounds()                     # the middle of x / z at 0; the height as in Shaiya (its 0 is the ground:
    c = np.array([(lo[0] + hi[0]) / 2, 0.0, (lo[2] + hi[2]) / 2])   # tombstones go into it, balloons float)
    for p in m.parts:
        p.pos = p.pos - c
    m.boxes = [m.bounds()]
    return m, pics


def main():
    src = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "vtoy",
                                                             "assets", "xmas")
    texdir = os.path.join(out, "tex")
    idx_path = os.path.join(out, "index.json")
    entries = json.load(open(idx_path, encoding="utf-8")) if os.path.isfile(idx_path) else {}
    for k in [k for k in entries if k.startswith("sh_")]:            # this script's own entries are made again
        del entries[k]
    done_tex = {os.path.splitext(f)[0] for f in os.listdir(texdir)} if os.path.isdir(texdir) else set()
    os.makedirs(texdir, exist_ok=True)
    short = {}

    def tex_name(t):
        if t.lower() in short:
            return short[t.lower()]
        s = "sh_" + "".join(c if c.isalnum() or c in "_-" else "_" for c in t.lower())
        s = s[:27]
        base, k = s, 2
        while s in short.values():
            s = base[:24] + f"_{k}"; k += 1
        short[t.lower()] = s
        return s
    for key, (label, group, files, height) in MODELS.items():
        variants = []
        for rel, vlabel in files:
            m, pics = load_model(src, rel, tex_name)
            if height:
                lo, hi = m.bounds()
                m = nb.scaled(m, height / max(hi[1] - lo[1], 1e-6))
            variants.append((vlabel, m, pics))
        # variants share the first one's geometry (same model, other textures)
        g0 = variants[0][1]
        for _, mv, _ in variants[1:]:
            if sum(len(p.tris) for p in mv.parts) != sum(len(p.tris) for p in g0.parts):
                raise ValueError(f"{key}: the variants are not the same model")
        save_entry(out, key, label, group, variants, ", ".join(os.path.basename(r) for r, _ in files), entries, texdir,
                   done_tex)
        print("ok", key, entries[key]["size"], entries[key]["triangles"], len(variants))
    with open(idx_path, "w", encoding="utf-8") as f:
        json.dump(entries, f, indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
