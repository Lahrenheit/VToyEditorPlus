# <img src="https://raw.githubusercontent.com/Lahrenheit/VToyEditorPlus/refs/heads/master/vtoy.png" width="50" height="50"/> VToyEditor Plus+

![Stars](https://img.shields.io/github/stars/Lahrenheit/vtoyeditorplus?style=flat&label=Stars&color=ff69b4) ![Forks](https://img.shields.io/github/forks/Lahrenheit/vtoyeditorplus?style=flat&label=Forks&color=orange) ![Watchers](https://img.shields.io/github/watchers/Lahrenheit/vtoyeditorplus?style=flat&label=Watchers&color=blue)
![Tamaño del repo](https://img.shields.io/github/repo-size/Lahrenheit/vtoyeditorplus?style=flat) ![Última versión](https://img.shields.io/github/v/release/Lahrenheit/vtoyeditorplus?style=flat&color=success)
![Descargas totales](https://img.shields.io/github/downloads/Lahrenheit/vtoyeditorplus/total?style=flat&color=blue)
[![License](https://img.shields.io/github/license/Lahrenheit/vtoyeditorplus?color=6b34db)](LICENSE)
[![Donate](https://tinyurl.com/2fjj49ru)](http://tinyurl.com/lahrenheit)


**English** · [Español](README_es.md) · [Português](README_pt.md)

Map and scene editor for **Torrente Online** (Virtual Toys engine). It is based on Patoke's VToyEditor and made by **Lahrenheit**.

![A map open in the editor](docs/img/en/mapa.jpg)

- 📘 **User manual (PDF):** [docs/Manual_VToyEditorPlus_en.pdf](docs/Manual_VToyEditorPlus_en.pdf). It has a clickable index and covers every function, plus step-by-step map creation. Also in the editor: *Help → User manual (PDF)*.
- 🗒️ **Technical history of every change (Spanish):** [docs/CHANGELOG.md](docs/CHANGELOG.md)
- ⬇️ **Downloads / new versions:** https://github.com/Lahrenheit/VToyEditorPlus/releases

---

## Screenshots

| | |
|---|---|
| ![Rules of the Congelados mode](docs/img/en/modos.jpg)<br>**Game modes**: Congelados and its rules | ![Christmas decorations](docs/img/en/navidad.jpg)<br>**Decorations** for Christmas and Halloween |
| ![Floor and wall collision](docs/img/en/colision.jpg)<br>**Collision** in view: floor, ramp and wall | ![The search](docs/img/en/buscar.jpg)<br>**Search** for functions, options and files |
| ![Textures and automatic light](docs/img/en/texturas.jpg)<br>**Scene textures** and **automatic light** | ![The tutorial](docs/img/en/tutorial.jpg)<br>**Tutorial** and list of every function |

---

## What it does

### Game files
- **Opens and saves every file of the game**, byte for byte:
  - `demo.vpk`;
  - scenes `.scn` and maps `.opt`;
  - floor collision `.hm`;
  - models `.nfo`, animations `.key` and textures `.tex`.
- **Draws the map in 3D** and lets you edit everything in it:
  - modules (start points, health packs, flags, bombs, cars, doors…);
  - props, meshes, lights, decals, fog, sky and music.
- **Every edit can be undone** with Ctrl+Z.
  - Undo leaves the fog, sky and camera planes alone: changes to them are steps of their own.

### New maps
Three ways to make one:
- **from zero**: floor and walls, in any game mode;
- **from Counter-Strike 1.6**: `.bsp` / `.rmf`, with their textures (`.wad`), collision, start points, bomb sites and the CS light;
- **from Torrente, el juego**: models, maps and whole scenes, converted to Online.

### Game modes
All 5 modes of the game and a new one:
- Deathmatch (DM) and Team Deathmatch (DMT);
- Capture the Flag (B);
- Destroy the Target (DO, with sites A and B);
- Carrera Armada (CA, gun game, `mp_CarreraArmada.dll`): the weapon, kills and bullets of each level, and the scoreboard's title;
- **Congelados** (CONT, Freeze Tag): whoever is beaten is locked in ice until a team mate frees him. Its rules, messages, scoreboard, ice and sounds can be changed. Team Deathmatch maps are converted from the *File* menu, one or many at a time.

Per map you can choose:
- the weapons;
- the health-pack respawn time;
- the weather: rain (and how much) or storm, and **snow** (without the rain's sound).

### Building tools
- Shapes and solids with collision, paths, object brush and measuring.
- Collision editing, painting faces, importing OBJ and reusable pieces.
- **Placed map meshes** (stairs, ramps…): move, turn and scale them later; the `.hm` collision follows them.
- **Aliases** for meshes, lights, decals and modules, and a search by alias.
- **Hide all / show all**, like lock all / unlock all.

### Textures (menu *Textures*)
- Replace a scene texture with a PNG, or export it as a PNG.
- Export all the map's textures as PNG into a folder.
- Import a folder of PNGs that replace the textures with the same name (HD textures).
- Picture converter: tex / dds / png / jpg / bmp / tga.
- How often a texture repeats (every 32, 64, 128, 256… cm).
- Put a picture (.png / .tex / .dds) on a wall: graffiti, posters, paintings.
- **Automatic light (lightmaps):**
  - the sun's shadows and the light of the map's lamps, with their shadows;
  - added on top of the light the game already gives the map;
  - taken off with a button or with Ctrl+Z.

### Objects (menu *Objects*)
- **Seasonal decorations**, each with its own `.nfo` model and textures:
  - Halloween: pumpkins and jack-o'-lanterns;
  - Christmas: tree, bells, garlands, gifts (red with light-blue spots and a green bow; yellow with white spots and a light-blue bow) and a snowman.
- **Half-Life / CS 1.6 models** (`.mdl`) converted to `.nfo`, choosing the module type.
- **A map mesh turned into a model** `.nfo`:
  - it keeps its collision;
  - it shows in the NFO viewer;
  - it is placed choosing the module type (rendernfo, animatedrendernfo, mp_cosa, mp_door, mp_ccar…).
- **Weapons on the floor** (experimental): `mp_Cetme`, rifle, uzi, shotgun, pistol, machine gun, bazooka, grenade launcher, flamethrower and flare gun.
  - Players pick them up by walking over them.
  - The ammo is chosen per weapon.
  - No map of the game uses them: try them in the game before you publish.

### Checks and sharing
- **Checks before you play:**
  - the map check and a walk test with the real collision;
  - a fall / trap finder;
  - team balance, a match simulation and a load map.
- **Self-test** (*Help → Self-test*):
  - checks the game folder, the DLLs and every scene;
  - writes and reads back copies of the map, the `.hm` and the textures;
  - tests the weather patch and the `.zip` export;
  - tests the keyboard shortcuts.
  - It never writes into the game folder.
- **Export a map** as a `.zip`, with a progress bar in %.
  - The `.zip` carries its `scenes.txt` line and the mode DLLs.
- **Export many maps** at once, without opening them.
- **Install a `.zip`**, never overwriting game files:
  - adds the map to `scenes.txt` by its game mode;
  - asks for the server folder and puts the server's DLLs in the server's `comun/bin/release`;
  - the client DLLs go into the game's `comun/bin/release`.
- **Scenes:**
  - the list filters by mode (DO, DM, DMT, B, CA) and shows the total and the filtered count;
  - each scene can choose its `.opt` and `.hm`;
  - you can find the `.opt` / `.hm` files no scene uses.

### Shortcuts and interface
- **Search** (in the menu bar): one word finds functions, options, models, textures, maps, sounds and objects of the open map.
- **Tutorial** (*Help → Tutorial*): the first steps and the list of every function.
- **Menu *Theme*:** dark, light or black, and the font.
- **Menu *Shortcuts*:** lists every shortcut and lets you change them.
- **Image quality:**
  - antialiasing (MSAA x2–x8) and anisotropic filtering (up to x16);
  - high-quality screenshot (Shift+F12).
- **Interface languages:** English, Spanish and Portuguese.
- The editor can **check GitHub for new versions** and update itself.

---

## Install and run
There are two downloads in [Releases](https://github.com/Lahrenheit/VToyEditorPlus/releases):

| | Portable | Code (GitHub) |
|---|---|---|
| **File** | `VToyEditorPlus_portable-….zip` | `VToyEditorPlus_GitHub-….zip`, or this repository |
| **For whom** | anyone who just wants to use the editor | anyone who wants to read or change the code |
| **Python** | already inside | 3.10 to 3.13, 64-bit, installed |
| **Open it with** | `VToyEditor Plus.bat` | `run_editor.bat` |

1. Unzip the **whole folder**, for example into `E:\Juegos\Torrente On-Line\tools\VToyEditor`. It cannot be opened from inside the `.zip`.
2. Open the `.bat` of your version. The code one installs what is missing the first time (it needs internet).
3. The first time, pick the game's `demo.vpk` (or a folder already unpacked). It is unpacked once into `<name>_unpacked`.
4. Choose the language in **Language**.
5. Your settings are kept in `vtoy_editor.json`, in the editor's folder.

It needs 64-bit Windows 10 or 11 and a graphics card with OpenGL 3.3.

To make the packages from the code:
- `python tools/make_packages.py` makes both `.zip` files in `packages/`;
- `build_exe.bat` makes `VToyEditor.exe`, a single file.

## Quick start
| I want to… | Where |
|---|---|
| Open a map | *DEBUG → Scene list* → **Load Scene** |
| Fly / look | **Alt** = free flight (WASD, mouse); in edit mode **hold right click** to look |
| Select / move / rotate | tools **1–4**, or **G** / **R** / **T** + mouse |
| A new map from zero | *Map tools → Build → New map from zero* |
| A new map from CS 1.6 | *File → New map from CS 1.6 (.bsp / .rmf)…* |
| Use Torrente, el juego | *File → Torrente, el juego folder…*, then *DEBUG → Library* |
| Give it light and shadows | *Textures → Automatic light…* |
| Check the map | *Map tools → Check → Map check* (it also runs on every save) |
| Check the editor | *Help → Self-test…* |
| Try it in the game | *File → Save, pack and play in the game* |
| Share it | *File → Export this map as .zip* / *Install map from zip…* |

## Main shortcuts
All of them can be changed in the **Shortcuts** menu.

| Key | Action |
|---|---|
| Alt | free flight on / off (Esc goes back to edit mode) |
| W A S D, Shift | move, faster |
| Space / E, Ctrl / C | up, down (free flight) |
| 1 … 9, 0 | tools: Select, Move, Rotate, Scale, Pen, Fill, Measure, Collision, Paint faces, Test shot |
| G / R / T + mouse | move / rotate / scale the selection |
| Q | copy the selection (the copy follows the mouse) |
| Del | delete the selection |
| H / Shift+H / Ctrl+Shift+H | hide the selection / show everything / hide everything |
| Ctrl+← / Ctrl+→ | turn the selected start point (or object) |
| Ctrl+Z / Ctrl+Y | undo / redo |
| Ctrl+S | save |
| Ctrl+Shift+L | copy fog / sky / camera from the previous map |
| Ctrl+P | command search |
| F1 | on-screen help on / off |
| F5 … F8 | perspective / top / front / side view |
| F11 / F12 / Shift+F12 | full screen / screenshot / high-quality screenshot |

## Good to know
- **Nothing of the game is overwritten.**
  - Imported files that clash get a new name.
  - Installing a map skips files the game already has.
- **Copy the mode DLLs too.**
  - Maps in DO or CA mode, or with weapons / weather of their own, need their mode DLL.
  - It comes in the map's `.zip` and must be copied into the game folder on the server **and** on every player's PC.
- **Low FPS?** Run the editor on the dedicated graphics card (Windows → Graphics settings).
- **It does not open?** In the portable one, use `Abrir mostrando errores.bat`: it shows why.
- **Other problems?** Run *Help → Self-test* and look in `vtoy_editor.log`, in the editor's folder.

---

*VToyEditor Plus+ · Lahrenheit · https://github.com/Lahrenheit/VToyEditorPlus · Based on Patoke's VToyEditor*
