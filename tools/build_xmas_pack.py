"""Builds the Christmas models that come with the editor (vtoy/assets/xmas) from the original packs:
GoldSrc models (.mdl v10: xmas_mapping.zip, christmas_models.7z, snowman_4a132.zip) and Source models (.mdl v44 + .vvd
+ .vtx + .vtf: xmas_pack_6.zip, models_kit/xmas).

    python3 tools/build_xmas_pack.py <folder with the unpacked packs> [out folder]

Every model gets a sensible size for Torrente (cm), stands on its 0 (the middle of its bottom) and keeps its own
textures (written as the game's .tex, at most 512 px).  The presents of the Source pack are a box and its ribbons put
together, in the 5 wrapping papers of the pack (variants).
"""
from __future__ import annotations

import glob
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import numpy as np
from PIL import Image

from vtoy import nfobuild as nb
from vtoy.tex import Texture

PAPERS = ["paper 1 (red, stars)", "paper 2 (cream, Noel)", "paper 3 (green and red dots)", "paper 4 (yellow, stars)",
          "paper 5 (light green)"]

# key: (label, [GoldSrc .mdl file name], height in cm)
GOLDSRC = {
    "xm_tree_baubles": ("Christmas tree with baubles and a star", ["c4-christmastree.mdl", "christmas_tree_1.mdl"], 220),
    "xm_tree_small": ("Small Christmas tree", ["c4-christmastree2.mdl"], 160),
    "xm_tree_lowpoly": ("Christmas tree (simple)", ["christmas_tree_2.mdl"], 300),
    "xm_tree_snowy": ("Snowy fir tree", ["snow_tree.mdl"], 350),
    "xm_snowman_shovel": ("Snowman with a shovel", ["frost_man.mdl"], 160),
    "xm_snowman_tophat": ("Snowman with a top hat", ["sneeuwman.mdl"], 180),
    "xm_snowman_santa": ("Snowman with a Santa hat", ["snowman.mdl"], 170),
    "xm_snowman_scarf": ("Snowman with scarf and gloves", ["troublesome_snowman.mdl"], 170),
    "xm_candy_cane": ("Candy cane", ["lekstok.mdl"], 120),
    "xm_sleigh": ("Santa's sleigh", ["traineau_2.mdl"], 115),
    "xm_present_blue": ("Present: blue and yellow, red ribbon", ["present1.mdl", "present_1.mdl"], 60),
    "xm_present_green": ("Present: green, gold bow", ["present_2.mdl"], 55),
    "xm_present_white": ("Present: white, blue ribbon", ["present_3.mdl"], 55),
    "xm_santa_hat": ("Santa hat", ["santahat.mdl"], 0),
    "xm_santa_hat_tall": ("Santa hat (tall)", ["santahat_2.mdl"], 0),
}

BOX = 0.45                                    # the Source presents: 64 units -> 73 cm
# key: (label, [(Source model, skin; None = the paper of the variant)], scale or height, papers)
SOURCE = {
    "xm_gift_bow": ("Present: square, bow", [("giftbox64x64", None), ("giftbox64x64_ribbon_butterfly", None)], BOX, True),
    "xm_gift_curly": ("Present: square, curly ribbon", [("giftbox64x64", None), ("giftbox64x64_ribbon_curly", None)], BOX, True),
    "xm_gift_berries": ("Present: square, flowers and berries",
                        [("giftbox64x64", None), ("giftbox64x64_ribbon_special", 0)], BOX, True),
    "xm_gift_tall_flower": ("Present: tall, flower and card",
                            [("giftbox64x128h", None), ("giftbox64x128h_ribbon_flower", 0), ("giftbox64x128h_ribbon_tag", 1)],
                            BOX, True),
    "xm_gift_tall_ribbon": ("Present: tall, diagonal ribbon and card",
                            [("giftbox64x96h", None), ("giftbox64x96h_ribbon_diagonal", 0), ("giftbox64x96h_ribbon_tag", 1)],
                            BOX, True),
    "xm_gift_long": ("Present: long, white bow and card",
                     [("giftbox64x128w", None), ("giftbox64x128w_ribbon_special", 0), ("giftbox64x128w_ribbon_tag", 1)],
                     BOX, True),
    "xm_gift_medium": ("Present: medium, white flower and card",
                       [("giftbox96x96", None), ("giftbox96x96_ribbon_special", 0), ("giftbox96x96_ribbon_tag", 1)], BOX, True),
    "xm_gift_big_bow": ("Present: big, bow", [("giftbox128x128", None), ("giftbox128x128_ribbon_butterfly", None)], BOX, True),
    "xm_gift_big_curly": ("Present: big, curly ribbon", [("giftbox128x128", None), ("giftbox128x128_ribbon_curly", None)],
                          BOX, True),
    "xm_gift_big_flowers": ("Present: big, flowers", [("giftbox128x128", None), ("giftbox128x128_ribbon_special", 0)], BOX, True),
    "xm_gift_small_curly": ("Small present: curly ribbon", [("giftbox_mini_quad", None), ("giftbox_mini_ribbon_curly", None)],
                            BOX * 1.6, True),
    "xm_gift_small_berries": ("Small present: berries", [("giftbox_mini_quad", None), ("giftbox_mini_ribbon_speciala", 0)],
                              BOX * 1.6, True),
    "xm_gift_small_bow": ("Small present: white bow", [("giftbox_mini_quad", None), ("giftbox_mini_ribbon_specialb", 0)],
                          BOX * 1.6, True),
    "xm_gift_octagon": ("Small present: octagonal box", [("giftbox_mini_octo", None)], BOX * 1.6, True),
    "xm_gift_round": ("Small present: round box", [("giftbox_mini_round", None)], BOX * 1.6, True),
    "xm_gift_tiny": ("Tiny present", [("giftbox_nano", 0)], BOX * 1.6, False),
    "xm_teddy": ("Teddy bear with a Santa hat", [("xmas_teddybear", 0)], ("h", 45), False),
    "xm_tree_decorated": ("Decorated Christmas tree (garlands, lights)", [("xmastree_mini", 0)], ("h", 190), False),
    "xm_tree_decorated_big": ("Big decorated Christmas tree (a square's)", [("xmastree", 0)], ("h", 450), False),
}


# part 2 (Christmas / Halloween maps: GoldSrc and Source, also the models inside a Source map's .bsp)
# key: (label, group, model file, height cm (0: as it is), extra: {"rot": (axis, deg), "scale": f})
XM, HW, PR = "Christmas (models)", "Halloween (models)", "Props (Christmas and Halloween maps)"
EXTRA = {
    "xm_fir_tree": ("Fir tree", XM, "sapin.mdl", 257, {}),
    "xm_tree_white_star": ("White Christmas tree with a star", XM, "tree_noleaves2xmas3.mdl", 400, {}),
    "xm_tree_needles": ("Christmas tree (needles)", XM, "xmas_tree.mdl", 220, {}),
    "xm_star": ("Christmas star", XM, "xmas_star.mdl", 40, {"rot": ("x", -90)}),
    "xm_bauble_blue": ("Bauble (blue)", XM, "xmas_decko_blue.mdl", 25, {}),
    "xm_bauble_red": ("Bauble (red)", XM, "xmas_decko_red.mdl", 25, {}),
    "xm_bauble_silver": ("Bauble (silver)", XM, "xmas_decko_silver.mdl", 25, {}),
    "xm_wreath": ("Christmas wreath (for a wall or door)", XM, "sm_wreath_r.mdl", 0, {}),
    "xm_balloons": ("Balloons", XM, "ch_balloon01.mdl", 0, {}),
    "xm_truck": ("Christmas truck", XM, "mack_christmas3.mdl", 0, {}),
    "hw_balloons": ("Pumpkin balloons", HW, "halloween_a_pumpkin-balloon01.mdl", 250, {}),
    "hw_pumpkin_giant": ("Giant jack-o'-lantern (smiling)", HW, "halloween_a_pumpkin01.mdl", 120, {}),
    "hw_pumpkin_giant2": ("Giant jack-o'-lantern (grinning)", HW, "halloween_a_pumpkin02.mdl", 120, {}),
    "hw_pumpkin_small": ("Jack-o'-lantern (small)", HW, "halloween_a_pumpkin01_s.mdl", 35, {}),
    "hw_pumpkin_small2": ("Jack-o'-lantern (small, grinning)", HW, "halloween_a_pumpkin02_s.mdl", 35, {}),
    "hw_pumpkin_cut": ("Carved pumpkin (triangle eyes)", HW, "halloween_a_pumpkin03.mdl", 60, {}),
    "hw_pumpkin_cut_small": ("Carved pumpkin (small)", HW, "halloween_a_pumpkin03_s.mdl", 35, {}),
    "hw_pumpkin_heap": ("Heap of pumpkins", HW, "dm_dovleci.mdl", 150, {}),
    "hw_cauldron": ("Witch's cauldron", HW, "dm_cazan.mdl", 100, {}),
    "hw_skeleton": ("Glowing skeleton", HW, "dm_schelete.mdl", 175, {}),
    "hw_skeleton_lying": ("Skeleton lying down", HW, "skeleton_meat.mdl", 0, {}),
    "hw_spider": ("Giant spider", HW, "giant_spider.mdl", 150, {}),
    "hw_hanged": ("Hanged body", HW, "trup1.mdl", 230, {}),
    "hw_hanged2": ("Hanged body 2", HW, "trup3.mdl", 230, {}),
    "hw_dead_dog": ("Dead dog", HW, "doglott.mdl", 0, {}),
    "hw_arm": ("Bloody arm", HW, "rock_gibs_hand.mdl", 0, {}),
    "hw_leg": ("Bloody leg", HW, "rock_gibs_leg.mdl", 0, {}),
    "hw_fist": ("Bloody fist", HW, "rock_gibs_fist.mdl", 0, {}),
    "hw_tree_dead": ("Dead tree", HW, "derevce03.mdl", 450, {}),
    "hw_tree_bare": ("Bare tree", HW, "tree_noleaves.mdl", 600, {}),
    "hw_tree_bare2": ("Bare tree 2", HW, "tree_noleaves2.mdl", 600, {}),
    "hw_bush": ("Dry bush", HW, "chapel_trees01.mdl", 0, {}),
    "hw_bush_low": ("Dry shrub (low)", HW, "chapel_trees03.mdl", 0, {}),
    "hw_bush_wide": ("Dry bush (wide)", HW, "chapel_trees04.mdl", 0, {}),
    "hw_flag_red": ("Flag on a pole (red)", HW, "dm_steag.mdl", 400, {}),
    "hw_flag_blue": ("Flag on a pole (blue)", HW, "dm_steag2.mdl", 400, {}),
    "hw_logs": ("Pile of logs", HW, "dm_busteni.mdl", 90, {}),
    "hw_fence_barbed": ("Barbed wire fence", HW, "halloween_wirefence01.mdl", 250, {}),
    "hw_fence_barbed_long": ("Barbed wire fence (long)", HW, "halloween_wirefence02.mdl", 250, {}),
    "hw_barrier": ("Concrete barrier", HW, "halloween_b_barrier01.mdl", 90, {}),
    "hw_barrier_painted": ("Concrete barrier (painted)", HW, "halloween_b_barrier03.mdl", 90, {}),
    "hw_barrier_painted2": ("Concrete barrier (painted, broken)", HW, "halloween_b_barrier03_01.mdl", 90, {}),
    "hw_barrier_broken": ("Concrete barrier (broken)", HW, "halloween_b_barrier04.mdl", 90, {}),
    "hw_hummer": ("Hummer", HW, "halloween_hummer.mdl", 0, {}),
    "pr_bus": ("Bus", PR, "bg_bus.mdl", 0, {}),
    "pr_broken_wall": ("Broken wall", PR, "brokenwall01.mdl", 0, {}),
    "pr_scrapped_car": ("Scrapped car", PR, "car_scrapped.mdl", 0, {}),
    "pr_fusebox": ("Fuse box with pipes (wall)", PR, "halloween_fusebox01.mdl", 0, {}),
    "pr_rubble": ("Rubble", PR, "rubble_set.mdl", 0, {}),
    "pr_streetlight": ("Street light", PR, "ze_streetlight.mdl", 0, {}),
    "pr_sofa": ("Sofa", PR, "2msoffa2.mdl", 0, {}),
    "pr_armchair": ("Armchair", PR, "armchair02.mdl", 0, {}),
    "pr_leather_chair": ("Leather armchair", PR, "vamp_leather_chair.mdl", 0, {}),
    "pr_faucet": ("Faucet", PR, "bathroom_faucet.mdl", 0, {}),
    "pr_projector": ("Projector", PR, "beamer.mdl", 0, {}),
    "pr_bookcase": ("Bookcase", PR, "bookcase_cod4_01.mdl", 0, {}),
    "pr_bookcases": ("Office cabinets", PR, "bookcases_office.mdl", 0, {}),
    "pr_cafe_table": ("Cafe table with chairs", PR, "cafe_table.mdl", 0, {}),
    "pr_car": ("Car", PR, "car2.mdl", 0, {}),
    "pr_police_car": ("Police car", PR, "car_police_white2.mdl", 0, {}),
    "pr_office_chair": ("Office chair", PR, "chair10.mdl", 0, {}),
    "pr_stool": ("Bar stool", PR, "chair_stool2.mdl", 0, {}),
    "pr_copier": ("Copy machine", PR, "copy_machine3.mdl", 0, {}),
    "pr_van": ("Van (white)", PR, "crbr_furgon.mdl", 0, {}),
    "pr_fan": ("Ceiling fan", PR, "fan02.mdl", 0, {}),
    "pr_fbi_van": ("FBI van", PR, "fbi_van_fix.mdl", 0, {}),
    "pr_swat_van": ("SWAT van", PR, "swatvan_final.mdl", 0, {}),
    "pr_coffee_maker": ("Coffee maker", PR, "me3_coffeemaker.mdl", 0, {}),
    "pr_potted_plant": ("Potted plant", PR, "plant_potted.mdl", 0, {}),
    "pr_table_things": ("Bottles and cups", PR, "table_stuff.mdl", 0, {}),
    "pr_toilet": ("Toilet", PR, "toilet.mdl", 0, {}),
    "pr_trash_can": ("Trash can", PR, "trash_trashcan.mdl", 0, {}),
    "pr_microwave": ("Microwave", PR, "zps_microcln.mdl", 0, {}),
    "pr_printer": ("Printer", PR, "zps_printer.mdl", 0, {}),
}


# decorations taken out of the maps (.bsp): key -> (label, map .bsp, texture, how, extra)
#   how: "card" a picture standing up at the size the map draws it; "strip" lights / garlands, several repeats long;
#        "piece" the map's own 3D piece drawn with that texture.  extra: glow (black -> see-through), width (cm),
#        repeats, size (biggest side, cm)
DM = "Decorations from maps (signs, graffiti, lights)"
ZM, DH, AS = "zm_fg_perfect_halloween.bsp", "de_halloween2026.bsp", "cs_assault_halloween_cso.bsp"
C25 = "cs_office_christmas25_b4.bsp"
BSPDECO = {
    "bd_pennants_halloween": ("Halloween pennant garland", ZM, "{hallo_decal01", "strip", {"repeats": 2}),
    "bd_pumpkin_row": ("Row of pumpkins (sticker)", ZM, "{hallo_decal02", "card", {}),
    "bd_lights_icicle_orange": ("Orange icicle lights", ZM, "halloweenlights", "strip", {"glow": True, "repeats": 2}),
    "bd_tree_autumn": ("Autumn tree (flat)", ZM, "{Maf03", "card", {"width": 450}),
    "bd_tree_green": ("Tree (flat)", ZM, "{Maf04", "card", {"width": 450}),
    "bd_tree_green2": ("Tree 2 (flat)", ZM, "{Maf05", "card", {"width": 450}),
    "bd_tree_green3": ("Tree 3 (flat)", ZM, "{new_strom03", "card", {"width": 450}),
    "bd_sign_merry_christmas": ("Poster: Merry Christmas, Happy New Year", C25, "ad_poster1", "card", {}),
    "bd_neon_seasons": ("Neon sign: Season's greetings", C25, "+1hk_xmas04", "card", {"glow": True}),
    "bd_merry_christmas_cat": ("Poster: Merry Christmas everyone (cat)", C25, "christmas_cat", "card", {}),
    "bd_picture_cat_santa": ("Picture: cat with a Santa hat", C25, "hl_christmas", "card", {}),
    "bd_let_it_snow": ("Poster: Let it snow", C25, "let_it_snow", "card", {}),
    "bd_snow_cute": ("Poster: I am snow cute", C25, "snow_cute", "card", {}),
    "bd_lights_red": ("String of lights (red)", C25, "lightiki_krasny", "strip", {"glow": True, "repeats": 3}),
    "bd_lights_blue": ("String of lights (blue)", C25, "lightiki_sinie", "strip", {"glow": True, "repeats": 3}),
    "bd_lights_green": ("String of lights (green)", C25, "lightiki_zeleny", "strip", {"glow": True, "repeats": 3}),
    "bd_lights_white": ("String of lights (white dots)", C25, "cxwallxmas02", "strip", {"glow": True, "repeats": 3}),
    "bd_lights_glow": ("Glowing lights (orange)", C25, "static_xmas06", "strip", {"glow": True, "repeats": 2}),
    "bd_tinsel_gold": ("Gold tinsel garland", C25, "{hk_xmas03", "strip", {"repeats": 3}),
    "bd_flags_garland": ("Garland of little flags", C25, "{flagki", "strip", {"repeats": 3}),
    "bd_dove_merry_christmas": ("Sign: Merry Christmas (dove)", C25, "{hk_xmas05", "card", {"width": 200}),
    "bd_wreath_flat": ("Wreath with a red bow (flat)", C25, "{kranz", "card", {}),
    "bd_snowy_forest": ("Snowy forest (backdrop)", C25, "{fp-snowforest", "card", {"width": 600}),
    "bd_picture_sleigh": ("Picture: Santa's sleigh and the moon", C25, "picture12xmas", "card", {}),
    "bd_picture_santa": ("Picture: Santa Claus", C25, "picture18xmas", "card", {}),
    "bd_picture_pinecones": ("Picture: pine cones in the snow", C25, "picture7xmas", "card", {}),
    "bd_poster_mickey": ("Poster: Mickey and Minnie Christmas", C25, "poster_big3", "card", {}),
    "bd_poster_cozy": ("Poster: Have a cozy Christmas", C25, "poster_big4", "card", {}),
    "bd_poster_candy_cane": ("Poster: candy cane", C25, "poster_big1", "card", {}),
    "bd_poster_die_hard": ("Movie poster: Die Hard", C25, "movie_poster1", "card", {}),
    "bd_poster_home_alone": ("Movie poster: Home Alone", C25, "movie_poster2", "card", {}),
    "bd_poster_grinch": ("Movie poster: The Grinch", C25, "movie_poster3", "card", {}),
    "bd_xmas_tree_brush": ("Christmas tree (from cs_office_christmas)", C25, "christmastree", "piece", {"size": 300}),
}


def find(root: str, name: str):
    low = name.lower()
    for p in glob.glob(os.path.join(root, "**", "*"), recursive=True):
        if os.path.basename(p).lower() == low:
            return p
    return None


def write_tex(rgba: np.ndarray, path: str) -> None:
    a = np.asarray(rgba, np.uint8)
    w, h = a.shape[1], a.shape[0]

    def p2(v):
        v = max(4, min(int(v), 512))
        lo = 1 << (v.bit_length() - 1)
        return lo if v - lo < lo else lo * 2 if lo * 2 <= 512 else lo
    W, H = p2(w), p2(h)
    if (W, H) != (w, h):
        a = np.array(Image.fromarray(a, "RGBA").resize((W, H), Image.LANCZOS), np.uint8)
    Texture.from_rgba(a, None, mipmaps=True).save(path)


def save_entry(out: str, key: str, label: str, group: str, variants, height_note: str, entries: dict, texdir: str,
               done_tex: set) -> None:
    """variants: [(variant label, Model, pics)]; the geometry of the first, the texture names of each."""
    base = variants[0][1]
    part = base.parts[0] if len(base.parts) == 1 else None
    if part is None:
        P = np.concatenate([p.pos for p in base.parts]); N = np.concatenate([p.nrm for p in base.parts])
        U = np.concatenate([p.uv for p in base.parts]); offs = np.cumsum([0] + [len(p.pos) for p in base.parts])[:-1]
        T = np.concatenate([p.tris + o for p, o in zip(base.parts, offs)]); M = np.concatenate([p.mat for p in base.parts])
    else:
        P, N, U, T, M = part.pos, part.nrm, part.uv, part.tris, part.mat
    np.savez_compressed(os.path.join(out, key + ".npz"), pos=P.astype(np.float32), nrm=N.astype(np.float32),
                        uv=U.astype(np.float32), tris=np.asarray(T, np.int32), mat=np.asarray(M, np.int16))
    vlist = []
    for vlabel, m, pics in variants:
        names = []
        for mat in m.materials:
            names.append(mat.texture)
        vlist.append({"label": vlabel, "textures": names})
        for tname, rgba in pics:
            if tname not in done_tex:
                write_tex(rgba, os.path.join(texdir, tname + ".tex"))
                done_tex.add(tname)
    entries[key] = {"label": label, "group": group, "alpha": [bool(mt.alpha) for mt in base.materials],
                    "variants": vlist, "size": [round(float(x), 1) for x in (base.bounds()[1] - base.bounds()[0])],
                    "triangles": int(len(T)), "source": height_note}


def rename_textures(m, pics, prefix_map):
    """Texture names of the game: xm_<name> (at most 27 letters, unique)."""
    out = []
    for mat in m.materials:
        mat.texture = prefix_map(mat.texture)
    for t, rgba in pics:
        out.append((prefix_map(t), rgba))
    return out


def fit(model, target):
    if isinstance(target, tuple):
        lo, hi = model.bounds()
        return nb.scaled(model, target[1] / max(hi[1] - lo[1], 1e-6))
    return nb.scaled(model, target)


def main():
    src = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "vtoy",
                                                             "assets", "xmas")
    texdir = os.path.join(out, "tex")
    os.makedirs(texdir, exist_ok=True)
    for f in glob.glob(os.path.join(out, "*.npz")) + glob.glob(os.path.join(texdir, "*.tex")):
        os.remove(f)
    entries, done_tex, short = {}, set(), {}

    def tex_name(t):
        if t in short:
            return short[t]
        s = t
        for a, b in (("src_kit_", ""), ("src_", ""), ("mdl_", ""), ("giftbox_ribbon_", "gb_rib_"), ("giftbox_", "gb_"), ("_skin", "_s")):
            s = s.replace(a, b)
        s = ("xm_" + s)[:27]
        k = 2
        base = s
        while s in short.values():
            s = base[:25] + f"_{k}"; k += 1
        short[t] = s
        return s
    for key, (label, files, h) in GOLDSRC.items():
        path = next((p for p in (find(src, f) for f in files) if p), None)
        if path is None:
            print("missing", files); continue
        m, pics = nb.from_mdl(path, 2.54)
        if h:
            lo, hi = m.bounds()
            m = nb.scaled(m, h / max(hi[1] - lo[1], 1e-6))
        pics = rename_textures(m, pics, tex_name)
        save_entry(out, key, label, "Christmas (models)", [("", m, pics)], os.path.basename(path), entries, texdir, done_tex)
        print("ok", key, entries[key]["size"], entries[key]["triangles"])
    for key, (label, parts, size, papers) in SOURCE.items():
        variants = []
        for v in range(5 if papers else 1):
            ms, pics = [], []
            for name, skin in parts:
                p = find(src, name + ".mdl")
                m, pc = nb.from_source_mdl(p, 2.54, skin=v if skin is None else skin, recenter=False,
                                           stem="kit")
                ms.append(m); pics += pc
            m = fit(nb.merge(ms), size)
            pics = rename_textures(m, pics, tex_name)
            variants.append((PAPERS[v] if papers else "", m, pics))
        save_entry(out, key, label, "Christmas (models)", variants, ", ".join(n for n, _ in parts), entries, texdir, done_tex)
        print("ok", key, entries[key]["size"], entries[key]["triangles"], len(variants))
    for key, (label, group, fname, h, extra) in EXTRA.items():
        path = find(src, fname)
        if path is None:
            print("missing", fname); continue
        m, pics = nb.from_mdl(path, 2.54)
        if extra.get("rot"):
            m = nb.rotated(m, *extra["rot"])
        if h:
            lo, hi = m.bounds()
            m = nb.scaled(m, h / max(hi[1] - lo[1], 1e-6))
        pics = rename_textures(m, pics, tex_name)
        save_entry(out, key, label, group, [("", m, pics)], os.path.basename(path), entries, texdir, done_tex)
        print("ok", key, entries[key]["size"], entries[key]["triangles"])
    from vtoy.bsp import BspMap
    from vtoy import bspdeco
    bsps = {}
    for key, (label, bspname, texture, how, extra) in BSPDECO.items():
        path = find(src, bspname)
        if path is None:
            print("missing", bspname); continue
        if path not in bsps:
            bsps[path] = (BspMap.load(path), bspdeco.map_pictures(path))
        b, pics_all = bsps[path]
        mip = pics_all.get(texture.lower())
        if mip is None:
            print("no picture", texture); continue
        tname = tex_name("bd_" + texture.lstrip("{+~0123456789!-").lower())
        rgba = mip.rgba()
        if extra.get("glow"):
            rgba = bspdeco.glow_alpha(rgba)
        if how == "piece":
            ps = bspdeco.pieces(b, texture, pics_all, max_pieces=1, tex_name=tname)
            m, pc = ps[0]
            lo, hi = m.bounds()
            m = nb.scaled(m, extra.get("size", 300) / max(hi[1] - lo[1], 1e-6))
            pics = list(pc.items())
        else:
            w, h, reps = bspdeco.natural_size(b, texture)
            if "width" not in extra:                       # as big as in the map, but not bigger than 3 m a side
                ph, pw = rgba.shape[:2]
                w = min(w, 300.0, 300.0 * pw / max(ph, 1))
            w = float(extra.get("width", w))
            r = float(extra.get("repeats", 1)) if how == "strip" else 1.0
            m, pc = bspdeco.card(rgba, tname, w, True, r)
            pics = list(pc.items())
        save_entry(out, key, label, DM, [("", m, pics)], f"{bspname}: {texture}", entries, texdir, done_tex)
        print("ok", key, entries[key]["size"])
    with open(os.path.join(out, "index.json"), "w", encoding="utf-8") as f:
        json.dump(entries, f, indent=1, ensure_ascii=False)
    print(len(entries), "models,", len(done_tex), "textures ->", out)


if __name__ == "__main__":
    main()
