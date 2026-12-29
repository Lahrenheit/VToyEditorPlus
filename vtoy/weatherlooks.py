"""What the snow, the rain and the sandstorm of the weather copies look like: their pictures, and the numbers tools/snow/flakes.c
moves and draws them by.  The mode DLL (dllpatch) and the editor's view (particles) take both from here."""
from __future__ import annotations

SNOW, RAIN, SAND = 1, 2, 3                                 # (what the DLL keeps, W_SNOW)
KINDS = {"snow": SNOW, "rain": RAIN, "sand": SAND}

# {kind: {name: (the file in texs/, the editor's asset, its usual width in cm, its usual length: how many times more than wide)}}
PICTURES = {
    "snow": {"real": ("vtoy_copos_reales.tex", "flakes_real.tex", 8.0, 0.0), "big": ("vtoy_copos_grandes.tex", "flakes_big.tex", 11.0, 0.0),
             "fine": ("vtoy_copos_finos.tex", "flakes_fine.tex", 6.0, 0.0), "soft": ("vtoy_copos_suaves.tex", "flakes_soft.tex", 6.0, 0.0),
             "crystals": ("vtoy_copos_nieve.tex", "flakes.tex", 8.0, 0.0)},
    "rain": {"real": ("vtoy_lluvia_real.tex", "rain_real.tex", 3.2, 13.0), "fine": ("vtoy_lluvia_fina.tex", "rain_fine.tex", 2.4, 20.0),
             "heavy": ("vtoy_lluvia_gruesa.tex", "rain_heavy.tex", 7.0, 7.0), "glass": ("vtoy_lluvia_gotas.tex", "rain_glass.tex", 5.0, 0.8),
             "mist": ("vtoy_lluvia_cortina.tex", "rain_mist.tex", 24.0, 3.0), "hail": ("vtoy_lluvia_granizo.tex", "rain_hail.tex", 4.5, 0.2)},
    "sand": {"earth": ("vtoy_arena_tierra.tex", "sand_earth.tex", 34.0, 1.0), "desert": ("vtoy_arena_desierto.tex", "sand_desert.tex", 34.0, 1.0),
             "red": ("vtoy_arena_rojiza.tex", "sand_red.tex", 34.0, 1.0), "dust": ("vtoy_arena_polvo.tex", "sand_dust.tex", 40.0, 0.8),
             "straw": ("vtoy_arena_paja.tex", "sand_straw.tex", 40.0, 0.5), "ash": ("vtoy_arena_ceniza.tex", "sand_ash.tex", 34.0, 0.3)}}
OWN = {"snow": "vtoy_copos_mio_", "rain": "vtoy_lluvia_mia_", "sand": "vtoy_arena_mia_"}     # somebody's own pictures
SIZES = {"snow": (2.0, 30.0), "rain": (0.5, 60.0), "sand": (5.0, 90.0)}                      # cm, the least and the most
HAZE = {"earth": (150, 118, 84), "desert": (206, 172, 122), "red": (176, 104, 70), "dust": (196, 184, 164), "straw": (182, 154, 110),
        "ash": (104, 102, 100)}                            # the fog that goes with each sand

BOX = (2000.0, 1100.0, 100.0)        # cm: the box of flakes round the camera: its sides, its height, how much higher its middle is
WIND = (0.8, 0.6)                    # the way a wind of 0 degrees more blows (x, z): the snow's since the first one
CONSTANTS = ("sway", "edge", "near", "var", "smin", "svar", "spin", "alpha", "length", "bign", "bigs", "biga")


def shape(kind: str, length: float = 0.0, dust: float = 0.5) -> dict:
    """The numbers of a kind besides its size and speed: how far they sway (cm), 'near' the cm from the eyes where they begin to
    fade, 'var' how unlike their speeds are, 'smin' + 0..1 x 'svar' the size of each, 'spin' how fast they turn, 'alpha' 0-255,
    'length' > 0: laid along their way, 1 + that times longer than wide; 'bign' of 64 are clouds of dust, 'bigs' times
    as big, 'biga' of the strength."""
    d = {"sway": 18.0, "edge": 6.0, "near": 220.0, "var": 0.5, "smin": 0.6, "svar": 0.8, "spin": 2.2, "alpha": 255.0, "length": 0.0,
         "bign": 0.0, "bigs": 1.0, "biga": 1.0}
    if kind == "rain":
        d.update(sway=0.0, near=90.0, var=0.16, smin=0.7, svar=0.6, alpha=230.0, length=max(0.05, float(length)))
    elif kind == "sand":
        d.update(sway=26.0, near=130.0, var=0.7, smin=0.5, svar=1.0, spin=0.7, alpha=235.0, length=max(0.05, float(length)),
                 bign=6.0, bigs=9.0, biga=max(0.0, min(1.0, float(dust))))
        if dust <= 0:
            d.update(bign=0.001)                           # (no cloud, but the grains keep to the lower two pictures)
    return d


def kind_of(texture) -> str:
    """'snow', 'rain' or 'sand' of a picture's file, '' when it is none of them."""
    t = str(texture or "").lower()
    return next((k for k in KINDS if t.startswith(OWN[k]) or any(t == v[0] for v in PICTURES[k].values())), "")


def picture_of(kind: str, texture) -> str:
    """'real' ... of a picture's file; the file itself when it is somebody's own."""
    t = str(texture or "").lower()
    if t.startswith(OWN[kind]):
        return str(texture)
    return next((k for k, v in PICTURES[kind].items() if v[0] == t), "crystals" if kind == "snow" else next(iter(PICTURES[kind])))


def asset_of(texture) -> str:
    """The editor's file of one of its pictures ('' : not one of them)."""
    t = str(texture or "").lower()
    return next((v[1] for d in PICTURES.values() for v in d.values() if v[0] == t), "")


def wind_vector(fall: float, wind: float, turn: float = 0.0) -> tuple:
    """Their speed, cm per second (x, y, z): ``wind`` sideways, turned ``turn`` degrees."""
    import math
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    return (wind * (WIND[0] * c - WIND[1] * s), -float(fall), wind * (WIND[1] * c + WIND[0] * s))


def wind_of(speed) -> tuple:
    """(fall, wind, turn) of a speed (wind_vector)."""
    import math
    x, y, z = (float(v) for v in speed)
    w = math.hypot(x, z)
    turn = (math.degrees(math.atan2(z, x) - math.atan2(WIND[1], WIND[0]))) % 360.0 if w > 1e-6 else 0.0
    return -y, w, 0.0 if turn > 359.5 else turn
