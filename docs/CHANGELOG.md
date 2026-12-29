# VToyEditor Plus+ — Historial técnico y de cambios (español)

Este archivo es el README técnico anterior: todas las secciones numeradas (§1 … §259) con el detalle de cada función, cada arreglo y cada mapa entregado. Las secciones nuevas se agregan al final. El resumen de uso está en el [README](../README.md) (inglés, español y portugués) y el manual completo en [Manual_VToyEditorPlus_es.pdf](Manual_VToyEditorPlus_es.pdf).


Visor y editor de escenas del motor **Virtual Toys** (serie *Torrente*) para **Torrente Online**, portado de C# a Python.
Lee y reescribe byte a byte todos los formatos del juego, dibuja las escenas en 3D (OpenGL), permite editarlas, reempaquetar el
`demo.vpk` y reutilizar objetos, texturas y mapas de **Torrente, el juego** (motor más viejo) para crear mapas nuevos.

> **Estado:** la lectura/escritura de formatos, la lógica del editor, el importador y el conversor están probados con los archivos reales
> (ver *Tests*). La parte gráfica (OpenGL + ImGui) se verificó con un test de humo con GL simulado, no en una GPU: si algo falla al
> abrirlo, mirá `vtoy_editor.log`.

---------------------------------------------------------------------------------------------------------------------------

## 1. Instalación
```
pip install -r requirements.txt        # numpy, Pillow, glfw, PyOpenGL, imgui-bundle
python -m vtoy.app                     # abre un selector: elegí demo.vpk (o una carpeta ya desempaquetada)
python -m vtoy.app demo.vpk mp_dm_plaza.scn
python -m vtoy.app juego/ --library "Torrente el juego"/
```
- Si elegís un **`.vpk`**, se desempaqueta la primera vez en `<nombre>_unpacked` (junto al vpk). *File → Repackage VPK* lo vuelve a escribir en el
  mismo `.vpk` y deja una copia `.bak` del original.
- La carpeta del juego debe tener `scns/ nfos/ texs/ keys/`.
- Opciones: `--library <carpeta>` (Torrente el juego), `--vpk-out <archivo>`, `--no-log`.

## 2. Controles
| Acción | Cómo |
|---|---|
| Volar | clic en la vista (captura el mouse) + **WASD**, mouse para mirar, **Shift** rápido, **Espacio/E** sube, **Ctrl/C** baja (Q = copiar, ver §17) |
| Soltar el mouse (usar los paneles) | **Esc** |
| Seleccionar | clic con el mouse capturado: elige lo que está en la mira |
| Mover lo seleccionado | **G** + mover el mouse (sobre el suelo, según hacia dónde mirás); **G** + rueda = subir/bajar |
| Rotar lo seleccionado | **R** + mouse (giro / cabeceo), **R** + rueda = alabeo; **Ctrl** + rueda = giro vertical 5° (Shift = 1°) |
| Pantalla completa | **F11** |

Los movimientos con G/R/Ctrl+rueda se acumulan (la caja de selección se pone naranja y se mueve) y se aplican al soltar, porque
recalcular la escena tarda medio segundo. Funciona con módulos con matriz, props (mover y rotar), mallas (solo mover) y puntos de inicio.

## 3. Interfaz
**Arriba a la izquierda:** FPS, *Position* (coordenadas **del motor**, las mismas de los campos `position` de los módulos) y *Angles* de la cámara.

**Panel DEBUG** (todo junto, como el editor original):
- *Save scene* (guarda `.scn` y, si cambió, el `.opt`), *Repackage VPK*, *Reload file system*.
- Casillas de depuración: collision boxes, debug depth test, start/spawn points, health packs, flag objects.
- *Scene list* / *Maps list*: cargar otra escena (*Load Scene*) o cambiarle el mapa a la escena actual (*Load Map*).
- *Lights* y *Decals*: agregar, borrar (botón X) y editar cada uno (posición, dirección, rangos, colores, textura, escala...).
- *Library: Torrente, el juego*: importar modelos, importar mapas y convertir escenas (ver sección 6).
- *Scene*: niebla (cercana, lejana, color), cámara (near/far) y el árbol de **Modules** (agregar, ver, editar, duplicar, borrar).
- *Selection*, *View options* (culling, decales, niebla, orden de transparencias, gamma, velocidad de cámara, fov).
- Los últimos mensajes del log aparecen arriba del panel.

**Cada módulo con modelo** muestra: `position`, `rotation (deg)`, `scale` (arrastrar, o Ctrl+clic para escribir el valor), `model_name`
(texto libre o **Choose model...** con buscador), campos propios del módulo, y los botones *Select*, *Move here* (lo pone donde está la cámara),
*Go to* (lleva la cámara hasta él), *Duplicate*, *Delete*. La rotación/escala solo reescriben la matriz si las tocás.

**Ventana Scene Textures:** miniaturas de las texturas de la escena; clic = ver datos; *Export PNG* y *Replace from PNG* (reconvierte a `.tex`).

**Ventana Models (.nfo):** todos los modelos del juego con filtro; clic = se ve en 3D delante de la cámara (caja celeste);
*Place as <tipo>* lo agrega a la escena; *Re-place here*; *Hide preview*. Con el selector **module type** la lista muestra solo los modelos que ese tipo de
módulo usa en las escenas existentes (ej. `mp_CCar` → corsa, galloper, coche_lujo...; `mp_salud` → ITEM_Medikit...). El formato no dice qué
modelo admite cada módulo, así que esto se **aprende de las escenas** (`vtoy/catalog.py`); con "all models" se puede elegir cualquiera.

## 4. Qué hace el programa (resumen de funciones)
- Abrir `demo.vpk` (desempaquetar) y reempaquetar una carpeta en un `demo.vpk` (con backup).
- Ver cualquier escena: mallas del mapa, props, decals, módulos con modelo (RenderNFO, AnimatedRenderNFO, mp_CCar, mp_Door, mp_salud, mp_Flag, cglass,
  mp_Boton, mp_Moto, VagonMetro, Ventilador, ToroCar, mp_Bomba, mp_BombZone...), niebla, transparencias bien ordenadas.
- Editar: módulos (alta/baja/duplicado/campos/matriz), props, mallas (mover), luces, decals, niebla, cámara, mapa de la escena.
- Texturas: ver, exportar a PNG, reemplazar desde PNG (DXT1/DXT5, con o sin mipmaps).
- Modelos `.nfo`: leer (mallas, materiales, huesos/skin), exportar a OBJ, previsualizar en 3D.
- Animaciones `.key`: leer/escribir.
- Catálogo módulo → modelos, autoaprendido.
- Compatibilidad con **Torrente, el juego**: texturas `TeX1`, escenas viejas, importador sin pisar nada y conversor de escenas a Online.
- Log a archivo, F11, `.exe` con auto-py-to-exe.

## 5. Formatos soportados (todos con round-trip byte a byte verificado)
| Extensión | Contenido |
|---|---|
| `.vpk` | paquete `vtPack` |
| `.scn` (`VTS1`) | escena: descriptor (mapa, heightmap, niebla, cámara, música) + módulos. Acepta el descriptor corto y los datos finales de las escenas viejas |
| `.opt` (`VTOP` / `VTO1`) | mapa: mallas, props, decals, luces, cajas. Bloques sin decodificar (hulls, sectores) se conservan tal cual |
| `.hm` (`VTHM`) | heightmap en quadtree |
| `.nfo` (`VTFF`) | modelo: nodos, materiales, mallas, skin |
| `.key` (`FKEY`) | animaciones por nodo + eventos |
| `.tex` (`TeX2`) | DXT1 / DXT5 |
| `.tex` (`TeX1`) | RGB24 / ARGB32 sin comprimir (Torrente, el juego); se convierte a TeX2 al importar |

## 6. Usar Torrente, el juego
1. Desempaquetá los `.7z` en una carpeta con `nfos/ texs/ keys/ scns/` (`python tools/vtoy_cli.py un7z archivo.7z carpeta`; las texturas vienen en volúmenes
   `.7z.001/.002/.003`: unilos antes con `copy /b`). **No los copies encima de la carpeta de Online** (565 texturas tienen el mismo nombre y se pisarían).
2. Abrí el editor con `--library carpeta` o desde *DEBUG → Library → Browse*.
3. En *Library* elegí qué mostrar:
   - **models (.nfo):** *Import and place in scene*: copia el modelo con sus texturas a tu juego y lo agrega como módulo.
   - **maps (.opt):** *Import map and create scene*: copia el mapa, el heightmap y las texturas y crea una escena nueva con un punto de inicio.
   - **old scenes (convert):** *Convert to an Online scene* (ver abajo).

**Reglas del importador** (nada de Online se sobrescribe): TeX1 → TeX2 (DXT5 solo si hay alpha, porque el `vtKernel.dll` de Online no lee TeX1);
si ya existe lo mismo (misma imagen / mismo archivo) se reutiliza; si existe con el mismo nombre pero es distinto, el viejo se importa como `tj_<nombre>` y el
modelo/mapa se reescribe para apuntar a él.

### Convertir un mapa de Torrente, el juego a Torrente Online (ej. Spinelli chalets)
En el juego viejo un "mapa" es una **escena** (`.scn`) cuyo nivel (`.opt` + `.hm`) lo carga el DLL del nivel. Para pasarlo a Online hace falta: (1) el nivel y sus texturas
en formato que Online lea, (2) una escena Online que lo use, (3) los objetos de la escena traducidos a módulos de Online.
```
python tools/vtoy_cli.py convert-scene "Torrente el juego" juego fasex_f03 spinelli_chalets_online
```
(o en el editor: *Library → old scenes (convert)* → elegir `fasex_f03.scn` → nombre → *Convert to an Online scene*). Spinelli chalets es `fasex_f03.scn`
(`spinelli_chalets.opt` + `.hm`). Qué hace:
1. Importa el nivel (`.opt` + `.hm`) y todas sus texturas (TeX1 → TeX2), sin pisar nada.
2. Crea `scns/<nombre>.scn` copiando los ajustes de una escena Online (niebla, módulo principal `mp_deathMatch.dll`; usa la escena abierta o el primer `mp_dm*`).
3. Traduce módulos: `RenderNFO`/`AnimatedRenderNFO` (mismo formato, con sus modelos, texturas y animaciones `.KEY`), `CCar`→`mp_CCar`, `salud`→`mp_salud`,
   `SoundSource`→`mp_SoundSource`; los módulos "decorativos" (PhysicsModel, Obstaculo_*, CommonItem...) pasan a `RenderNFO` estáticos.
4. Pone **14 puntos de inicio** (`mp_CStartPoint`, 2 equipos) en círculo alrededor de donde estaba el jugador (`CTorrente`) y un `mp_CameraStartPosition`.
5. Imprime un informe: lo copiado, reutilizado y renombrado, y los módulos **no convertidos**.

**No se convierte** (es código del juego viejo, no existe en Online): enemigos (`Enemy1`), peatones, perros, armas y munición, físicas, scripts y la lógica del DLL del nivel.
Después de convertir, abrí la escena en el editor, acomodá los puntos de inicio, agregá puertas, botiquines, banderas, etc. desde *Models (.nfo)* y guardá/empaquetá.
Notas: los `.wav` de los `SoundSource` no vienen en los archivos del juego viejo (verificá que existan en Online); no probé el resultado dentro del juego Online real.

## 7. Línea de comandos (`tools/vtoy_cli.py`)
| Comando | Qué hace |
|---|---|
| `unpack demo.vpk carpeta` / `pack carpeta demo.vpk` | desempaquetar / empaquetar vpk |
| `un7z archivo.7z carpeta` | extraer `.7z` (Python puro; LZMA, LZMA2, BCJ, BCJ2) |
| `tex2png`, `png2tex [--fmt dxt1\|dxt5] [--mips]` | convertir texturas |
| `nfo2obj modelo.nfo salida.obj` | exportar un modelo a OBJ |
| `info escena.scn` | listar los módulos de una escena |
| `import-model` / `import-map` `<biblioteca> <juego> <nombre>` | importar de Torrente, el juego |
| `convert-scene <biblioteca> <juego> <escena> <nuevo> [--template escena_online]` | convertir una escena vieja a Online |
`tools/preview.py` dibuja modelos/mapas en CPU a PNG (sin GPU).

## 8. Crear el .exe (auto-py-to-exe)
Lo mismo que hace `build_exe.bat`, con la ventana de auto-py-to-exe (Python 3.10–3.13):
1. En la carpeta del editor: `pip install auto-py-to-exe -r requirements.txt` y después `auto-py-to-exe`.
2. **Script Location:** `run_editor.py`.
3. **Onefile:** *One Directory*. **Console Window:** *Console Based* (muestra los errores; cuando todo ande podés pasar a *Window Based*, el log `vtoy_editor.log` se sigue escribiendo igual).
4. **Icon:** `icon\vtoy.ico` (o el tuyo).
5. **Additional Files → Add Folder** (las tres carpetas, con el destino tal cual):
   * `vtoy\app\shaders` → `vtoy/app/shaders`
   * `vtoy\language` → `vtoy/language`
   * `icon` → `icon`
6. **Advanced:**
   * `--name`: `VToyEditor`
   * `--collect-all`: `imgui_bundle` y `glfw` (una entrada cada uno)
   * `--collect-submodules`: `vtoy.language`
   * `--hidden-import`: `OpenGL.platform.win32` y `OpenGL.GL`
   * `--version-file` (opcional): `version_info.txt`
   * (opcional, música .ogg) si tenés `pygame-ce` instalado: `--collect-all pygame`
7. **CONVERT .PY TO .EXE**. Queda en `output\VToyEditor\`: copiá **la carpeta entera** (el .exe solo no anda), por ejemplo a `E:\Juegos\Torrente On-Line\tools\VToyEditor`. Tu `vtoy_editor.json` (opciones, candados, sólidos…) está al lado del .exe: no lo borres al reemplazar.
8. En *Settings* (abajo) está **Export Config to JSON File**: guardalo y la próxima vez lo cargás con *Import Config From JSON File*.

## 9. Log y errores conocidos
- Se crea `vtoy_editor.log` junto al `.exe` (o donde ejecutes) con todo lo impreso y los errores completos; también en versiones sin consola. `--no-log` lo desactiva.
- `error C6020: Constant register limit exceeded` (GPU NVIDIA): el shader tenía 128 luces; ahora son 32 (`MAX_LIGHTS` en `vtoy/app/shaders/scene_shader.vert`). Si compilás el `.exe`, incluí la carpeta `shaders` actualizada.
- Las escenas de Torrente, el juego se pueden **abrir para verlas** (el mapa se resuelve por el DLL del nivel, tabla en `vtoy/legacy.py`), pero sus módulos (Enemy1, Peaton...) no existen en Online.

## 10. Problemas del editor original (C#) resueltos
- *Banderas semitransparentes bajo el suelo de la iglesia (plaza):* los triángulos transparentes se ordenan de atrás hacia delante por centroide en espacio mundo (los grandes se subdividen), sin pre-pass de profundidad.
- *Módulos sin modelo:* se parsean los `.nfo` y se dibujan RenderNFO, AnimatedRenderNFO, mp_CCar, etc.
- *Sin edición:* ahora se pueden mover props y mallas, y editar luces, decals y módulos; guardar `.scn`/`.opt` y reempaquetar.

## 11. Limitaciones
- Sin decodificar (se conservan tal cual al guardar): hulls y sectores del `.opt`, parte final del `.scn`, `mp_Generador`, `CParticleSystem`, `mp_LightControl`, matriz OBJ1 de los `.nfo`, framerate de `.key`.
- Mover una malla no recalcula el bloque de sectores `VTO1`; no se edita geometría vértice a vértice ni se reescriben animaciones.
- La iluminación se dibuja sin luces (las luces se editan pero no sombrean el visor).
- Las ventanas no se pueden sacar fuera de la ventana principal (limitación del backend glfw de Python).
- No hay miniaturas de modelos, solo la vista previa 3D de uno por vez.

## 12. Estructura del código
```
vtoy/            binutil, scn, modules, opt, hm, tex, nfo, keys, vpk, gamefs   (formatos)
                 catalog (módulo→modelos), legacy (mapas de escenas viejas), importer, convert
vtoy/render/     geometry (bake a numpy, transparencias), camera
vtoy/app/        state (lógica del editor), gl_renderer, ui, editor, __main__, shaders/
tools/           vtoy_cli.py, preview.py, sevenzip_min.py
tests/           test_roundtrip, test_state, test_render_logic, test_editor_smoke, test_import
run_editor.py    lanzador para el .exe
```

## 13. Tests
```
python tests/test_roundtrip.py      # variable VTOY_DATA = carpeta con scns/ nfos/ texs/ keys/ de Online
python tests/test_state.py          # edición, guardado, vista previa, catálogo, rotación
python tests/test_render_logic.py   # orden de transparencias, subdivisión, cámara
python tests/test_editor_smoke.py   # ventana/UI con glfw+OpenGL+imgui simulados
python tests/test_import.py         # Torrente, el juego: TeX1, escenas viejas, importar, convertir (VTOY_TJ_DATA)
```

## 14. Modos de juego, spawns, botiquines y música

Panel DEBUG → **Game mode / spawns / music** (todo se crea donde está la cámara; luego se mueve con G / coordenadas).

| Modo | Módulo principal (`main_module_name`) | Necesita |
|---|---|---|
| DM  | `mp_deathMatch.dll` | ≥ 8 `mp_CStartPoint` (equipo 0/1 indistinto) |
| DMT | `mp_deathMatchTeam.dll` | start points de **ambos** equipos (0 y 1) |
| B   | `mp_CaptureTheFlag.dll` | start points de ambos equipos + 2 `mp_Flag` (equipo 0 amarilla, 1 roja) |
| DO  | `mp_DestroyTheTarget.dll` | muchos start points (~16-38) + 1 `mp_BombZone` (+ `mp_Boton`/`mp_Bomba` opcionales) |

* Elegir el modo en el combo cambia `main_module_name`. El prefijo del archivo (`mp_dm_`, `mp_dmt_`, `mp_do_`, `mp_b_`) es solo convención.
* **Nacimientos**: botones *Start point team 0/1* o *Ring of 14*. El campo `order` se autoincrementa por equipo.
* **Botiquines**: `mp_salud` con `nfos/ITEM_Medikit.NFO` (50) o `ITEM_MiniMedikit.NFO` (25). `health` se edita en el módulo.
* **Banderas / zona de bomba / botón**: se clonan de una escena Online real (su cola binaria no está decodificada).
* **Música**: campo `ambient_music` (combo con las usadas por Online, o texto libre). El `.wav` va en la carpeta `musica/` del juego; no viene en demo.vpk.
* **Check scene** lista lo que falta según las escenas oficiales. Es una inferencia de las escenas existentes, no una prueba en el juego.

## 15. Mapas de Torrente el juego (.opt VTOP) -> Online (VTO1)
Los .opt del juego viejo empiezan con `VTOP`; todos los de Online con `VTO1`. Al importar un mapa (Library) el editor lo convierte
(`vtoy/optconv.py`): vertices por sub-malla, cajas de colision en una lista global, arbol de sectores con la tercera lista (cajas),
luces puntuales radio -> start/end. La conversion se valido contra `mp_dm_comercial.opt`, que es el `comercial.opt` viejo
convertido por los desarrolladores (mallas, indices e hulls identicos). Si ya habias importado un mapa con una version anterior,
borra el `.opt` viejo (`nfos/pista.opt`, etc.) de la carpeta del juego y vuelve a importarlo.

Nota (prueba real): una escena con 5 start points creados a mano (todos del mismo equipo, uno en 0,0,0 fuera del mapa, sin camara ni
botiquines) no cargaba; la misma escena con el anillo de 14 start points (equipos 0/1), camara y botiquines si. Algunas escenas oficiales
tienen solo 2-4 start points, asi que el numero no es lo unico: revisa que todos esten sobre el mapa (Check scene lo avisa).

## 16. Modo edicion, herramientas, pluma de recorte y cielo

**Modos de mouse** (HUD arriba a la izquierda):
* **Edicion (por defecto)**: puntero visible. Boton izquierdo = herramienta activa, **boton derecho mantenido = mirar**, WASD/QE/Shift = volar, rueda/click en los paneles normal. Pasar el mouse sobre un objeto muestra un cuadro con su informacion.
* **Vuelo**: **ALT** captura el mouse (mira con el mouse, mira de puntero la cruz del centro). ALT o Esc vuelve a edicion.

**Barra "Tools"** (atajos 1-6): Select, Move, Rotate/tilt, Scale, Pen, Fill (ver §17).
* Select: click en un objeto -> sus propiedades aparecen en DEBUG > Selection (se abre solo). Los modulos tienen prioridad sobre la geometria del mapa.
* Move: click y arrastra (libre = sobre el piso; o con las manijas de color X rojo / Y verde / Z azul, o manteniendo X/Y/Z). Se aplica al soltar.
* Rotate: eje Y = girar, X / Z = inclinar (pitch / roll). Las manijas de color tambien inclinan. Solo objetos con rotacion (props y modulos con matriz).
* G / R + mouse y Ctrl+rueda siguen funcionando. Del borra el modulo/prop seleccionado; Duplicate duplica un modulo.
* Las posiciones muestran el eje dentro de cada campo (X / Y / Z).

**Pluma (Pen) = recortar mapa**: click en el piso para marcar los puntos (la altura del plano se ajusta con "ground height Y"; Backspace quita el ultimo). Con 3 o mas puntos: "Crop map + scene to outline" deja solo lo que esta dentro (o fuera si se desmarca *keep inside*): se eliminan triangulos de las mallas, props, cajas de colision, hulls, decals y modulos fuera, y se renumeran todas las listas de los sectores para que el motor las lea. "Undo crop" revierte; "Save cropped map as new .opt" guarda con otro nombre (no toca el mapa original) y apunta la escena a el. Limites: el heightmap (.hm) no se recorta; las mallas que algun prop restante usa quedan enteras; el orden/indices se validan con tests pero **no se probo en el juego**.

**Cielo**: en "Game mode / sky / spawns / music", combo con los cielos que usan las escenas de Online (cantidad de escenas) y vista previa; "also copy fog" copia tambien la niebla de una escena con ese cielo.


## 17. Deshacer, mallas, relleno, vista previa y exportacion

**Causa encontrada de los decals/luces perdidos tras recortar**: en los mapas Online `scene_obj_count` = mallas + props + **decals**, y los sectores listan tambien a los decals (indices despues de los props). El recorte anterior los sacaba de las listas y no los contaba, asi que el motor no los dibujaba. Ahora recortar, borrar mallas/props/decals y agregar mallas/props/decals renumeran todo (mallas, props, decals) y los tests lo verifican contra mapas Online reales. (Las luces `Light` no van por los sectores.) *No probado en el juego.*

**Menu superior**: File (Save scene, **Save scene as...** con nombre, **Export this map as .zip**, Map preview), Edit (**Undo Ctrl+Z / Redo Ctrl+Y** globales: escena, mapa, luces y decals; hasta 30 pasos; arrastrar un campo cuenta como un paso), View (cielo, decals, niebla, colision, ventana "Map parts").
* **Save scene as**: guarda `scns/<nombre>.scn` sin tocar la escena de trabajo; si el mapa tiene cambios sin guardar tambien lo guarda con ese nombre (`<nombre>.opt` + `.hm`), asi el original queda intacto.
* **Cielo** visible en la vista (esfera con la textura del cielo de la escena; View > Sky).

**Nombres unicos**: Duplicate / Add module / start points usan nombres unicos sin distinguir mayusculas (`CStartPoint_1`, `CStartPoint_2`...), sin chocar con `StartPoint_<n>` del anillo de 14 spawns. Duplicados = crash al cargar, por eso tambien se avisan al guardar.
**mp_CameraStartPosition**: ahora es un modulo tipado (ojo + punto a donde mira), aparece en "Add new module", se puede borrar y al guardar avisa que debe existir uno.
**Modulos .nfo nuevos**: RenderNFO / AnimatedRenderNFO / mp_Cosa / mp_CCar... se crean con la cola (tail) que usan las escenas Online (una cola vacia hacia crashear el juego al cargar). Los tipos sin cola conocida (botones, BombZone, ventiladores...) copian la de una escena existente.

**Mallas (meshes) y props**: seleccionables y editables como los modulos.
* **G + mouse** mueve, **R + mouse** rota (X/Y, rueda = roll), **T + mouse / rueda** escala, **Ctrl+rueda** gira en Y, **Q** copia y la copia sigue al mouse hasta hacer click (Esc cancela), **Del** borra. Mientras se mueve se ve la caja (rotada / escalada) con el cambio pendiente; se aplica al hacer una pausa o soltar.
* Borrar una malla/prop **borra tambien su colision** (cajas y hulls dentro de su volumen; casilla para desactivarlo) y renumera sectores: las escaleras borradas que seguian chocando eran colision independiente del dibujo. Rotar/escalar una malla compartida por props no se permite (se hace sobre los props).
* La malla copiada/relleno **no copia colision**. Menu View > Collision dibuja las cajas orientadas y los hulls para ver lo invisible.
* Pen: ademas de recortar: "Delete collision inside outline" y "Delete geometry inside outline".

**Fill (6)**: marca puntos en el piso alrededor del hueco, elige textura (lista, o Shift+click en el mapa = gotero) y "Fill polygon" crea una malla plana (triangulacion de orejas, UV por tile) registrada en los sectores. Para rellenar con un elemento existente: seleccionarlo y **Q**.

**Map parts** (View): lista de mallas con triangulos, texturas y props; Go to / Delete; por textura: Extract PNG / .tex, **Replace (esta malla / todas)** con una imagen PNG/JPG/DDS/.tex. La textura importada se guarda como `texs/<escena>__<nombre>.tex` (distinguible por mapa) y solo se cambia en este mapa.

**Vista previa del mapa**: File > Map preview: "Capture current view" o "Capture automatic" (vista aerea), 256x256, se guarda como `texs/<escena>-tbn.tex` (lo que lee el menu del juego; mismo formato DXT con mipmaps que los `*-tbn.tex` oficiales) o como `.dds` a eleccion.
**Exportar un mapa**: File > Export this map as .zip: escena, .opt, .hm, texturas (mallas, decals, cielo, modelos .nfo), modelos, animaciones y la vista previa si existe, con sus rutas relativas (`scns/`, `nfos/`, `texs/`, `keys/`). Guarda antes: se exporta lo que esta en disco.

Cambios de teclas: bajar la camara = **Ctrl o C** (Q ahora copia).
Lo que NO se pudo resolver: el cierre del juego al salir del mapa (no hay forma de reproducirlo sin el juego; compara con una escena oficial: modulos, nombres unicos, camara). Todo lo de esta seccion esta probado con tests y datos reales pero **no en el juego ni con GPU**.


## 18. VToyEditor Plus+ (tercera tanda)

**Arreglos**
* **Move ya no cierra el editor**: si el rayo del mouse no toca el suelo (mirando hacia arriba) el arrastre sigue sin fallar; ademas cualquier error de una herramienta se registra en el log y el editor sigue vivo.
* **R + mouse**: se aplica al soltar la tecla; si el objeto no se puede rotar (malla compartida por props) ahora lo avisa en pantalla (linea amarilla del cuadro de arriba a la izquierda).
* **Show health packs / flags**: al destildar ya no se dibujan los modelos de los botiquines / banderas. Nuevo **Show camera start position** (caja + linea hacia el punto que mira).
* Convertir un mapa de Torrente el juego: el `.opt` (y `.hm`) convertido se llama **igual que la escena nueva**.
* **Escaleras invisibles**: borrar una malla/prop borra la colision dentro de su volumen **y** las cajas de colision que quedaron sin ningun dibujo cerca. Panel Pen: **Find collision without geometry** cuenta esas cajas y **Delete them** las borra (solo cajas; los hulls no se juzgan porque no se conoce su relacion con el dibujo). Si queda alguna, "Delete collision inside outline" las borra a mano. *No probado en el juego.*

**Selection** (click en la vista): posicion, **rotacion XYZ (grados)** y **escala XYZ** editables para props, modulos con matriz y mallas (en mallas compartidas por props se editan los props; las mallas no guardan angulos, se muestran los aplicados en la sesion). **Change texture**: lista filtrable de texturas o un PNG, por material.

**Pen**: UNDO CROP siempre visible (tambien Ctrl+Z), **Delete collision OUTSIDE outline**, **Delete geometry OUTSIDE outline** (solo geometria; no toca spawns ni items), Delete inside (geometria / colision).
**Fill**: los rellenos hechos en la sesion se listan: **Delete**, mover todo el relleno arriba/abajo/izquierda/derecha (paso configurable), altura Y y cada punto editable. Cada cambio reconstruye la malla (puede tardar un instante).

**Clima** (seccion "Weather")
* **Lluvia**: en los `.opt` de Marbella/Moonlight es una malla chica (24 quads con `gota_lluvia`, `gota_salpica`, `GOTA_AGUA_01`) en un sector propio lejos del mapa. El editor copia esa malla y su sector desde `mp_dm_marb.opt` (activar/desactivar, ida y vuelta exacta).
* **Tormenta (preset)**: lluvia + cielo `cielo_war` + niebla oscura de Marbella. Rayos/truenos no existen en los datos de Online, por eso no se ofrecen.
* **Luna**: en Moonlight es un decal `luna` alto en el cielo (escala 2000). Casilla para agregarla/quitarla, posicion y tamaño editables.

**Cielo**: la lista incluye todas las texturas `cielo*` (aunque ninguna escena las use); **Import PNG as sky** convierte un PNG a `texs/cielo_<nombre>.tex` (DXT con mipmaps) y lo asigna; **Export sky as PNG** lo guarda en la carpeta `export`.

**Interfaz**
* Titulo de la ventana: **VToyEditor Plus+**.
* **Movimiento libre solo con ALT** (mira con el mouse, WASD en la direccion de la mirada, Espacio/E sube, Ctrl/C baja). En modo edicion WASD solo camina en plano (sin subir ni bajar).
* Cerrar la ventana con cambios sin guardar pregunta: **Save and exit / Exit without saving / Cancel**.
* Cuadro de arriba a la izquierda: agrega las teclas del modo libre; **F1** lo oculta / muestra. Debajo: **CREANDO MAPA: NOMBRE** (escenas nuevas / convertidas / guardadas como) o **MODIFICANDO MAPA: NOMBRE**.
* Vista previa del mapa: marco amarillo con el area exacta que se captura (cuadrado central de la vista).
* Al abrir se carga el **ultimo mapa** usado (`~/.vtoy_editor.json`); si no existe, el primero por orden alfabetico.

Todo probado con tests y datos reales, **sin GPU ni el juego**.

**Icono del programa**: poné un `.ico` en la carpeta `icon\` y corré `build_exe.bat`: el .exe usa el primer `.ico` que encuentre (si no hay, usa el de por defecto). La carpeta `icon` se incluye en el paquete y la ventana del editor usa ese mismo archivo (o un `.png`) como icono. **Barra de tareas** (§33): en Windows el `.ico` se aplica a la ventana con la API de Windows (tamaño grande para la barra de tareas / Alt+Tab y chico para la barra de título), el `.ico` siempre gana sobre un `.png`, y el editor tiene su propia identidad en la barra de tareas (no se agrupa con python.exe). Una carpeta `icon` al lado del .exe tiene prioridad, así se puede cambiar sin recompilar. Si no hay `.ico`, se usa el icono metido en el .exe.

**Pen / Fill: mover puntos**: click izquierdo sobre un punto ya puesto y arrastrar lo mueve (el radio de agarre crece con la distancia de la camara); click en otro lado agrega un punto nuevo. **Library > maps (.opt) > "Import map and create scene"**: el `.opt` (y `.hm`) importado se llama igual que la escena nueva.


## 19. Cuarta tanda

* **Causa de la colision "fantasma" (escaleras que seguian chocando)**: los *hulls* del `.opt` son poligonos 2D guardados como **(x, z, etiqueta)** (la etiqueta vale -32768 ... 8192, no es una altura). El editor los leia como (x, y, z): al borrar por zona o por malla comparaba con la columna equivocada, asi que casi nunca los borraba, y la vista de colision los dibujaba como lineas verticales naranjas interminables. Corregido: borrar colision (por contorno o al borrar una malla) ahora usa x y z; la vista dibuja los hulls planos al nivel habitual del mapa. *No probado en el juego.*
* **Find collision without geometry**: ahora (margen 10, celda 50) marca las cajas sin dibujo cerca en **magenta**, las lista (centro y tamano) con **Go** (lleva la camara) y **Delete** por caja, y **Delete them** las borra todas. Ojo: las paredes invisibles del borde del mapa tambien aparecen; borra solo las que no quieras.
* **Crop map / scene to outline** ya borra geometria y colision fuera del contorno; se sacaron "Delete collision OUTSIDE" y "Delete geometry OUTSIDE".
* **Pen**: click sobre un segmento del contorno inserta un punto ahi (y queda agarrado para moverlo); click sobre un punto lo mueve.
* **Show camera angle (field of view)**: triangulo verde + linea blanca en cada `mp_CStartPoint` (incluye el anillo de 14) y en `mp_CameraStartPosition` mostrando hacia donde miran. Medido en 1589 start points oficiales: el motor mira hacia (sin angulo, cos angulo) en (x, z). El anillo de 14 que genera el editor estaba mal orientado; ahora mira al centro.
* **Al abrir** carga el ultimo mapa y deja la camara donde estaba al cerrar (se guarda cada 5 s y al salir). Antes el selector de vpk borraba la config y por eso no recordaba el mapa.

## 20. Lluvia / tormenta (corrección)

La lluvia de Marbella **no son decals ni una malla**: la malla `gota_lluvia` que se copiaba antes no produce lluvia (se quitó esa función).
La lluvia la crea el código de la DLL del modo (`AddShower`) **solo si el nombre del mapa es exactamente** `nfos\mp_dm_marb.opt`
(`mp_deathMatch`, `mp_deathMatchTeam`, `mp_deathMatchChalet`), `nfos\mp_b_marb.opt` (`mp_deathMarb`, `mp_CaptureTheFlag`) o
`nfos\mp_b_gotico.opt` (`mp_CaptureChucrch`, `mp_CaptureThehall`, estas dos con rayos).

Weather ▸ **Make rain DLL for this map**: indicás la DLL original del juego (p. ej. `mp_deathMatch.dll`) y se genera
`export/mp_deathMatch_<mapa>.dll`, una copia donde la comparación apunta a `nfos\<mapa>.opt`; el scene pasa a usar esa DLL como
módulo principal. La original no se toca. Hay que copiar la DLL nueva junto a las demás DLL del juego (no reemplazar ninguna).
También: `python -c "from vtoy import dllpatch; dllpatch.patch_map_name(src, dst, r'nfos\mi_mapa.opt')"`.
**Sin probar en el juego** (no tengo el juego): si no carga la DLL o no llueve, avisame qué pasa. Alternativa sin DLL:
nombrar el mapa `mp_dm_marb.opt` en una carpeta propia (reemplaza a Marbella, no recomendado).

## 21. Colisión fantasma por hulls grandes + Browse de la DLL

* Los *hulls* (huellas 2D de colisión) se descartaban solo si su **centroide** caía en la zona borrada. Un hull grande (en Malibu hay
  uno de 830 puntos y otro de 102 que abarcan casi todo el laberinto) tiene el centroide lejos, así que nunca se borraba y seguía
  bloqueando el lugar donde borraste la geometría. Ahora, además, se **cortan los puntos** del hull (si tiene más de 4) que caen dentro de la
  zona borrada (borrar objetos, borrar colisión en la selección, crop) o fuera del contorno (crop outside). Los hulls chicos siguen
  borrándose enteros por centroide.
* Weather ▸ **Browse...** abre el selector de archivos para elegir la DLL del juego.

## 22. Carpeta export, DLL propia y look at de la cámara
* Todo lo que se exporta va a la carpeta **`export`** (antes algunos casos usaban `exports`).
* **Export this map as .zip** incluye, en `dll/`, la DLL principal del scene cuando no es una de las 4 de los modos (p. ej. la copia con lluvia).
* CameraStartPosition: "look at" ahora se edita con **heading / pitch / distance** (grados y distancia) y el vector crudo con paso 50.
* Los triángulos de dirección son más chicos (150 en spawns, 250 en cámara).

## 23. Quinta tanda
* **Idiomas**: Language ▸ English / Español / Português. Cada idioma es un archivo en `vtoy/language/` (`en.py`, `es.py`, `pt.py`); para uno nuevo copiá `en.py`, cambiá `NAME` y traducí `TEXT`. `python tools/extract_strings.py --check` lista lo que falta.
* **Ajustes** en `vtoy_editor.json` (junto a `imgui.ini`): `language`, `export_dir`, `restore_last_scene`, `restore_last_view`.
* **Música**: la lista incluye los `.ogg` / `.wav` de la carpeta `musica` del juego (junto a demo.vpk); *Import music* copia un `.ogg`/`.wav` ahí y lo asigna; el zip exportado lo incluye en `musica/`. También podés escribir el nombre del `.ogg` en *Music file*.
* **Objetos animados**: el helicóptero de `mp_dm_asalto` (y el gramófono, el yate...) no usan ninguna DLL editada: son módulos RenderNFO / AnimatedRenderNFO cuya cola nombra un `.KEY` (`varios\Reposo_helicoptero.KEY`). Al colocar un modelo se asigna solo el `.KEY` que le corresponde (mismo nombre, `Reposo_<nombre>`, `<nombre>_anim`...), y en las propiedades del módulo hay un selector **animation (.KEY)** para cambiarlo o quitarlo. (La hélice sonora del helicóptero es un módulo `mp_SoundSource` aparte.)
* El nombre de la textura de un decal se edita en un borrador y se aplica al salir del campo.
* El `.exe` lleva datos de versión (`version_info.txt`): VToyEditor Plus+, v1.0, Lahrenheit, https://github.com/Lahrenheit.

## 24. FPS bajos: usar la tarjeta gráfica dedicada
Al iniciar, `vtoy_editor.log` dice `OpenGL renderer: ...`; si aparece Intel / UHD, el editor corre en la gráfica integrada.
Windows 11 ▸ Configuración ▸ Sistema ▸ Pantalla ▸ Gráficos ▸ agregar `VToyEditor.exe` (o `python.exe`) ▸ Opciones ▸ **Alto rendimiento** (la NVIDIA).
Panel de control de NVIDIA ▸ Administrar configuración 3D ▸ Configuración de programa ▸ elegir el exe ▸ procesador **NVIDIA de alto rendimiento**.
En el editor: *transparent sort = per texture* y ocultar colisión / decals suben los FPS en mapas grandes.

## 25. Reproducir música y animaciones (.KEY)
* **Game mode / sky / spawns / music ▸ Play music / Stop music**: reproduce la pista elegida (la busca en la carpeta `musica` del juego). Usa `pygame` si está instalado (`pip install pygame-ce`, opcional: `requirements-audio.txt`, NO está en `requirements.txt` porque en Python muy nuevos no tiene wheel y rompe el .bat; reproduce `.ogg` y `.wav`), luego `miniaudio`, y en Windows MCI / winsound (sin instalar nada sirven los `.wav`; los `.ogg` dependen de un códec de Windows). Si no puede, el panel dice qué falta.
* **Módulo con modelo ▸ Play animation / Stop animation + speed**: dibuja el modelo animado con su `.KEY` (la copia estática se oculta mientras tanto). Convención verificada con los archivos del juego: la pose de un nodo es la **inversa** de su matriz respecto al padre, cuaternión `(w, x, y, z)`; en el frame 0 coincide con la pose original del NFO (gramofono, grúas, portones, botones de la plaza, rotor, vagones...). Se asumen 30 frames por segundo (ajustable con *speed*). Los modelos con huesos (skin) se mueven de forma rígida por nodo.
* Si el `.KEY` no corresponde a ese NFO (p. ej. `Yate_Helicoptero.KEY` en `Helicoptero.NFO`: solo 3 de 35 nodos coinciden) la animación casi no se ve: elegí otro en *animation (.KEY)*.

## 26. Sonido del helicóptero, ParedT, música .ogg, Python 3.13
* **Helicóptero con sonido**: en `mp_dm_asalto` el sonido es un módulo `mp_SoundSource` aparte (`Helices_N`, `wavs\HELICOPTERO.wav`, misma posición que `helicoptero_N`, sin loop-flag, máx 4448 / mín 25). Al colocar `Helicoptero.NFO` se crea solo ese sonido (y su animación `.KEY`). En las propiedades de cualquier módulo con modelo hay **Add sound here** (pone un SoundSource en su posición; para el helicóptero usa `HELICOPTERO.wav`). El sonido no sigue al modelo: si lo movés, movelo junto con su `Helices_N`.
* **Show ParedT.nfo (wall)** (debajo de *Show camera angle*): oculta/muestra los módulos cuyo modelo es `paredT.NFO` (paredes de mp_Door / mp_Cosa) para ver mejor el mapa. Solo afecta a la vista del editor.
* **Música**: la lista solo muestra los `.ogg` de la carpeta `musica` (los `.wav` ya no aparecen; igual se pueden importar).
* **Python recomendado: 3.13** (las librerías ya tienen versión compilada). `build_exe.bat` avisa si usás otra.

## 27. Barcos gemelos (capturar la bandera 16 vs 16)
Sección **Twin ships (capture the flag)** (cargá `mp_b_loveboat`, o una copia): crea el mapa con **dos barcos paralelos** unidos por **3 pasarelas de madera**.
* **Copia de región** (`vtoy/regioncopy.py`, usable para otros mapas): duplica mallas, props, decals, luces, cajas de colisión y hulls de una caja, desplazados, y los anota en los **sectores hoja** (solo las hojas del árbol de sectores guardan listas; ahora todas las altas de objetos usan solo hojas). El árbol de sectores del mapa termina en x ≈ 2567, por eso el segundo barco va al **oeste** (si queda fuera, el editor lo rechaza: el juego no lo dibujaría ni tendría colisión).
* **Equipos**: barco original (este) = **amarillo**, copia (oeste) = **rojo**; cada bandera va a la **popa** (extremo redondeado, +z) de su barco; 16 spawns por equipo (configurable) sobre su barco, usando las posiciones originales del barco y extras desplazados. Se duplican botiquines, cristales, personajes, sonidos y paredes (ParedT) para el segundo barco.
* **Pasarelas**: plano de `tablones.tex` + caja de colisión, y se abren huecos en las cajas largas de las barandas (colisión) donde aterrizan. La baranda visible queda, pero se atraviesa.
* **Color**: se crean texturas nuevas `METAL-loveboat_rojo/_amarillo.tex` y `loveboat-01_rojo/_amarillo.tex` (solo cambian la banda violeta del casco y los paneles verdes; blancos, puertas y carteles quedan) y las mallas de cada barco apuntan a las suyas. Las originales no se tocan.
* Un solo paso de *Undo* deshace todo (las texturas nuevas quedan en `texs/`).
**Sin probar en el juego.** Para ponerlo en juego exportá el mapa (carpeta `export`) y probá; si se cierra al cargar o falta colisión en algún punto, decime dónde.

## 28. Renombrar mapa (p. ej. `mp_b_piratas`)
Panel de archivo → **Rename map...** Copia la escena, el `.opt`, el `.hm` y la miniatura `texs/<nombre>-tbn.tex` con el nombre nuevo y sigue trabajando sobre la copia. Los originales no se tocan (otras escenas los comparten).
Dependencias del nombre que se actualizan: campos `map` y `heightmap` de la escena (`nfos\mp_b_piratas.opt/.hm`), nombre de la escena, miniatura, nombre del zip de exportación y, si la DLL del modo tiene el chequeo de lluvia, una copia `<DLL>_mp_b_piratas.dll`.
Ojo: el prefijo `mp_b_` define el modo (capturar la bandera); conviene mantenerlo. Si la DLL del modo (`mp_CaptureLoveboat.dll`) contiene el nombre viejo del mapa, el editor avisa con un WARNING (no se puede reescribir con seguridad); no se pudo verificar sin esa DLL.

**Nota (§28):** *Save scene as...* ahora hace lo mismo que *Rename map...*: guarda escena, `.opt`, `.hm` y miniatura `-tbn` con el nombre elegido (siempre, no solo si hay cambios sin guardar).

## 29. Barcos gemelos: piso (.hm), pasarelas y vista previa
* **El piso del juego sale del `.hm`**, no del `.opt`. Antes solo se copiaban mallas y cajas de colisión, así que el barco rojo no tenía piso y los personajes caían. Ahora *Make twin ships* también copia al barco B las caras de piso del `.hm` (`vtoy/hmcopy.py`), amplía el fondo marino y **reconstruye el árbol de sectores** del `.hm` para que cubra el barco nuevo. Cada pasarela recibe además su propia cara de piso (a la altura de los tablones), así que se puede cruzar.
* El `.hm` editado queda en memoria y se escribe al **guardar el mapa** (o con *Save scene as* / *Rename map*): se crea `<escena>.hm` y la escena apunta a él; el `.hm` original compartido (`mp_dm_loveboat.hm`) nunca se pisa. *Undo* también lo deshace.
* Si ya habías generado los barcos con la versión anterior, ese mapa tiene el `.hm` sin el barco B: cargá de nuevo la escena original (`mp_b_loveboat`), apretá *Make twin ships* y guardá.
* **Vista previa del mapa (File > Map preview)**: se captura con el renderizador real (texturas, cielo, niebla); el crash venía del recuadro amarillo de la guía (§35). Si la captura OpenGL fallara, se dibuja por CPU (`vtoy/render/cpu_capture.py`, aproximado) en vez de cerrar el editor. "Capture automatic" encuadra la zona de aparición de los jugadores. Los colores salen de las texturas (aprox., una muestra por triángulo).

## 30. Candados en los módulos
En la lista **Modules** cada módulo tiene un candado a la izquierda (y ahora muestra también su nombre de objeto):
* **Abierto (gris)** = editable. **Cerrado (naranja)** = bloqueado: no se puede seleccionar en la vista 3D (el clic lo atraviesa y toma lo que está detrás), ni mover, rotar, escalar, editar sus campos o borrar. Sí se puede usar *Go to* para ir hasta él, y *Duplicate* da una copia desbloqueada.
* Clic en el candado para cambiarlo. **Lock all / Unlock all** para todos.
* Los candados se guardan por mapa en `vtoy_editor.json` (`"locks"`), no en los archivos del juego; *Save scene as* / *Rename map* los pasan a la copia. Los módulos nuevos empiezan desbloqueados.
* **Mallas y props también tienen candado.** En la ventana DEBUG, sección **Map Mesh**: lista de todas las mallas del mapa (`#índice`, triángulos, texturas, cuántos props la usan) con su candado, filtro por textura o `#índice`, *Lock all / Unlock all*, clic = seleccionar, doble clic o *Go to mesh* = llevar la cámara. Debajo, **Props (instances of meshes)** con lo mismo. En la sección *Selection* también aparece el candado de la malla/prop elegida; bloqueada, sus campos y su textura quedan en gris.
* Las mallas no tienen nombre: el candado las reconoce por su posición y tamaño (sobrevive a recargar el mapa y a que cambien los índices). Si movés una malla desbloqueada y después la bloqueás, vale la posición nueva.

## 31. Barcos gemelos: escaleras sin colisión y bandera agarrada al empezar
* **Escaleras / pisos chicos sin colisión**: el árbol del `.hm` que armaba el editor tenía los 4 hijos de cada sector en otro orden que los archivos del juego (el juego usa: x baja/z alta, x alta/z alta, x baja/z baja, x alta/z baja). El juego buscaba el piso en el cuadrante equivocado: los pisos grandes (cubiertas) igual aparecían, los chicos (escalones) no. Corregido, y ahora se usa también la misma regla de división (más de 9 caras) y la misma profundidad del mapa original: reconstruir el `.hm` original da hoja por hoja el mismo árbol que el del juego.
* **Mapas ya hechos**: panel *Twin ships* → **Rebuild floor collision (.hm) of twin ships** (con la misma separación que usaste) y guardá el mapa. Rehace el `.hm` desde `mp_dm_loveboat.hm` sin tocar el resto de tus cambios.
* **"¡Llevas la bandera!" al nacer**: el mapa original usa `mp_CaptureLoveboat.dll`, una DLL propia del Love Boat que probablemente tiene la posición de las bases/banderas originales metida adentro. Ahora *Make twin ships* pone la DLL estándar `mp_CaptureTheFlag.dll` (opción marcada por defecto), y hay un botón **Use mp_CaptureTheFlag.dll** para mapas ya hechos. Sin probar en el juego.
* Arreglado: *Make twin ships* mostraba "twin ships failed" aunque había funcionado.

## 32. Pasarelas transitables: rampa – pasarela sobre la baranda – rampa
El costado del barco es una pared (cubierta y -107 → borde y -15) más una baranda hasta y 30, y el `.hm` también tiene esas paredes: una tabla a la altura de la cubierta chocaba con el borde. Ahora cada una de las 3 pasarelas es:
* una **rampa** de tablones (`tablones.tex`) sobre la cubierta del barco amarillo que sube hasta el borde,
* una **pasarela plana** apenas por encima de la baranda (y ≈ 38) de pared interior a pared interior,
* otra **rampa** que baja a la cubierta del barco rojo.
Todo con su piso en el `.hm` (las rampas son caras inclinadas, como las escaleras del juego). Las alturas y bordes se miden del `.hm` del mapa (inclinación ≈ 32°, rampas de ≈ 230 de largo).
**Mapa ya hecho**: panel *Twin ships* → **Rebuild gangplanks (ramps over the rails)** (misma separación que usaste) y guardá: saca las tablas viejas y sus cajas de entre los barcos, pone las nuevas y rehace el `.hm`.

## 33. Icono en la barra de tareas
La barra de tareas no muestra el icono del archivo .exe sino el de la **ventana**. Antes la ventana tomaba el primer archivo de `icon\` por orden alfabético (un `.png` viejo le podía ganar al `.ico`) y se lo pasaba a glfw en un solo tamaño. Ahora ver la nota de la sección de *Icono del programa*. Si sigue viéndose el viejo: desanclá el acceso de la barra de tareas y volvé a anclarlo (Windows guarda los iconos en caché).

## 34. Cajas al pie de la pasarela del medio
Las pilas de cajas (props 41–56 = malla `#43`, con sus cajas de colisión 24–39) estaban en el camino de las rampas del medio. Panel *Twin ships* → **Move the crates by the middle gangplank 5 m (both ships)**: mueve 5 m hacia proa (−z) las 4 pilas (los dos costados de los dos barcos), con su colisión y anotadas en los sectores de su nuevo lugar. Los mapas nuevos ya salen así. Apretarlo otra vez no hace nada (ya no hay cajas en esa zona).

## 35. Map preview
El cierre del editor al abrir *Map preview* era el recuadro amarillo de la guía (argumentos de `add_rect` en un orden que imgui-bundle no acepta). Corregido; la captura vuelve a usar el renderizador del editor (sale igual que la vista, con texturas) y el dibujo por CPU queda solo como respaldo.

## 36. Capturas de pantalla
**File → Screenshot (full resolution)** o **F12**: guarda la vista 3D tal cual se ve, a la resolución real de la ventana (en pantalla completa = la del monitor), sin los paneles del editor, como PNG en `screenshots\<mapa>_<fecha>_<hora>.png` (carpeta al lado de demo.vpk). **File → Open screenshots folder** la abre. Lo que el editor dibuja en la vista (cajas de spawns, selección, colisión) sale en la foto si está activado: apagalo en *View* / DEBUG antes si querés la imagen limpia.

## 37. Bases (pedestales) de bandera
En `mp_b_anderguater` las banderas están sobre un pedestal que es **parte del mapa** (malla del `.opt` con textura `bandera y pedestal.tex`, uno rojo y uno amarillo) más su piso en el `.hm` (se puede subir). En `mp_b_garaje` / `mp_b_almacen` son plataformas del propio escenario.
* Panel *Twin ships* → **Add bases under the flags**, o en los campos de un módulo `mp_Flag` → **Add base (pedestal) under this flag**.
* Copia el pedestal del color de la bandera desde `mp_b_anderguater` (con su colisión de piso), lo apoya en el piso que hay bajo la bandera y sube la bandera encima, igual que en ese mapa. No se duplica si ya tiene base.
* Si después movés la bandera, la base no la sigue: borrá la base (Map Mesh, textura `bandera y pedestal`) y volvé a ponerla.
* **Ángulo**: el pedestal de `mp_b_anderguater` está girado 45°; ahora sale **derecho** (lados a lo largo de los ejes del mapa = alineado con el barco). En los campos de la bandera: **base angle (deg)** + **Re-place base here** saca la base que tenga (malla **y** su piso del `.hm`) y la vuelve a poner con ese ángulo en la posición actual de la bandera — usalo también después de mover la bandera. Mover o girar la malla de la base con las herramientas normales **no** mueve su piso del `.hm`: usá este botón.
* **Nivelado**: los pedestales de `mp_b_anderguater` están un poco inclinados (1–1,5°, apoyan en suelo con pendiente); la copia se endereza (la base y su piso del `.hm`) antes de girarla al ángulo pedido.
* El mástil inclinado es el diseño del modelo de la bandera (`bandera_roja.NFO` / `bandera_amarilla.NFO`), igual en todos los mapas.

## 38. Barandas en las pasarelas (que nadie se caiga al agua)
Que la bandera vuelva sola a su base cuando cae al agua es lógica de la **DLL del modo** (`mp_CaptureTheFlag.dll` / `mp_CaptureLoveboat.dll`), no del mapa: el editor no puede agregarlo sin reprogramar esa DLL. Lo que sí puede hacer el mapa es evitar la caída: **opcional** (casilla *handrails on the gangplanks*, apagada por defecto) cada pasarela (rampa – tramo plano – rampa) lleva **barandas a los dos lados**, 110 de alto: un pasamanos de tablones visible + paredes de colisión (cajas del `.opt` y paredes del `.hm`). Se ponen o se sacan con *Make twin ships* o **Rebuild gangplanks** según la casilla, y guardar (ya no borra las cajas de colisión de las cajas de carga que estén cerca).

## 39. DLL del modo a elección
*Game mode / sky / spawns / music* → **Choose mode DLL...**: elegís cualquier `.dll` (por ejemplo `mp_CaptureLoveboat.dll`) y la escena la usa como módulo principal; **Standard DLL of this mode** vuelve a la estándar. Solo se guarda el nombre: la DLL tiene que estar en la carpeta del juego con las demás.
Análisis de las dos DLL de capturar la bandera: `mp_CaptureLoveboat.dll` y `mp_CaptureTheFlag.dll` son **idénticas salvo 8 bytes**: la del Love Boat carga `mp_meneo.dll` (el balanceo de cámara del barco) en lugar de `mp_Camera.dll`. La DLL de escena solo maneja marcador, avisos (`__FlagCapture__`, `__FlagRedAlarm__`, `__FlagYellowAlarm__`), sonidos y la lluvia; qué pasa con una bandera soltada (volver a la base, etc.) no está en ella: está en el módulo de la bandera (`mp_Flag.dll`) y/o en el jugador (`mp_player.dll`).

## 40. La bandera vuelve sola a su base
Análisis de `mp_Flag.dll` (clase `Flag`): en `Flag::Run`, en el **servidor**, cuando la vida del que lleva la bandera llega a 0 la bandera se suelta donde está (`LoseFlag`, que anota la hora). Después, mientras nadie la lleve y no esté en su base, si pasó más de **25000 ms (25 s)** vuelve a la base y avisa por chat. Ese tiempo es una sola constante.
*Game mode / sky / spawns / music* → **dropped flag returns after (s)** + **Make flag DLL for this map**: escribe en la carpeta `export` una copia `mp_Flag@<mapa>.dll` con ese tiempo (0 = vuelve en cuanto muere el que la lleva) y hace que las banderas de **este** mapa la usen. Cambian solo 3 bytes; `mp_Flag.dll` no se toca y los demás mapas siguen igual. **Stock mp_Flag.dll** vuelve a la original. El zip de *Export map* la incluye en `dll/`.
Hay que copiar `mp_Flag@<mapa>.dll` a la carpeta del juego (junto a `mp_Flag.dll`) en el servidor y en la PC de cada jugador. En el editor, un módulo `tipo@algo.dll` sigue contando como `tipo` (se ve y se edita igual).

## 41. Reemplazar una textura con una imagen
Ventana *Scene Textures* → elegí una textura → **Replace from image...**: buscás en la PC un PNG / JPG / BMP / TGA y se convierte directo a `.tex` con el **mismo formato** que la original (DXT1 o DXT5, misma cantidad de mipmaps) y, con *keep the original size* (por defecto), el mismo tamaño. La original se guarda una vez como `.tex.bak`; **Restore original** la vuelve a poner. **Por defecto solo para este mapa**: la imagen se guarda como textura nueva `<mapa>__<textura>.tex` y solo las mallas/decals de este mapa pasan a usarla; la original y los demás mapas no cambian. **Back to the original texture** vuelve a la original. La casilla *change it for ALL maps* sobrescribe el archivo original (con `.tex.bak` y *Restore original*).

## 42. Cada mapa con su propio .opt y .hm
Al guardar el mapa (*Save scene* con cambios en el mapa, *Save scene as*, *Rename map*), el editor **nunca** sobrescribe un `.opt` / `.hm` que usa otra escena: si el mapa usa un archivo compartido (las escenas del Love Boat comparten `mp_dm_loveboat.opt` / `.hm`) o con otro nombre, escribe `<mapa>.opt` y `<mapa>.hm` (o `<mapa>_2...` si ese nombre ya lo usa otra escena) y la escena pasa a apuntar a ellos. Solo se guarda encima un archivo que se llama como el mapa y que ninguna otra escena usa.
**Arreglar archivos compartidos ya modificados**: DEBUG → **Map file backups (.bak)** lista los `.opt` / `.hm` que tienen copia original (`.bak`, la que el editor hizo la primera vez que los sobrescribió) y qué escenas los usan; **Restore** la vuelve a poner. Después, tu mapa nuevo tiene que tener sus propios archivos: cargalo y guardalo de nuevo (o *Rename map*).

## 43. Vista previa: siempre se reemplaza
*Save preview* siempre escribe `texs/<mapa>-tbn.tex`; si el mapa ya tenía una, la anterior queda como `<mapa>-tbn.tex.bak` (solo la última anterior).
**Crash al capturar la vista previa (`glBindTexture` error 1282)**: al capturar se borraba la imagen anterior de la vista previa mientras el panel todavía la mostraba en ese mismo cuadro. Ahora las texturas que se reemplazan (vista previa, *Replace from image*, recarga de texturas) se liberan recién al final del cuadro, y un error de dibujo de un panel ya no cierra el editor.

## 44. Cajitas de los botiquines y del módulo elegido
Los botiquines (`mp_salud`) muestran siempre una cajita **verde** (casilla *Show health packs*), además del modelo, y se pueden elegir con clic sobre ella. El módulo seleccionado (spawn, botiquín, bandera, sonido, cámara) muestra su cajita en **amarillo brillante**, visible a través de las paredes, para saber cuál estás editando.

## 45. Herramientas del mapa (ventana *Map tools*)
Ventana **Map tools** (View → *Map tools window*). Cada sección se abre con un clic. La lógica está en `vtoy/app/state_tools.py` y los paneles en `vtoy/app/editor_tools.py`.

**Para no romper el juego**
* **Map check** — *Check the map* lista errores (rojo) y avisos (amarillo) con **Go to**: spawns / banderas / botiquines sin piso debajo (se caen) o flotando, objetos fuera del área de sectores, nombres repetidos, falta la cámara inicial, equipos sin spawns, banderas ≠ 2 en capturar la bandera, archivos que faltan (mapa / piso / modelo = error; textura / animación = aviso), DLL que no son del juego. Se corre solo en cada guardado y avisa en el log. Por consola: `python tools/vtoy_cli.py check-map <carpeta> <escena.scn>`.
* **Show floor collision (.hm)** (también en View): dibuja el piso del juego — **verde = piso, amarillo = rampa, rojo = pared**.
* **Play in the game** — elegís el `.exe` del juego una vez (se recuerda) y *Save, pack the VPK and play* guarda, rehace `demo.vpk` y lo abre. El mapa se elige en el menú del juego (no se conoce un parámetro para abrirlo directo; hay un campo de argumentos por si lo tiene).

**Para editar más rápido**
* **Grupo**: con la herramienta *Select*, **Ctrl+clic** agrega / quita objetos y **Mayús+arrastrar** hace un rectángulo (módulos y props, no los bloqueados). El grupo se ve en celeste. Mover uno con *Move* mueve todos; también *Move group by offset*, *Lock / Unlock / Delete*. Con *move their collision too* las cajas de colisión de los props / mallas van con ellos.
* **Ajuste**: *grid step* redondea X/Z al mover; *stand on the floor (.hm) when moved* apoya el objeto en el piso (los spawns quedan 18 por encima, como en los mapas originales); *Snap selection now* lo aplica a lo seleccionado.
* **Copias**: *Mirror copy* copia al otro lado del plano X = valor (o Z), girado en espejo y, si querés, cambiado de equipo (equipo 0 ↔ 1, ROJO ↔ AMARILLO, bandera roja ↔ amarilla). *Row of copies* hace N copias con un paso.
* **Measure** (herramienta 7): clic en dos puntos → distancia en unidades y metros, sobre el piso, diferencia de altura y dx/dy/dz.

**Para el diseño**
* **Collision editing** (herramienta 8): clic en una caja de colisión → mover / cambiar tamaño / borrar; *Add box here*, *Box around selection*. Piso del `.hm`: *Add floor here*; con dos puntos medidos, *Invisible wall A-B* (caja + paredes del `.hm`) y *Ramp A-B* (cara inclinada); *Floor faces near here* lista las caras cercanas para borrarlas. Todo con deshacer.
* **Map plan**: *Update plan* saca una vista desde arriba del área de juego y marca spawns por equipo, banderas, botiquines y cámara; clic en el plano lleva la cámara ahí.
* **Pieces**: *Save selection as a piece* guarda el grupo (módulos, mallas — los props se guardan como mallas —, sus cajas de colisión y caras de piso) en `prefabs/<nombre>.vtpf` junto al editor; *Place here* la pone en cualquier mapa, girada si querés. Los archivos de pieza solo pueden contener datos del editor (no ejecutan código).

**Para compartir y mantener**
* **Export this map as .zip** sigue igual (escena, `.opt`, `.hm`, texturas, modelos, animaciones, miniatura, DLL, música) y trae `vtoy_manifest.json`.
* **Install a map from .zip...** (también File → *Install map from zip...*, o `vtoy_cli.py install-map`): copia cada cosa a su lugar; **nunca reemplaza** un archivo que el juego ya tiene (si es distinto lo saltea y lo dice). Anota lo que escribió en `vtoy_installed/` y **Uninstall** borra exactamente eso. Después, *Repackage VPK*.
* **History**: cada guardado deja una copia de escena / `.opt` / `.hm` en `vtoy_history/<mapa>/` (los archivos iguales se guardan una sola vez; quedan las últimas 10). **Restore** vuelve a esa versión (la actual se guarda antes); **Compare** lista qué cambió: módulos agregados / quitados / movidos, DLL, mapa, cielo, música, cantidad de mallas / props / cajas, texturas y caras de piso.

## 46. Vista previa del modelo al elegirlo en un módulo
En los campos de un módulo, la lista **models** ahora muestra el modelo sobre el que pasás el mouse **delante de la cámara**, igual que la ventana *Models (.nfo)* (antes lo cambiaba en el propio módulo y rehacía toda la escena en cada movimiento del mouse). Clic = usar ese modelo; cerrar la lista sin elegir deja el que tenía.

## 47. Crear sólidos (dibujo + colisión juntos)
*Map tools* → **Create solid (with collision)** (`vtoy/solids.py`). Elegís forma, medidas, giro y textura, y un clic pone lo que se ve **y** lo que choca:

| Forma | Qué es | Colisión |
|---|---|---|
| **Plank** (tabla) | losa para caminar encima | caja + piso arriba + 4 paredes |
| **Block** | caja, pilar, plataforma | caja + piso arriba + 4 paredes |
| **Wall** | pared fina y alta | caja + paredes |
| **Ramp** | cuña que sube de un extremo al otro | cara inclinada + fondo + laterales (en el `.hm`, como las escaleras del juego; sin caja) |
| **Handrail** | pasamanos con postes | pared del largo y alto de la baranda (no se puede pisar ni cruzar) |

* **Create here**: en el último punto medido, o donde mira el centro de la vista (el punto es el centro de la base).
* **Create between A-B**: entre los dos puntos de *Measure*; el largo y la dirección salen de ahí. La tabla queda con su cara de arriba a la altura de los puntos; la rampa sube del punto bajo al alto (su altura es la diferencia); pared y baranda se apoyan en ellos.
* La textura es cualquiera del juego (por defecto `tablones.tex`; *Use the Fill texture* toma la que elegiste con Mayús+clic en *Fill*).
* **Delete selection with all its collision**: borra la malla elegida con sus cajas y sus caras de piso / pared. Todo se deshace con Ctrl+Z, y un sólido se puede guardar como **pieza**.
* Las cajas de colisión solo se giran sobre el eje vertical (como en todos los mapas del juego). Las caras del `.hm` nuevas (también las de paredes invisibles y barandas de las pasarelas) siguen ahora el mismo sentido de giro que las del juego.

## 48. Carpeta de "Torrente, el juego" (librería sin duplicados)
**File → Torrente, el juego folder...** (o *Browse* en DEBUG → *Library: Torrente, el juego*). Elegís la carpeta donde está **instalado** el juego viejo (o sus datos ya desempaquetados): si solo hay `.vpk`, se desempaquetan una vez en `tj_unpacked/` junto al editor. La carpeta se recuerda y se carga sola al abrir.

La lista tiene cinco tipos: **models (.nfo)**, **maps (.opt + .hm)**, **old scenes**, **textures** y **music**. Con la casilla **only what my game does not have** (activada) solo aparece lo que tu Torrente Online **no tiene con ese nombre de archivo**, así no se duplica nada; abajo dice cuántos se muestran del total. Importar nunca reemplaza un archivo del juego (una textura distinta con el mismo nombre entra con prefijo; una música con el mismo nombre no se copia).

**Vista previa**: en *models*, al pasar el mouse por un nombre el modelo aparece delante de la cámara **con sus propias texturas**, sin importar nada todavía (el seleccionado queda a la vista).

## 49. Barandillas de barco en las pasarelas
Las barandas opcionales de las pasarelas (*Twin ships → handrails*) ahora son como las del barco: panel de barrotes metálicos (`barandillas_poli.tex`, la misma textura y proporción que la baranda original) + pasamanos de madera arriba. En un mapa ya hecho: marcá *handrails* y tocá **Rebuild gangplanks**. En *Create solid* hay una forma nueva, **Ship railing**, para ponerlas donde quieras (con su pared de colisión). Si el juego no tiene esa textura se dibujan postes de madera.

## 50. Colisión automática desde las mallas (`.hm`)
*Map tools* → **Collision from meshes (.hm)** (`vtoy/autohm.py`). El `.hm` original del juego es exactamente eso: los triángulos de las mallas, mirando para el lado visible (comprobado: 1658 caras del `.hm` del Love Boat son triángulos de sus mallas, con la misma orientación). La herramienta hace lo mismo con lo que selecciones (malla, prop o grupo) o con **todo el mapa**:
* *floors and ramps / walls / ceilings*: qué caras generar. *join triangle pairs into quads*: menos caras. *replace the faces already there*: borra antes las caras que ya había dentro del objeto (se puede repetir sin apilar). *thin two-sided floors*: tablas finas de dos caras siempre caminables. *one collision box around each object*: además una caja.
* **Rebuild the whole height map** (hay que tildar la confirmación): rehace todo el piso desde las mallas; lo agregado a mano se pierde. Los modelos que son módulos (.nfo) no entran: siguen con sus cajas de colisión.
* Un mapa sin `.hm` recibe uno nuevo (`<mapa>.hm`) al guardar. Por consola: `vtoy_cli.py auto-hm <carpeta> <escena.scn>`.

## 51. Importar modelos propios (OBJ)
*Map tools* → **Import model (OBJ)** (`vtoy/objimport.py`). Lee `.obj` + `.mtl` (polígonos, índices negativos, sin normales o sin UV), lo pasa al sistema del motor (escala — 100 = archivo en metros —, espejo en Z, V invertida, *Y up* o *Z up*) y lo agrega como **malla del mapa** donde mirás, con un submesh por material. Las imágenes del `.mtl` (PNG/JPG/BMP/TGA) se convierten a `.tex` **nuevos** (lados potencia de 2, DXT1 o DXT5 si tiene transparencia, con mipmaps); un material sin imagen recibe una textura de su color. Nunca se pisa una textura existente: si el nombre está ocupado se usa `<modelo>_<nombre>`. Con *make its collision* se genera su piso / paredes con la herramienta del punto 50. Límite: 200000 triángulos. Por consola: `vtoy_cli.py import-obj <carpeta> <escena> <archivo.obj> x y z [--scale 100] [--up z]`.

## 52. Pintar caras (cambiar la textura por cara)
Herramienta **9 Paint faces** + *Map tools* → **Paint faces** (`vtoy/facepaint.py`). Elegís textura (escribiendo, con *Use the Fill texture*, o **Mayús+clic** en una cara para tomar la suya) y qué pintar: **un triángulo**, **la zona plana alrededor** (una pared, un piso) o **todo ese material de la malla**. Los triángulos pasan a un submesh nuevo con una copia del material; las coordenadas de textura se mantienen salvo que pongas *re-map* (proyección plana cada N unidades). No cambia el archivo de textura ni otros mapas. Los props comparten malla: se pintan todas sus copias (lo avisa). Mallas con candado no se pintan.

## 53. Luces: vista iluminada
*Map tools* → **Lights (lit view)**. **Importante (corrige lo dicho antes):** el motor **no hornea** la luz en las mallas; ilumina en tiempo real por vértice con las luces del `.opt` (ambiente, direccionales y puntuales con distancia *start/end*) más las texturas `glow_*`. Por eso un barco copiado o una pasarela nueva **no pierden nada**: se iluminan igual que el original donde llegue una luz (y al copiar el barco se copian sus luces).
* **Lit view**: dibuja el mapa con esas luces (las 32 más cercanas a la cámara; la caída entre *start* y *end* es aproximada). **Show the reach of the point lights**: esferas de alcance (color = luz, blanco = brillo completo).
* **Add a point light at the camera** con color y distancias; el resto se edita en DEBUG → *Lights*. El motor no tiene sombras proyectadas.

## 54. Sonidos y partículas
*Map tools* → **Sounds and particles** (`vtoy/particles.py`).
* **Sonidos**: el sonido seleccionado muestra su alcance como esfera (celeste = se oye hasta ahí, blanco = volumen completo adentro); *Show the reach of every sound* muestra todos.
* **Partículas**: el formato de `CParticleSystem` está decodificado (155 emisores del juego se leen y escriben idénticos): textura, velocidad, dispersión, radio, partículas/s, vida, empuje, freno del aire, color y opacidad al nacer / al final, tamaños, sonido. Se editan en DEBUG → *Modules*. *Preview particles* las anima en la vista (el emisor seleccionado siempre); **Add particle emitter here** con presets sacados del juego: humo del barco, humo de fuego, fuente, burbujas, humo de color. El juego **no tiene chispas**: hay un preset *sparks (experimental)* armado a partir de la fuente, a probar en el juego.
* *Preview rain*: rayas de lluvia alrededor de la cámara. La vista previa es aproximada (el mezclado exacto es del juego).

## 55. Prueba de recorrido
*Map tools* → **Walk test** (`vtoy/walk.py`). *Walk from where the camera is* o desde un punto de inicio: **WASD** camina, **Espacio** salta, **Mayús** corre, botón derecho mira, **Esc** termina. El cuerpo choca con lo mismo que el jugador: piso, rampas y paredes del `.hm` y las cajas de colisión del `.opt`, tal como están en ese momento (guardados o no). Si se cae del mapa lo avisa en el log, lo devuelve al último piso y deja un *Go to* al lugar. Velocidad, escalón y salto son estimaciones razonables (no salen del juego): sirve para encontrar agujeros, pisos que faltan y pasos bloqueados.

## 56. Balance de equipos
*Map tools* → **Team balance** (`vtoy/navgrid.py`). *Measure the map* recorre el piso caminable (una grilla por nivel, sin atravesar paredes ni cajas, subiendo escalones y rampas, bajando caídas de hasta 4 m) y calcula por equipo: distancia y tiempo **a la bandera enemiga** (mínimo, promedio, máximo desde sus puntos de inicio), **bandera de vuelta a casa**, a su propia bandera y **al botiquín más cercano**; avisa de spawns sin piso o desde los que no se llega. El veredicto compara el ataque completo (ir + volver): *balanced* (< 3 %), *slight advantage*, *clear advantage*. Las rutas se dibujan en la vista y en el *Map plan*. Los mapas originales dan 0,0–0,6 % de diferencia. Por consola: `vtoy_cli.py balance <carpeta> <escena.scn>`.

## 57. Botiquines: `unk_string1`, `unk_string2` y tiempo de reaparición
En los 665 botiquines de todos los mapas del juego esos dos textos están **vacíos**; son los dos textos comunes a los módulos con modelo (nombre de animación `.KEY` y uno sin uso). Ahora aparecen con ese nombre. El dato propio del botiquín es **health** (0 = 50). **No hay tiempo de reaparición en el mapa**: lo decide `mp_salud.dll`. Para cambiarlo haría falta ese DLL y hacer una copia parcheada, como con la bandera (punto 40).

## 58. Armas permitidas por mapa
DEBUG → *Game mode / sky / spawns / music* → **Weapons allowed on this map**. Cada jugador lleva un arma por **grupo** (teclas 1–5): 1 cuchillo · 2 pistola · 3 uzi / escopeta / rifle / cetme · 4 pesadas (bazooka, lanzagranadas, metralleta, lanzallamas, bengalas) · 5 minas. Destildás los grupos que no querés y **Make weapons DLL for this map** escribe una copia del DLL de modo del mapa (`<DLL>_<mapa>.dll`, en la carpeta de exportación y dentro del zip del mapa) que no entrega esos grupos; la escena pasa a usarla. El DLL del juego no se toca.

Cómo funciona (visto en `mp_CaptureTheFlag.dll` / `mp_CaptureLoveboat.dll` y `mp_player.dll`): el DLL de modo reparte las cinco armas en dos lugares — al crear al jugador (`NewWeapon`) y en cada reaparición (`ClearWeapons` + `ActiveWeapon`) — y "tener" un arma es una marca por arma que pone esa llamada. La copia cambia la llamada del grupo por dos `pop` (mismo tamaño, se puede volver atrás con *All weapons again*). Sin el grupo 3 el jugador nace con la pistola en la mano; el cuchillo no se puede quitar.

* Si el mapa tiene **armas en el suelo** (`mp_generador`) de un grupo desactivado, el panel lo avisa y **Remove those pickups** las quita (el Love Boat no tiene ninguna).
* Otros modos (deathmatch, etc.): funciona si su DLL reparte las armas igual; si no, lo dice ("unknown mode DLL") y no escribe nada.
* Como el DLL de la bandera: la copia tiene que estar en la carpeta del juego del servidor y de cada jugador. **No probado en el juego.**

## 59. Opciones de vista guardadas
Todo lo de *View options*, el menú View y las casillas mostrar / ocultar (más el campo de visión) se guarda en `vtoy_editor.json` y vuelve al abrir el editor.

## 60. Autos (`mp_CCar`) indestructibles
`mp_CCar` es el módulo del auto que explota; en la escena no tiene ningún dato de "vida" (lo decide su DLL). En los campos del módulo: **Make it indestructible (scenery + collision box)** lo convierte en `RenderNFO` (el mismo modelo, solo dibujado: nada lo puede romper) y agrega una caja de colisión de su tamaño y giro para que siga frenando jugadores y balas. **All the cars of the map** lo hace con todos (menos los que tengan candado). Se deshace con Ctrl+Z. Para dejarlo como auto "de verdad" pero con más vida haría falta `mp_CCar.dll`.

## 61. Pasarelas una por una (agregar, mover, ensanchar, quitar)
DEBUG → *Twin ships* → **Gangplanks: add, move, remove**. Las pasarelas se reconocen en el propio mapa (no se guardan aparte), así que la lista funciona en mapas ya hechos.
* Cada pasarela: **posición a lo largo de los barcos** (negativo = proa), **ancho**, **barandillas**, *Go to* y *Remove*. **Apply the changes** las rehace: las tablas, las rampas, las barandillas, las cajas de colisión y el piso (`.hm`) se mueven o se quitan juntos; el resto del mapa no se toca.
* **New gangplank**: *Wide one at the bow* propone la cuarta — posición −4800, **640 de ancho (el doble)**, con barandillas — en la zona de la proa donde los cascos se afinan; *Where the camera is* usa la posición de la cámara. La pasarela mide sola el borde de cada cubierta en ese lugar (ahí queda de ~28 m de largo en vez de ~10) y pasa por encima de las barandas con una rampa de cada lado.
* No deja superponer dos pasarelas ni ponerlas donde no hay cubierta. *Rebuild gangplanks* y *Rebuild floor collision* ahora respetan las pasarelas que tenga el mapa.

## 62. Exportar el mapa con todas sus dependencias
*File → Export map…* ahora mete en el zip **todo** lo que la escena nombra:
* escena, `.opt`, `.hm`, miniatura, cielo, todas las texturas de las mallas y decals;
* cada modelo (`.nfo`) de cada módulo — también los de módulos que el editor no desarma — con sus texturas;
* **animaciones (`.key`)**: antes no entraba ninguna (el nombre viene relativo a `keys/`, p. ej. `varios\puerta_open.KEY`, y se buscaba mal). Ahora van todas las que nombra cada módulo (puertas y botones tienen dos) y además las que el juego carga por el nombre del modelo (`<modelo>.KEY`, `Reposo_<modelo>.KEY`…);
* texturas de las partículas, **sonidos** (`wavs/` de las fuentes de sonido), **música** y los DLL propios del mapa (modo, bandera, armas).

El log dice cuántos archivos fueron de cada tipo y lista los que el mapa nombra pero **no se encontraron** (así se ve si falta algo). *Install map from zip* también coloca `wavs/` en la carpeta de sonidos del juego, sin reemplazar nada.

## 63. Ocultar objetos en el editor (el ojito)
Al lado de cada candado hay un **ojo**: en la lista de módulos, en *Map Mesh* (mallas y props) y en el panel del objeto seleccionado. Clic = ese objeto **deja de dibujarse en el editor** (ojo gris tachado) para que no tape lo que estás editando; clic otra vez = vuelve.
* El objeto **sigue en el mapa**: se guarda, se exporta, choca y lo cuentan todas las herramientas (colisión, prueba de recorrido, balance, *Map check*). Solo no se ve, y por eso tampoco se puede cliquear en la vista (sí desde la lista).
* **H** oculta lo seleccionado (y el grupo); **Mayús+H** o *Show all* muestra todo. También en el menú View. Arriba de las listas dice cuántos hay ocultos.
* Se recuerda por mapa en `vtoy_editor.json`, igual que los candados. Ojo: las capturas y la miniatura del mapa salen como se ve, sin lo oculto.

## 64. Escuchar los sonidos del mapa
* En los campos de cualquier módulo que nombre un sonido aparece una fila **Play / Stop** por cada `.wav`: las fuentes de sonido (`mp_SoundSource`), las puertas y botones (traen su propio sonido), módulos sin decodificar, y los emisores de partículas (suena la fuente de sonido a la que apuntan).
* En `mp_SoundSource` hay además una lista **sound of the game** con todos los sonidos disponibles: elegir uno lo pone en el módulo y lo reproduce.
* *Map tools → Sounds and particles → Emitters and sounds of this map*: cada sonido de la lista tiene su **Play**.
* Suena una vez; con **loop** se repite hasta tocar *Stop*. Usa el mismo reproductor que la música (en Windows los `.wav` se reproducen sin instalar nada). Si el archivo no está, dice en qué carpetas lo buscó (`wavs` junto a `demo.vpk` y dentro de los datos desempaquetados).
* Es para oír qué sonido es: no simula la distancia ni el volumen del juego (eso lo muestran las esferas de alcance).

## 65. Luces y decals: seleccionar, mover, ir, duplicar, borrar
En DEBUG → *Lights* y *Decals*, cada luz / decal tiene ahora los mismos cinco botones que los módulos: **Select**, **Move here** (lo trae a donde está la cámara), **Go to**, **Duplicate** (copia al lado, queda seleccionada) y **Delete** (la X sigue estando).
* **Seleccionados** se comportan como cualquier objeto: herramienta *Move*, **G** para arrastrar, **Q** copia, **Supr** borra, Ctrl+Z deshace. En la vista se marcan con una cajita amarilla; la luz puntual seleccionada muestra además su alcance (esfera *end* y *start*). El panel del objeto seleccionado muestra sus campos.
* **Show the lights in the view** / **Show the decals as boxes in the view**: dibuja una cajita por luz (amarillo claro) o decal (rosa) y permite **seleccionarlos con clic** en la vista. Apagado por defecto (hay mapas con más de 300 luces).
* No tienen candado ni ojito.

## 66. DLL del mapa al exportar, candado/ojo en luces y decals, luces gemelas, distancia de dibujado
* **DLL al exportar**: el DLL de modo (y el de la bandera) se busca ahora en: la copia que hizo o cargó el editor, la carpeta de exportación, junto a `demo.vpk` y **`comun\bin\release`** (o `bin\release`) de la instalación, subiendo desde la carpeta de datos, sin importar mayúsculas. Si no aparece, el aviso lista las carpetas donde buscó.
* **Borrar una luz cerraba el editor**: arreglado (pasaba al borrar cualquier luz que no fuera la primera de la lista).
* **Candado y ojo en luces y decals**: en las listas y en el panel del seleccionado. Con candado no se pueden cliquear, mover ni borrar; ocultos no se dibujan (y la luz oculta no ilumina la *Lit view*). Siguen en el mapa.
* **Twin ships → Lights: the same on both ships**: copia las luces puntuales del barco A (amarillo) al B (rojo), reemplazando las que tuviera. Con *mirrored* cada luz queda del lado opuesto de su barco, así los dos se iluminan como un reflejo respecto del agua que los separa. Si el sol / la luz ambiente estaban guardados dos veces, deja uno.
* **Distancia de dibujado** (DEBUG → escena, junto a *Camera far plane*): el juego no dibuja nada — mapa, modelos, jugadores — más allá del **plano lejano de la cámara** de la escena. El Love Boat trae 11000 y los barcos gemelos miden más. **See the whole map** lo sube a lo que mide el mapa de punta a punta (y corre la niebla si quedaba antes). **Full detail at any distance** quita las versiones simplificadas de las mallas que cambian con la distancia (algunas terminan en un solo triángulo).

## 67. Sombreado tipo mp_b_garaje, restaurar detalle, piezas de otros mapas, menos cierres
* **Capa de sombreado** (*Map tools → Shading layer*): lo que hace que mp_b_garaje y otros no se vean planos **no es la niebla ni las luces**: sus mallas tienen una **segunda textura multiplicada** encima de la normal (`glow_galo.tex`: centro blanco, borde oscuro), con un segundo juego de coordenadas que es una proyección plana repetida cada ~6–7 m (medido en mp_b_garaje). Bajo cada "mancha" la textura queda con su color; entre manchas se oscurece. Las manchas de color (`glow_galo_amar`, `_azul`) además tiñen.
  * Elegís la textura de mancha, cada cuántas unidades se repite, y se la das a la selección (un prop cambia su malla: todas sus copias) o a todo el mapa. Las manchas quedan centradas en la cámara. *Remove it* la saca.
  * **Make my own spot texture**: crea una `glow_<nombre>.tex` nueva con brillo en el centro, en el borde y tinte. Centro más oscuro que el borde = una **sombra** en el medio (debajo de un objeto, por ejemplo, con la mancha centrada ahí y del tamaño del objeto).
  * **El editor no dibuja esta capa**: se ve en el juego. No probado en el juego.
* **Restore detail at a distance** (debajo de *Full detail at any distance*): vuelve a poner las versiones simplificadas de las mallas. Desde esta versión, *Full detail* guarda lo que saca (carpeta `lods/` junto al editor) y *Restore* lo devuelve exacto. Para mapas a los que ya se les había sacado antes, las busca en los mapas originales del juego por la forma de cada malla (un barco copiado encuentra su original y las versiones lejanas se mueven con él).
* **Piezas de otros mapas** (*Map tools → Pieces of other maps*): elegís un mapa del juego, filtrás por textura (p. ej. `crist`), pasás el mouse por una pieza y aparece frente a la cámara; *Bring it here* la agrega al mapa actual como malla nueva, con su colisión opcional. El juego junta muchas cosas separadas en una sola malla: **Split it in its separate parts** las separa y podés traer solo una. Las texturas son las del juego (compartidas): no se copia nada; el mapa de origen no se toca. (En mis datos el comercial es `mp_dm_comercial.opt`; `mp_dmt_comercial` usa ese mismo mapa.)
* **Cierres del editor**: el que pasaba al borrar luces venía de comparar objetos del mapa entre sí (Python comparaba sus números de a uno y fallaba); ahora todos los objetos del mapa y de la escena se comparan por identidad, que era lo que el editor necesitaba. Además: un error en cualquier panel o en la vista 3D ya no cierra el editor (queda en el log una vez), Dear ImGui repara lo que un panel dejó abierto, girar / escalar fuentes de sonido y partículas (que solo tienen posición) ya no se intenta, y copiar algo que ya no está en la escena da un aviso en lugar de fallar. Probé cada tipo de objeto con cada herramienta (mover, girar, escalar, copiar, borrar, deshacer) en un test automático.

## 68. Lock all en luces y decals, ver lo que alumbra una luz, colisión según la forma de la malla
* **Lock all / Unlock all** en DEBUG → *Lights* y *Decals*: bloquea o desbloquea todas de una vez (después no se pueden cliquear, mover ni borrar).
* **Ver lo que alumbra una luz** (en la luz seleccionada o abierta en la lista):
  * Un texto dice qué hace: la **ambiental** alumbra todas las caras del mapa igual, desde todos lados, esté donde esté (por eso su cubo no dice nada: su posición no importa) y marca lo más oscuro que puede quedar un lugar; la **direccional** es un sol: alumbra todo el mapa desde un lado sin límite de distancia, con el ángulo desde arriba / abajo y qué porcentaje de las superficies del mapa la miran.
  * **See only this light in the lit view**: la *Lit view* se prende y muestra **solo esa luz**: lo que queda negro es lo que no alumbra. *Light with every light again* (en *Map tools → Lights*) vuelve a todas.
  * En la vista: una **grilla de flechas** con la dirección del sol delante de la cámara, **rayos en todas direcciones** para la ambiental, el **cono** de un foco y el alcance de una puntual. Se apaga con *Show where the selected light shines*.
* **Colisión según la forma de la malla** (*Map tools → Collision from meshes*, al final): en vez de una caja tan grande como todo el objeto, una **caja fina por cada lado plano** (barandillas, vallas, carteles — aunque doblen esquinas o estén lejos entre sí dentro de la misma malla, como hace el juego al juntarlas por textura) y una caja ajustada, girada como la pieza, por cada pieza sólida. Grosor de los lados planos y altura mínima configurables.
  * *Boxes from the mesh shape (selection)* para lo seleccionado.
  * Con **texture contains** (p. ej. `barandilla`): solo los triángulos con esa textura. *Select the ones without collision* selecciona los objetos que no tienen (menos de la mitad de su superficie dentro de una caja o junto a una pared del .hm); *Boxes from the mesh shape for all of them* se las pone a todos en el mapa (con *only the ones without collision*, deja igual los que ya tienen). Bloqueados y ocultos no se tocan. Ctrl+Z deshace.
* **mp_dm_carretera**: de las 20 piezas con textura de barandilla, 4 no tenían colisión (las tres largas de la ruta — mallas 102, 138 y 139, de hasta 27 m — y la 99, cubierta a medias). Recibieron 15 cajas finas que siguen cada tramo. Las otras 16 ya tenían (cajas o paredes del .hm), incluidas las bajitas de la terraza. No probado en el juego.
* **Crear sólido → Crear entre A-B**: ahora los puntos se eligen desde el mismo panel. *Marcar A y B en la vista* activa la herramienta Measure (7): el primer clic en la vista pone A y el segundo pone B. Otra opción es *A = acá* / *B = acá*, que toman el punto al que mira el centro de la vista. El panel muestra A y B (o "sin elegir") y el largo entre los dos. Si apretás *Crear entre A-B* sin los dos puntos, se activa Measure y el log explica qué hacer.
* **Medir con valores escritos a mano** (*Map tools → Measure* y *Crear sólido*): A y B ahora son campos X / Y / Z. Se pueden arrastrar, o escribir un número con doble clic (o Ctrl+clic) en el campo. Un punto que todavía no está elegido tiene un botón *Escribir A* / *Escribir B*, que lo pone donde mira la vista para que lo corrijas desde ahí. La distancia y *Crear entre A-B* usan los valores escritos.
* **Cambiar un sólido ya creado, con su colisión** (*Crear sólido*): si seleccionás un sólido hecho con *Crear sólido* (*Crear acá* o *entre A-B*), aparece **Sólido seleccionado** con su posición X/Y/Z (centro de abajo), giro, largo, ancho, alto y textura. Cambiás los valores y apretás **Aplicar (malla + colisión)**: se rehacen juntos lo que se ve, su caja de colisión y sus paredes / piso del .hm (las viejas se borran). Un Ctrl+Z vuelve todo atrás. El editor recuerda cómo hiciste cada sólido de cada mapa, también después de cerrarlo.
  * Las herramientas **Move / Rotate / Scale** mueven solo lo que se ve; la colisión queda donde estaba. Para un sólido, usá estos campos.
  * Los sólidos hechos antes de esta versión no tienen guardado cómo se hicieron: hay que borrarlos con *Borrar selección con toda su colisión* y crearlos de nuevo.
* **Girar cualquier caja de colisión** (*Collision editing*, herramienta 8): además de centro y medio tamaño, ahora tiene **giro (grados)**.
* **Exportar también las DLL de los módulos**: el zip lleva en `dll/` **todas** las DLL que usa la escena: la del modo y la de cada tipo de módulo (`mp_CCar.dll`, `mp_SoundSource.dll`, …), también las originales del juego. Las busca en `comun\bin\release` de la instalación (y en las demás carpetas de antes), sin importar mayúsculas. Las que no encuentra salen en la lista de faltantes. **Instalar mapa desde zip** las copia en la carpeta donde el juego tiene sus DLL (`comun\bin\release` si la encuentra), y nunca reemplaza una que ya exista y sea distinta.
* **Buscar módulos** (DEBUG → *Modules*): un campo **buscar** filtra la lista. Podés escribir un tipo (`mp_door`, `mp_soundsource`) o una palabra del nombre, el modelo, el sonido o la animación (`gaviota`), sin importar mayúsculas. Con varias palabras tienen que estar todas (`gaviota mp_soundsource`). Muestra "N de M módulos" y botones para **seleccionar**, **bloquear / desbloquear** y **ocultar / mostrar** los que aparecen.
* **Guardar como / Renombrar mapa no dejaba**: si la DLL de modo tenía clima (`the comparison string is never referenced`), el error cortaba el guardado **después** de haber escrito el `.opt` nuevo. Ese archivo a medio guardar bloqueaba todos los intentos siguientes ("save as failed: …\mp_x.opt"). Ahora:
  * si no se puede hacer la copia de la DLL para el nombre nuevo, se guarda igual con la DLL que tenía, y un aviso lo dice;
  * si algo falla a mitad de camino, se borra lo que alcanzó a escribir;
  * un `.opt` / `.hm` con el nombre nuevo que **ninguna escena usa** (como el que dejó el error) se aparta como `<nombre>.opt.old` (no se borra) y el guardado sigue;
  * si lo usa otra escena, o ya hay una escena con ese nombre (aunque esté en otra subcarpeta), el mensaje lo dice claro y no se reemplaza nada.
* **Nombrar el .opt / .hm como la escena** (DEBUG, al lado de *Rename map*): aparece cuando la escena usa archivos con otro nombre (p. ej. `mp_dm_laberintomalibu.scn` con `mi_dm_laberintomalibu_t.opt`). Guarda el mapa y la colisión como `mp_dm_laberintomalibu.opt` / `.hm` y la escena pasa a usarlos. Los viejos quedan como estaban. Debajo se ven los nombres de los archivos que usa la escena.
* **Actualizar escenas / Actualizar mapas**: ahora releen todo de verdad, también los mapas y modelos que ya estaban en memoria. Si cambiaste un archivo por fuera del editor, al cargarlo se lee el del disco. En el log dice cuántas escenas y mapas encontró.
* **Icono en la barra de tareas**: no había ningún icono en la carpeta `icon`, y como el editor tiene su propio botón en la barra de tareas de Windows (no agrupado con Python), ese botón salía en blanco. Ahora viene un icono propio (`icon\vtoy.ico` / `vtoy.png`: una V blanca con un + naranja), y si la carpeta queda vacía el editor lo dibuja solo. Para el **.exe**: copiá la carpeta `icon` nueva junto a `VToyEditor.exe` (alcanza para la ventana y la barra de tareas) y volvé a correr `build_exe.bat` para que el archivo .exe también lo tenga. Si lo tenías anclado a la barra, desanclalo y volvé a anclarlo (Windows guarda el icono viejo).
* **Icono en la barra de tareas (2)**: el diálogo de *Choose demo.vpk* se abría antes de que el editor le dijera a Windows quién es. Windows quedaba entonces con la identidad de Python para todo el proceso, y por eso salía la pluma. Ahora la identidad del editor se fija apenas arranca, antes de cualquier ventana. Además los diálogos de archivos (elegir demo.vpk / carpeta, importar, carpeta de *Torrente, el juego*) llevan el icono del editor.
* **Icono con el .exe**: el .exe ya es un programa propio con su icono, así que ahora la identidad aparte para la barra de tareas se usa solo cuando el editor corre desde Python. Así la consola y la ventana del editor quedan en el mismo botón, con el icono. Para tener **solo la ventana del editor, sin consola**: `build_exe_sin_consola.bat` (o `build_exe.bat noconsole`). Los mensajes y errores siguen yendo a `vtoy_editor.log` junto al .exe. En auto-py-to-exe es *Window Based*.
* **Consola y log desde el menú** (*Settings*, arriba):
  * **Mostrar la ventana de consola**: la muestra o la oculta mientras el editor corre. En un .exe compilado sin consola, abre una nueva y los mensajes pasan a salir ahí. A esa consola se le saca la X, porque cerrar la consola cierra el editor; se oculta desde el mismo menú.
  * **Escribir vtoy_editor.log**: prende o apaga el log (si se apaga y se vuelve a prender, sigue el mismo archivo).
  * Las dos opciones se recuerdan (`console` y `log` en `vtoy_editor.json`) y se aplican al abrir el editor. Con el log apagado, un cierre por error no deja rastro: dejalo prendido mientras pruebes cosas.

## 69. Herramientas nuevas (Map tools)
* **Recorrido de varios puntos**: marcás A, B, C… con clic en la vista (*Marcar puntos en la vista*), o con *Agregar punto acá*, y podés corregir cada punto con X/Y/Z. Con *Cerrado*, el último vuelve al primero. Después:
  * **Crear a lo largo del recorrido**: una baranda, pared, tablón, etc. por tramo, cada uno con su colisión y editable después (*Sólido seleccionado*). Todo el recorrido se deshace con un solo Ctrl+Z.
  * **Poner copias a lo largo del recorrido**: copias del objeto seleccionado (prop, modelo o malla) cada N unidades, giradas como el tramo y apoyadas en el piso. Quedan seleccionadas.
* **Pincel de objetos**: seleccionás uno o varios objetos (Ctrl+clic) y apretás *Usar los objetos seleccionados como pincel*. Con *Pintar* activado, cada clic en la vista desparrama N copias en un círculo, al azar entre los del pincel, giradas y de tamaño variable, separadas por lo menos X unidades y apoyadas en el piso. *Desparramar acá* hace lo mismo sin clic. Cada clic se deshace por separado.
* **Bajar al piso / alinear / repartir**: apoya la selección y el grupo en el piso que pisan los jugadores. *Alinear X / Y / Z* les da el valor del primero seleccionado, o el más bajo / más alto. *Misma distancia entre ellos* deja los dos extremos donde están y reparte el resto en línea recta.
* **Buscador de caídas y trampas** (tarda unos segundos, sin congelar el editor): recorre el mapa como un jugador desde cada punto de aparición. En **rojo** marca los bordes sin piso del otro lado (te caés del mapa). En **naranja**, los lugares a los que se puede caer pero de los que no se sale caminando. Cada uno tiene *Ir*. Es una búsqueda aproximada (no conoce los saltos): son lugares para revisar, no errores seguros.
* **Revisión de puntos de aparición**: avisa de los que están dentro de una pared o caja, en el aire o sin piso, y de los que ven en línea recta un punto del otro equipo (a la altura de los ojos; cuentan las paredes, las mallas y las cajas).
* **Mapa de carga**: cuenta los triángulos por cuadrado de 15 m y los pinta en la vista de verde (liviano) a rojo (pesado), con la lista de los más pesados y *Ir*. Los transparentes (hojas, rejas, vidrios) cuentan triple, porque son los que más cuestan. Ojo: el número de triángulos transparentes del log al cargar está inflado, porque el editor los parte en pedazos para ordenarlos; este cuenta los reales.
* **Limpiar colisión**: busca cajas **duplicadas**, cajas **dentro de otra** y cajas **solas** (sin nada del mapa cerca), y las marca en rojo. Las dos primeras se borran con un botón. Las solas se revisan de a una (*Ir* / *Borrar*), porque muchas veces son paredes invisibles a propósito en el borde del mapa.
* **Texturas: buscar / reemplazar**: lista de texturas del mapa por triángulos y objetos (*Usar* la copia al campo), y reemplazo en todo el mapa o solo en la selección. Muestra también las texturas que nombra un material pero que ningún triángulo usa: ahora **no se exportan**.
* **Sectores**: el juego divide el mapa en sectores y dibuja desde cada uno lo que ese sector lista. *Rehacer los sectores* agrega cada malla, prop y caja de colisión a todos los sectores donde está ahora (no saca nada). Úsalo si algo que moviste lejos desaparece desde ciertos lugares en el juego. No probado en el juego.
* **Animaciones (.key): velocidad**: elegís una animación de la escena (o escribís su nombre), la velocidad (2 = el doble de rápido, 0,5 = la mitad) y un nombre. Se crea un `.key` nuevo al lado del viejo (nunca encima), con los cuadros recalculados y los sonidos de la animación corridos con ella. Si hay un módulo seleccionado, puede pasar a usar la nueva. No probado en el juego.
* **Luces direccionales y ambientales "que vuelven a su lugar"**: no es un error del guardado. En el `.opt` del juego un sol (direccional) guarda **solo su dirección** y una luz ambiental **solo sus colores**: no tienen posición, porque alumbran todo el mapa igual. Al guardar no había dónde escribir la posición, así que al volver a cargar aparecían en 0,0,0. Ahora el editor recuerda dónde dejaste sus marcas (`light_marks` en `vtoy_editor.json`) y el panel de la luz lo aclara. Moverlas no cambia nada en el juego; lo que cuenta es la **dirección** (sol) y el **color**.
  * Los mapas del juego tienen hasta **3 soles** y siempre **una sola luz ambiental**. *Revisar el mapa* avisa si hay más de una ambiental (el juego podría no tener en cuenta las demás) o más de 3 soles. Para más luz ambiental, subile el color a la que tenés.
  * Duplicar un sol o una ambiental avisa que su luz se suma a la otra en todo el mapa.

## 70. Luz pareja en los barcos gemelos, clima, recorridos, simulación de partida y más
* **Luz igual en los dos barcos** (*Twin ships → Lights: the same on both ships*): el barco B es una **copia del A corrida en X**, no un espejo. La opción "espejada", que estaba activada por defecto, ponía cada luz del lado opuesto, así que cada parte del barco B quedaba alumbrada distinto que la misma parte del A. Ahora:
  * **Alumbrar los dos barcos igual** copia cada luz de A al **mismo lugar** de B. Los soles y la luz ambiental ya son iguales para los dos.
  * **Comparar cuánta luz tiene cada barco** calcula el brillo promedio de cada barco con todas las luces y las partes alumbradas distinto, con botones *A* / *B* para ir a cada una. En verde si la diferencia es menor al 3 %.
  * La forma espejada sigue en *otras formas*, sin tildar.
* **Clima y cielo**: presets *Día, Atardecer, Noche, Tormenta, Niebla*. Cambian el cielo (si el juego tiene uno que corresponda), el color y la distancia de la niebla y, si querés, la luz ambiental y los soles. Se ve en la vista y se deshace con Ctrl+Z.
* **Animaciones: recorrido**: *Mostrar por dónde van los modelos animados* dibuja en celeste el camino de cada modelo animado (helicóptero, barco…). *Hacer el recorrido nuevo* crea un `.key` nuevo con el recorrido más grande o más chico y/o corrido, y el módulo seleccionado pasa a usarlo. También la copia más rápida/lenta ahora cambia bien el nombre guardado dentro del módulo. No probado en el juego.
* **Simulación de partida, en todos los modos**: cada punto de aparición corre por el camino más corto a donde lo manda el modo:
  * capturar la bandera: a la bandera enemiga y de vuelta;
  * destruir el objetivo: al objetivo;
  * deathmatch por equipos: hacia el otro equipo;
  * deathmatch: a un botiquín y al medio.

  Dibuja los recorridos por color de equipo, marca en blanco dónde y cuándo se cruzan primero (en segundos), y lista los lugares por donde pasan más recorridos.
* **Armado del modo de juego (parejo)**: elegís el modo, marcás Base A y Base B y apretás *Armarlo*. Pone N puntos por equipo en círculo alrededor de cada base mirando a la otra, las banderas en las bases (CTF), el objetivo en el medio (DO) y botiquines de a pares a la misma distancia de cada base (solo si el mapa no tiene). En deathmatch reparte los puntos por todo el piso caminable, lo más separados posible. Los bloqueados no se tocan.
* **Huecos en el piso**: rendijas entre dos pisos del .hm donde se traba un pie o se cae un jugador (en rosa). **Objetos enterrados**: mallas y props que quedan totalmente debajo de todo piso (en violeta), con *Seleccionar* para borrarlos.
* **Cambios desde una versión guardada**: elegís una versión del historial y marca en la vista lo nuevo (verde), lo sacado (rojo) y lo movido (amarillo): mallas, props, cajas de colisión y módulos.
* **OBJ para Blender** (*Import model (OBJ)*, abajo): *Exportar OBJ* saca la selección (o todo el mapa) con sus texturas en PNG y sus cajas de colisión como material `collision`. Al importarlo, esas caras vuelven a ser cajas, y *Importar donde estaba al exportar* lo pone en el lugar de origen. 1 unidad del OBJ = 1 m.
* **Buscador de comandos y atajos**: **Ctrl+P** abre un buscador. Escribís parte del nombre de cualquier herramienta o sección y Enter la abre o la ejecuta (↑/↓ para elegir). En *Atajos* le asignás tu tecla a cualquier comando (Ctrl+1, Shift+F5, Alt+G…); se guarda en `vtoy_editor.json`.
* **Modelos que cambian a uno simple de lejos**: algunos modelos (.nfo) traen dos o más versiones y el juego pasa a la más simple desde cierta distancia. Por ejemplo, `yate_anim.NFO` de *Torrente, el juego* tiene 277 triángulos de cerca y 116 desde 35 m. Si el módulo seleccionado tiene uno de esos, su panel lo muestra en naranja ("más simple desde X m") con el botón **Detalle completo a cualquier distancia (este modelo)**. Ese botón crea `<modelo>_hd.NFO` al lado del original, que no se toca, con las versiones lejanas desactivadas (su distancia pasa a 100 km, la misma que usan los modelos de una sola versión). El módulo y todos los que usan ese modelo pasan a usar la copia, y la exportación la lleva con el mapa. No probado en el juego.
  * `yate_spinelli.NFO` tiene **una sola versión** (779 triángulos): si es ese el que cambia, el botón lo dice. Lo que cambia entonces es otra cosa, por ejemplo una malla del mapa con versiones lejanas (para eso está *Full detail at any distance* del mapa).
* **Recorrido de varios puntos: mover los puntos como con la Pluma**: con *Marcar puntos en la vista* activado:
  * clic en un punto: lo agarrás y lo arrastrás. Se mueve a su misma altura; con **Ctrl** apretado se pega a lo que está bajo el mouse, como una pared o un techo;
  * clic en una línea entre dos puntos: agrega un punto ahí, ya agarrado;
  * clic en otro lado: agrega un punto nuevo, y si mantenés apretado lo podés acomodar antes de soltar;
  * **Alt+clic** en un punto: lo saca.

  El punto agarrado se ve amarillo.
* **Colisión sola a lo largo de los puntos** (para una baranda que ya está pero deja pasar): en *Recorrido de varios puntos* tildá **Solo colisión (invisible, sin textura)**, o dejá la textura vacía, y apretá *Crear a lo largo del recorrido*. Pone cajas de colisión invisibles del ancho y alto elegidos, paradas sobre los puntos y giradas como cada tramo. En los tramos que suben o bajan se cortan cada 2 m para seguir la pendiente, y se solapan un poco en las esquinas para no dejar huecos. No agrega nada visible. Antes, sin textura, el sólido no se creaba y no quedaba colisión.
  * Lo mismo desde **Crear sólido**: *Crear a lo largo de los puntos del recorrido (A, B, C …)* usa los puntos marcados en *Recorrido de varios puntos* con la forma, el ancho y el alto de ese panel. Con la textura vacía hace solo colisión.
* **Medir con más puntos que A y B** (herramienta 7, *Measure*): cada clic agrega un punto (A, B, C, D…), sin límite. Ya no empieza de nuevo al tercer clic: para empezar de nuevo está *Clear*.
  * Clic en un punto: lo arrastrás (a su altura; con Ctrl se pega a lo que está bajo el mouse). Clic en la línea entre dos puntos: agrega un punto en el medio. Alt+clic en un punto: lo saca.
  * En la vista se ve la letra de cada punto y la distancia de cada tramo. En el panel: cada punto con X/Y/Z (y una x para sacarlo), cada tramo con su largo, el largo en el piso y la altura, el **total**, la distancia en línea recta del primero al último y cuánto ocupan todos (ancho × largo × alto).
  * *Escribir C* (o la letra que siga) agrega un punto donde mira la vista. *Usarlos como puntos del recorrido* los pasa a *Recorrido de varios puntos*.
  * Las herramientas que usan A-B (sólido entre A-B, pared invisible, rampa) toman los dos primeros.
* **Autos indestructibles, uno tras otro**: después de *Make it indestructible* el auto pasa a ser un RenderNFO de verdad (antes conservaba su tipo de mp_CCar por dentro) y sigue seleccionado. Con varios autos seleccionados (Ctrl+clic) aparece *Los N autos seleccionados*.

## 71. La colisión acompaña a los objetos, armas una por una, formas, Map tools ordenadas
* **Copiar muchos objetos y moverlos juntos** (Q con un grupo seleccionado): antes se copiaba solo el objeto principal y el grupo que se movía eran los originales. Ahora **se copia todo el grupo** y las copias quedan seleccionadas y siguen al mouse.
* **La colisión va con el objeto** (*Construir → Grupo*, opción **La colisión acompaña a mallas / props**, activada por defecto): las cajas de colisión y las caras de piso / pared del `.hm` que están dentro de una malla o un prop:
  * se **mueven**, **giran** y **escalan** con él (con G / R / T, con los campos de la selección o moviendo un grupo; en un grupo cada pieza se mueve una sola vez);
  * se **copian** con él (Duplicar, Q, filas de copias, copia espejada). Con Q, la colisión de la copia se crea donde la soltás, no encima del original;
  * se **borran** con él: al borrar una malla o un prop se van también sus caras del `.hm`, no solo las cajas.

  Si la apagás, como antes: solo se mueve lo que se ve.
* **Mallas**: además de moverse, girarse y escalarse, ahora se escalan **distinto en cada eje** (por ejemplo 2 × 1 × 1), siguiendo sus propios ejes aunque estén giradas. Siguen sin poder girarse ni escalarse las mallas que son el molde de props: esas se editan desde sus props.
* **Armas una por una** (*Weapons allowed on this map*): en los grupos con varias armas (3: uzi / escopeta / rifle / cetme; 4: bazuca / lanzagranadas / ametralladora / lanzallamas / bengalas; 5: minas) elegís *la que elija cada jugador* o **solo** una. Por ejemplo, *cuchillo, pistola y rifle*: grupos 1, 2 y 3 con "solo rifle", 4 y 5 destildados. O *cuchillo, pistola y ametralladora*: 3 destildado y 4 con "solo ametralladora". La copia de la DLL se hace siempre desde la DLL original del juego: en vez de leer el arma que eligió cada jugador en su perfil, le da a todos esa arma (también la que tiene en la mano al nacer). No probado en el juego.
* **Puntos de aparición al piso**: en el panel de un `mp_CStartPoint`, *Al piso (donde hay colisión)* lo apoya sobre el piso de colisión que tiene debajo (20 unidades arriba, como los del juego; si está hasta 2,5 m por debajo de un piso, sube a ese piso). *Todos los puntos de aparición al piso* hace lo mismo con todos menos los bloqueados.
* **Color del punto de aparición seleccionado**: amarillo si es del equipo 0, **rojo** si es del equipo 1.
* **Map tools ordenadas**: arriba hay botones por categoría: *Todo, Construir, Colisión, Aspecto, Jugabilidad, Revisar, Juego y archivos*. Muestran solo las herramientas de esa categoría. Ctrl+P sigue buscando cualquiera por nombre.
* **Formas** (*Construir → Formas*): caja / cubo / rectángulo, cilindro, cono, rampa, escalera, pirámide, pared, disco, o **dibujadas por puntos**: contorno A, B, C… con altura (sirve cualquier forma, también cóncava), rectángulo por 2 esquinas, círculo por centro y borde. Los puntos se marcan con *Medir*.
  * Tamaño (ancho / alto / profundidad), giro, lados (redondez), escalones, textura de **relleno** (o la de *Relleno*) y cada cuánto se repite.
  * **Vista previa** en líneas amarillas en el lugar donde va a quedar, que se actualiza al cambiar cualquier valor, antes de apretar *Crear*.
  * Con *sólido* tiene colisión: cajas que siguen la forma y caras de piso / pared en el `.hm`. Rampa, escalera, cono y pirámide llevan solo caras de piso, para poder subirlas caminando. Queda seleccionada y se mueve / gira / escala como cualquier malla, con su colisión.

## 72. Mapas de Counter-Strike 1.6 (.bsp), vaciar una zona, armas una por una (nueva vista)
* **Importar un mapa de Counter-Strike 1.6** (*Map tools → Construir → Importar un mapa de Counter-Strike 1.6 (.bsp)*): elegís el `.bsp` (Half-Life / CS 1.6, versión 30) y lo pone en tu mapa:
  * una malla con textura por cada textura, con las mismas coordenadas de textura que en CS;
  * colisión: una caja detrás de cada cara (solo giradas en vertical, como las del juego), una caja alrededor de cada `func_wall` (las cajas de aim_map), y caras de piso / pared en el `.hm` (todas menos las que miran hacia abajo);
  * puntos de aparición desde sus `info_player_start` (CT → equipo 0) e `info_player_deathmatch` (T → equipo 1), mirando a donde miraban en CS, apoyados 20 unidades sobre el piso nuevo y corridos lo mínimo si quedaban pegados a un escalón; con *hacerlo deathmatch por equipos* la escena pasa a DMT;
  * se omiten `sky`, `aaatrigger`, `clip`, `null`, triggers, etc.

  **Escala**: 1 unidad de CS = 2,54 cm (tamaño real; el campo lo deja cambiar). **Giro**: 90° pone el eje Y de CS a lo largo del X del juego. **Lugar**: el centro del piso del mapa de CS va al punto elegido (*Ponerlo donde mira la vista* o escribiendo X/Y/Z). Antes de importar muestra cuánto ocupa (ancho × largo × alto).

  **Texturas**: el `.bsp` no trae las texturas (están en los `.wad` de CS), así que cada textura de CS se dibuja con una de Torrente. Viene una sugerida por el nombre (arena → `SUELOS_03`, paredes de arena → `catedra_muro`, cajas → `caja1` / `caja2`, hormigón → `muro_liso`, zócalos → `muro_base`, puerta → `porton_arabe`…) y cada una se puede cambiar (o poner la de *Relleno*) y elegir **cuántas veces se repite** donde la de CS se repetía una vez.
* **Vaciar una zona**: *vaciar el lugar antes* (en el importador) saca todo lo que está **entero** dentro de lo que va a ocupar el mapa nuevo: mallas, props, cajas de colisión, paredes del `.hm` y módulos (menos la cámara). **El piso queda** (las mallas y caras del `.hm` que no suben más de 15 unidades sobre el piso más bajo de ahí) y también lo que está solo en parte adentro (por ejemplo las gradas de un estadio). Lo bloqueado no se toca. Para una zona más grande: *Vaciar una zona: entre los puntos A y B de Medir*.
* **Armas una por una** (*Weapons allowed on this map*), ahora con **cada arma separada**: en cada grupo aparecen todas sus armas para elegir:
  * 1: cuchillo (siempre); 2: pistola (sí / no);
  * 3: uzi, escopeta recortada, rifle, cetme, *todas (elige cada jugador)* o *ninguna*;
  * 4: bazuca, lanzagranadas, ametralladora, lanzallamas, pistola de bengalas, *todas* o *ninguna*;
  * 5: minas de proximidad, minas remotas, *todas* o *ninguna*.

  Abajo dice cómo queda: por ejemplo *Este mapa: cuchillo, pistola, cetme, lanzagranadas, minas de proximidad*. En un grupo se puede elegir **una** arma o **todas**: el juego no tiene forma de dar dos armas de un grupo sin las demás. *Make weapons DLL for this map* hace la copia de la DLL del modo para ese mapa (desde la DLL original del juego). No probado en el juego.

### mp_dm_entrenamiento como aim_map (DMT 16 contra 16)
Hecho con esas herramientas: se vació el rectángulo de la cancha (las paredes `MUROS`, las columnas, los vidrios y los carteles que había adentro; quedan el césped, la línea del borde y todo el estadio), se importó `aim_map.bsp` en el centro de la cancha (escala real, 56 × 38 m, paredes de 8,7 m), 16 puntos del equipo 0 y 16 del equipo 1 donde estaban los de CS, y la escena pasó a **deathmatch por equipos** (`mp_deathMatchTeam.dll`, la del juego, va en el zip). Los botiquines del mapa original (fuera de la cancha) quedan como estaban.

## 73. Mapas nuevos desde un .bsp con sus texturas (.wad), destruir el objetivo con dos sitios (A y B)
* **Texturas del .wad**: en *Importar un mapa de Counter-Strike 1.6 (.bsp)* hay un campo *paquetes de texturas (.wad)* (varios separados con `;`, o *Buscar .wad...*). *Usar las texturas del .bsp / .wad* convierte cada textura que esté en el `.bsp` mismo o en esos `.wad` en una **textura nueva del juego** (`.tex`, llevada a tamaño potencia de 2, con mipmaps; las que empiezan con `{` quedan transparentes) y la pone en la tabla. Nunca reemplaza una textura del juego: si el nombre está ocupado por otra imagen, la nueva se llama `cs_<nombre>`. Las que no están en ningún `.wad` siguen con una textura de Torrente parecida (arena, paredes de arena, cajas, hormigón, zócalos, puertas, camino → `SUELO_coliseum1`, roca → `SUELOS_05`…).
* **Modo al importar**: *dejar el modo de la escena*, *deathmatch por equipos* o **destruir el objetivo (sus sitios de bomba A y B)**, y *puntos de inicio por equipo* (por ejemplo 16: de los que tenga el mapa se quedan los 16 más juntos de cada equipo, en sus lugares originales). Los puntos de inicio sin dirección en el mapa miran al centro del mapa. Se apoyan en el piso donde se camina, también en el borde de una rampa.
* **Destruir el objetivo con dos sitios**: con ese modo, cada `func_bomb_target` del mapa se vuelve una zona de bomba (`mp_BombZone`, el modelo y la configuración de la de *mp_do_ruinas*) en el piso del sitio, con un radio según su tamaño: la `tgt_a` se llama **`bombZone`** y la `tgt_b` **`bombZone_B`**.
  * El modo DO del juego (`mp_DestroyTheTarget.dll`) solo termina la ronda cuando explota el objeto llamado `bombZone`. La bomba ya se puede plantar en cualquier zona de bomba de la escena, pero si volaba la segunda, la ronda no terminaba. Por eso el editor hace una **copia de la DLL para ese mapa** (`mp_DestroyTheTarget_<mapa>.dll`) que también revisa `bombZone_B`: 9 instrucciones nuevas en el espacio libre del final del código, sin tocar nada más (ni relocaciones). La DLL del juego no se modifica. Hay que copiarla a la carpeta del juego en el servidor y en cada PC (el zip la trae y *Instalar mapa desde zip* la pone).
  * El radar sigue marcando solo `bombZone` (A).
  * *Map tools → Jugabilidad → Dos sitios de bomba*: lista las zonas, *Segunda zona de bomba acá (copia de bombZone)* y *Hacer la DLL que cuenta las dos*. Si después cambiás las armas del mapa, la copia nueva conserva la segunda zona.
  * El chequeo de modo acepta una zona, o dos con esa copia de la DLL.
* **Un mapa nuevo entero**: abrí un mapa del juego del modo que quieras (se quedan su cielo, el sol, la luz ambiente y la cámara), *Guardar como* con el nombre nuevo y después: **1. Vaciar este mapa** (saca mallas, props, decals, colisión, caras del `.hm`, luces puntuales y módulos), **2. Importar** en 0, 0, 0 y **3. Sectores nuevos** (arma de cero el árbol de sectores que usa el juego para saber qué dibujar, a medida del mapa nuevo).
* **Más rápido**: las cajas de colisión de un `.bsp` grande se agregan todas juntas (antes, con miles de cajas, tardaba minutos).

### mp_do_dust2 (de_dust2 de CS 1.6, DO 16 contra 16)
Hecho con esas herramientas a partir de `mp_do_madrid` (su cielo, su sol y su configuración): 21 mallas, 3540 cajas de colisión y 3352 caras de piso / pared. Las 13 texturas que trae el `.wad` adjunto (puertas y paredes con las flechas A / B, el piso de la X del sitio A, la roca, los créditos…) están convertidas. Las demás texturas de dust2 están en el `cs_dust.wad` de CS, que no vino, y por eso usan texturas de Torrente parecidas. 16 puntos de inicio por equipo en los lugares originales (CT → equipo 0, el que defiende en DO; T → equipo 1, el que ataca). Zonas `bombZone` en el sitio A y `bombZone_B` en el B, la bomba (`mp_Bomba`) en la base de los T, 3 botiquines en cada base y la cámara de inicio sobre el mapa. Modo DLL: `mp_DestroyTheTarget_mp_do_dust2.dll` (la copia que cuenta las dos zonas). No probado en el juego.

## 74. La prueba de caminar choca con autos, puertas y objetos de la escena
En el juego, los módulos con modelo (autos `mp_CCar`, puertas `mp_Door`, `RenderNFO`, `mp_Cosa` como `paredT.NFO`, `cglass`, la moto, el vagón del metro, las zonas de bomba…) son sólidos por su propio objeto, aunque el mapa no tenga cajas de colisión ahí. La prueba de caminar solo usaba el `.hm` y las cajas del mapa, así que el personaje los atravesaba.

Ahora el mundo de la prueba agrega cajas que siguen la forma de cada parte del modelo de esos módulos, giradas con el módulo (con su posición, giro y escala). Un par de barandas da dos cajas, no una que tape el paso. Se saltean las partes chicas (menos de 80 cm, como las gaviotas) y las enormes (más de 25 m, como el mar, las olas o el cielo). Lo mismo usan el chequeo de puntos de aparición (un punto adentro de un auto se marca), *Al piso*, la simulación de partida y las demás herramientas que miran por dónde se camina. Se puede pararse arriba (por ejemplo en el techo de un auto). Las cajas se recalculan solas cuando un módulo se mueve. Los objetos que se levantan (botiquines, armas, la bomba, banderas) y los puntos de aparición no chocan. Son cajas, no los triángulos: en objetos con huecos (un arco, un portón abierto) puede chocar un poco antes que en el juego. Las puertas se toman cerradas.

## 75. Cielo: todas las escenas que lo usan
En *Sky*, debajo del cielo elegido, ahora aparece **la lista completa** de las escenas que lo usan (*la usan N escenas:* y todos los nombres, que se acomodan en varias líneas). Antes mostraba solo las 3 primeras y "...". El mismo cielo escrito con otras mayúsculas (por ejemplo `CIELO_A.tex` y `cielo_a.tex`) ahora cuenta como uno solo: el número del desplegable y la lista coinciden.

## 76. Agua, puertas y vidrios de los mapas de CS; puntos de inicio repartidos por todo el piso
* **Entidades de los `.bsp`**:
  * `func_water` (piletas, agua): se dibuja **semitransparente** (con la transparencia del mapa, `renderamt`) y su superficie es **piso**: como en Torrente no se nada, se camina sobre el agua en vez de quedar atrapado en el fondo. No tiene cajas de colisión.
  * `func_door` / `func_door_rotating`: las puertas quedan **abiertas** (no se ponen; en el juego no se abrirían). Si un brush tiene `origin`, se lo pone en su lugar.
  * `func_illusionary`: se ve, pero se atraviesa.
  * Vidrios y otros brushes con `rendermode` de textura y `renderamt` menor a 255: su textura sale semitransparente cuando la convierte *Usar las texturas del .bsp / .wad* (solo si esa textura no se usa también en algo sólido).
  * Triggers, zonas de compra y de rehenes, escaleras invisibles, etc.: no se ponen.
* **Repartir puntos de inicio por todo el piso** (*Map tools → Jugabilidad → Revisar puntos de inicio*, abajo): *N puntos de inicio* + **Repartirlos por todo el piso**. Reemplaza los puntos de inicio por N nuevos, lo más separados posible entre sí, en **todos los pisos a los que se puede ir caminando desde los actuales y volver** (no en un pozo ni arriba de un techo sin subida). Siempre sobre el piso mismo (no arriba de una caja o un mueble), 20 unidades sobre él, con lugar alrededor (sin pared, caja ni objeto a menos de 40 unidades), nunca en el agua, mirando al centro del mapa. Equipos alternados 0 / 1. Los bloqueados se quedan.
* En el importador, el modo **deathmatch (puntos de inicio por todo el piso)** hace eso solo, con tantos puntos como tenían los dos equipos juntos (o 2 × *puntos por equipo*).
* *Sectores nuevos* ahora también abarca dónde están los módulos (la cámara de inicio queda dentro del área de sectores).

### mp_dm_pool_day y mp_dmt_pool_day (fy_pool_day de CS 1.6, de Squall)
Hechos a partir de `mp_dm_madrid` / `mp_dmt_madrid` (cielo, sol y configuración): las 26 texturas que trae el `.bsp` (azulejos, casilleros, el cartel de reglas, la pileta…) convertidas, la pileta semitransparente y caminable por arriba, las puertas abiertas.
* **DMT**: 16 contra 16 en las dos bases originales (CT → equipo 0, T → equipo 1), 3 botiquines en cada base.
* **DM**: 32 puntos de inicio repartidos por todo el piso, todos en el piso de la planta baja, separados al menos 1,2 m, ninguno en la pileta; 6 botiquines también repartidos entre ellos.

Los zips traen `creditos_fy_pool_day.txt` con las notas originales del autor (el instalador lo ignora). No probados en el juego.

## 77. Mapas negros en el juego, piletas como huecos, el importador de CS arreglado, mapa nuevo desde cero
* **Mapas negros en el juego (mp_do_dust2, mp_*_pool_day)**: no eran las luces (tienen dos soles y la luz ambiente de Madrid). Las mallas nuevas copiaban el **bloque de color del material** (ambiente / difuso / especular) de otra malla del mapa. En un mapa recién vaciado no había ninguna, así que quedaba **todo en cero**, y el juego dibuja esos materiales negros con cualquier luz (en el editor se veían bien). Ahora un material nuevo sin otra malla de donde copiar lleva el bloque de los materiales del juego (ambiente 1, difuso 0,68, especular 1), igual que todos los de los mapas originales. También pasa con las formas, el relleno y los OBJ importados.
  * *Revisar el mapa* lo marca como error (*N meshes tienen un material sin color…*), y *Map tools → Aspecto → Texturas* tiene **Arreglar materiales negros** para los mapas ya hechos.
  * *Revisar el mapa* también avisa si el mapa no tiene ni sol ni luz ambiente.
* **Piletas como huecos** (importador: *agua (piletas)* → **un hueco: el que entra se cae fuera del mapa**): no se pone el agua ni el fondo de la pileta, las paredes de la pileta se ven pero no son sólidas, y a los pisos y techos que hay debajo se les recorta el rectángulo de la pileta (con sus coordenadas de textura), así que no queda nada donde caer: se cae fuera del mapa. Los puntos de inicio y los botiquines nunca quedan arriba de un hueco (los repartidos solo van donde hay piso y se puede volver; *Revisar puntos de inicio* marca *sin piso abajo*). La otra opción, *un piso*, es la de antes.
* **Importar un mapa de CS 1.6 no funcionaba**: el panel se cortaba al dibujar la tabla de texturas (faltaba una función del editor) y no llegaba al botón *Importar*. Arreglado y probado apretando los botones de verdad.
* **Mapa nuevo desde cero** (*Map tools → Construir → Mapa nuevo desde cero (suelo y paredes)*):
  * nombre, modo (deathmatch, por equipos, captura la bandera, destruir el objetivo; el nombre toma el prefijo del modo), forma (**rectángulo, cuadrado, círculo, octógono, L**), medidas en cm (ancho y profundidad, o lado o diámetro), alto y grosor de las paredes, texturas del suelo y de las paredes (o la de *Relleno*), jugadores por equipo;
  * **Crear el mapa nuevo** hace la escena con su propio `.opt` y `.hm` (cielo, sol y configuración de la escena de Madrid de ese modo), el **suelo** (una losa de 30 cm con colisión), las **paredes** alrededor (una por lado, solapadas en las esquinas, con colisión), y lo del modo:
    * DMT / B / DO: los jugadores de cada equipo en filas en las dos puntas del lado más largo, mirando al centro;
    * DM: el doble de puntos de inicio, repartidos por todo el suelo;
    * B: las banderas detrás de cada base; DO: la zona de bomba del lado del equipo 0 y la bomba del lado del equipo 1;
    * 4 botiquines, la cámara de inicio y los sectores. Queda guardado y abierto.

### Mapas rehechos
`mp_do_dust2`, `mp_dm_pool_day` y `mp_dmt_pool_day` con los materiales con color. Las dos de pool_day tienen las piletas como huecos: ningún punto de inicio ni botiquín sobre ellas. No probados en el juego.

## 78. Armas una por una: cada arma con su propia munición
El problema: un arma fijada por el mapa (por ejemplo, solo cetme en el grupo 3) recibía la munición del arma que el jugador había elegido en el menú del juego. Si elegía la uzi, el cetme salía con las 210 balas de la uzi (6 cargadores) en vez de sus 120 (3 cargadores).

El juego da la munición en dos momentos:
* **Al crearse el jugador**: las balas que su perfil tiene para el arma que eligió en el menú.
* **Al renacer**: una tabla de la DLL del modo, buscada con el arma de su perfil.

La copia de la DLL ahora, en cada grupo con un arma fijada:
* al crearse, le da **las balas de esa arma** según la tabla de la misma DLL (por ejemplo, cetme 120, uzi 210, escopeta 30, rifle 20, bazuca 2, lanzagranadas 4, ametralladora 50, lanzallamas 200, pistola de bengalas 10, minas 4);
* al renacer, busca la tabla con **el arma fijada**, no con la del perfil.

Así un arma fijada siempre tiene la misma munición que cuando se la elige normalmente en el menú, elija lo que elija el jugador. Los grupos sin arma fijada quedan con el código original del juego. Si se rehace la DLL con otra arma, o con *la que elija cada jugador*, la munición también cambia o vuelve a la original. En *Weapons allowed on this map* se ve cuántas balas recibe cada arma fijada. No probado en el juego.

## 79. Colisiones invisibles en las rampas de los mapas de CS; las piletas-hueco ahora hacen caer
* **Paredes invisibles en mp_do_dust2** (en el medio, saliendo de la base de un equipo, en la rampa de la base del otro): cada cara del `.bsp` llevaba detrás una caja de colisión, y como las cajas del juego solo giran en vertical, la caja de una **rampa** (o de una pared de roca inclinada) quedaba parada sobre ella como una pared invisible a la altura de su punto más alto. dust2 tiene 585 caras inclinadas. Ahora las cajas son solo para caras verticales (hasta 10° de inclinación) y pisos planos; las rampas y paredes inclinadas son sólidas por sus caras del `.hm`, que es lo que usa el juego para caminar. En la prueba de caminar del editor, antes desde la base T no se llegaba a ningún sitio; ahora se llega a A (≈134 m), a B (≈123 m) y a la base CT.
* **Las piletas-hueco no hacían caer** (mp_*_pool_day): el juego solo deja caer a un jugador si abajo hay algún piso; sin nada abajo, se camina por encima del hueco. Ahora, 60 m debajo de cada pileta-hueco hay un piso invisible del tamaño de la pileta: el que entra cae y no sobrevive la caída. Los puntos de inicio repartidos nunca van ahí (no se puede volver).
* Rehechos: `mp_do_dust2`, `mp_dm_pool_day`, `mp_dmt_pool_day` y también `mp_dm_entrenamiento` / `mp_dmt_entrenamiento` (aim_map tenía algunas caras inclinadas). No probados en el juego.

## 80. Texturas de cualquier .wad en el importador; mp_dmt_aim_map
* En la tabla de texturas del importador de `.bsp` se puede escribir el **nombre de una textura de los `.wad` cargados** (por ejemplo `out_snd1` de `halflife.wad`): al importar se convierte en una textura nueva del juego, sin reemplazar ninguna, y se usa para esa textura de CS. Sirve cuando el `.wad` no tiene las texturas propias del mapa.
* **mp_dmt_aim_map**: aim_map como mapa propio (su escena, `.opt` y `.hm`, con el cielo y el sol de `mp_dmt_madrid`), deathmatch por equipos, 16 contra 16 en los lugares originales de cada lado (CT → equipo 0, T → equipo 1), 4 botiquines, la cámara de inicio y los sectores nuevos. Las texturas propias de aim_map (`-0Sand`, `csSandWall`, `SandCrt…`, `MltryCrte…`) están en `cs_dust.wad` de Counter-Strike; `halflife.wad` no las tiene, así que se dibujan con las más parecidas de ese `.wad`: arena `out_snd1`, paredes `out_wall1a`, hormigón `out_wall8`, zócalos `out_wall9`, puerta `out_w1dr1`, cajas `crate01` / `crate02` / `crate05` y las militares `xcrate9d`. Con `cs_dust.wad` se pueden poner las originales. No probado en el juego.

### Con cs_dust.wad
`mp_dmt_aim_map` y `mp_do_dust2` rehechos con sus texturas originales de `cs_dust.wad` (arena, paredes de ladrillo arenoso, zócalos, cajas de madera y militares, puertas, camino). En dust2 las últimas tres que no están ahí (`white`, `generic011`, `~fifties_lgt2`) salen de `halflife.wad`. Todas son texturas nuevas del juego (si un nombre ya existe con otra imagen, la nueva lleva `cs_` delante). No probados en el juego.

## 81. Varios .wad a la vez en el importador de mapas de CS 1.6
En *Importar un mapa de Counter-Strike 1.6 (.bsp)*, los paquetes de texturas son ahora una **lista**:
* **Agregar .wad (varios a la vez)...**: el selector deja marcar varios archivos juntos (Ctrl / Shift + clic).
* **Agregar todos los .wad de una carpeta...**: por ejemplo la carpeta `cstrike` o `valve` del juego, con todos sus `.wad` de una vez.
* Cada `.wad` de la lista muestra cuántas texturas tiene y **cuántas son de este mapa**. Con la **x** se saca uno de la lista, y *Limpiar* la vacía. Un `.wad` repetido no se agrega dos veces.
* Abajo se ve cuántas de las texturas del mapa están en los paquetes cargados, por ejemplo *13 de las 13*.
* Si dos paquetes tienen una textura con el mismo nombre, se usa la del primero de la lista.

*Usar las texturas del .bsp / .wad* y los nombres de texturas de `.wad` escritos en la tabla buscan en todos los de la lista.

## 82. Colisiones de los mapas de CS sacadas de su "clip hull" (lo que el jugador choca en CS)
Hasta ahora las paredes y pisos del `.hm` salían de las caras **visibles** del `.bsp`. Pero en CS lo que el jugador choca no son las caras que se ven: el `.bsp` guarda aparte el **clip hull** (hull 1 = jugador de pie), que tiene todos los bloques sólidos **más los bloques CLIP invisibles** que puso el autor del mapa:
* **Escaleras**: en CS casi todas tienen encima una rampa CLIP invisible para subirlas sin saltitos. Ahora esa rampa está en el `.hm`, así que se suben igual que en CS.
* **Paredes invisibles del autor** (bordes del mapa, techos y cornisas a los que no se debe subir, esquinas suavizadas): ahora también frenan al jugador, como en CS.
* **Objetos que se chocan** (cajas, barriles, autos, columnas, puertas fijas, barandas hechas con `func_wall`): salen del hull con su forma real, también los que tienen partes inclinadas o redondeadas.
* Lo que en CS no se choca sigue sin chocarse: `func_illusionary`, agua, zonas de compra/bomba, puertas que se abren, escaleras de mano (`func_ladder`, el juego no tiene trepar).

Cómo se hace: el hull de CS es el sólido "engordado" por la caja del jugador (32 × 32 × 72 unidades). El importador recorre el árbol del hull, toma el borde exacto entre lo sólido y lo vacío y lo devuelve a su lugar real: cada cara se corre la medida de la caja; donde la superficie dobla hacia afuera (el borde de un escalón, de una cornisa) se recorta, y donde se encuentra con otro sólido (una pared parada sobre el piso) se alarga, así las paredes llegan hasta el piso y los pisos hasta las paredes, sin rendijas. Si lo que hay al otro lado de un borde cambia a mitad de camino (un piso que corre a lo largo de una pared que se termina), la cara se parte ahí. Las cajas de colisión del juego siguen saliendo de las caras visibles (paredes verticales y pisos planos, nunca en rampas).

Si el `.bsp` no tiene clip hull (por ejemplo uno compilado sin él), se usa como antes las caras visibles.

Mapas rehechos con esto: `mp_do_dust2`, `mp_dmt_aim_map`, `mp_dm_pool_day`, `mp_dmt_pool_day` (las piletas siguen siendo huecos con el piso mortal debajo). En la prueba de caminar del editor se llega desde la base T a A, a B y a la base CT en dust2, y de base a base en aim_map y pool_day. **No probado en el juego.**

## 83. Destruir el objetivo: el tiempo de la bomba y qué pasa a las 0:00
En **Map tools > Jugabilidad > Destruir el objetivo: sitios de bomba y la bomba**, debajo de las zonas, está **La bomba**:
* **Segundos desde que se planta hasta que explota** (el juego trae 20).
* **A las 0:00 esperar a una bomba plantada** (casilla): si el reloj llega a 0:00 con una bomba plantada, la ronda no termina. El reloj pasa a mostrar los segundos que le quedan a la bomba (+1). Si explota, ganan los atacantes; si la desactivan, el reloj se acaba otra vez y ganan los defensores. Es como en CS.
* **Qué hace el juego sin esto** (revisado en sus DLL): el tiempo de la C4 **no se suma al reloj**. A las 0:00, `mp_ContadorTiempo` avisa `__timeout__` y la DLL de DO termina la ronda en ese momento: ganan los defensores aunque la bomba esté plantada.

Las dos cosas van en la copia de la DLL de modo del mapa (`mp_DestroyTheTarget_<mapa>.dll`, donde también están la segunda zona y las armas). Hay que copiarla en la carpeta del juego, en el servidor y en la PC de cada jugador; la exportación del mapa la incluye.

**Corrección (la primera versión no funcionaba en el juego):** la bomba que se planta **no es** la `bomba` de la escena, que es solo la que se levanta del piso. Al plantar, el arma bomba (`mp_bomb.dll`) crea un objeto nuevo con la `mp_bomba.dll` del juego, buscándola por nombre, y lo agrega a la lista de bombas de la escena. Por eso la copia `mp_Bomba@<mapa>.dll` nunca se usaba, y la espera a las 0:00 miraba un objeto que nunca está "plantado". Ahora la DLL de modo tiene dos cambios:
* en `Run` de la escena (cada cuadro, en todas las PC): a cada bomba de la lista que está corriendo y todavía no se tocó, le corre la hora de plantado (`+0x194`, y `+0x1D8`, la de limpieza) por (tiempo − 20 s). Así explota a los segundos elegidos. Las que ya se corrigieron se anotan en 64 bytes libres al final de `.data`;
* en `__timeout__`: si hay una bomba de la lista corriendo (`+0x1B0` = 1), pone en el reloj sus segundos y no termina la ronda. Como el reloj se frena solo después de avisar, el siguiente `Run` lo vuelve a poner en marcha.

El editor vuelve las `bomba` de la escena a la `mp_Bomba.dll` del juego (la copia `@` ya no hace falta). **No probado en el juego.**

## 84. Armas: varias de un mismo grupo
En **Armas permitidas en este mapa**, cada grupo de varias armas tiene ahora una casilla por arma (y los botones *todas* / *ninguna*). Se pueden permitir, por ejemplo, la cetme y el rifle, pero no la uzi ni la escopeta.
* El menú del juego sigue mostrando todas. Si un jugador elige una que no está tildada, recibe **la primera tildada, con su propia munición** (la de la tabla de la DLL: cetme 3 cargadores, rifle 20...). Si elige una tildada, la recibe con la munición de siempre.
* Cómo funciona: cada lectura de la elección del jugador en la DLL (al crearse, al renacer, la tabla de munición, el arma en la mano) pasa antes por un control que corrige la elección si no está permitida. La copia guarda las instrucciones originales, así que se puede cambiar otra vez.
* Una sola tildada sigue siendo "solo esa arma" (como antes). Todas tildadas: cada jugador elige.
* Como antes, solo con las DLL de capturar la bandera (las de DM, DMT y DO no reparten las armas de la forma conocida). **No probado en el juego.**

## 85. Importar CS 1.6: texturas directo del .bsp / .wad, y mapas .rmf
**Map tools > Construir > Importar un mapa de Counter-Strike 1.6 (.bsp / .rmf)**:
* **Texturas: "las suyas"** (por defecto) saca cada textura del mismo .bsp o de los .wad cargados y la convierte; las que nadie tiene se dibujan con una textura de Torrente parecida. Ya no hace falta completar la tabla textura por textura. La tabla sigue estando en la opción "texturas de Torrente (elegir una para cada una)".
* **Qué .wad necesita el mapa**: un .bsp nombra sus paquetes (`halflife.wad`, `cs_dust.wad`...). El panel los lista en verde (cargado), amarillo (encontrado junto al mapa o en las carpetas `valve` / `cstrike` de Half-Life, con el botón **Cargar los N encontrados**) o rojo (no cargado). También dice cuántas texturas están dentro del mapa, cuántas en los .wad y cuántas faltan (pasando el mouse se ven sus nombres). Los .wad cargados se recuerdan para la próxima vez.
* **Mapas de Hammer (.rmf, versión 2.2)**: se leen los bloques (brushes) y entidades sin compilar, y se hace lo mismo que el compilador de CS:
  * se cortan las partes de las caras tapadas por otros bloques;
  * se sacan las caras que dan al vacío de afuera del mapa (relleno desde los nacimientos, si el mapa está cerrado);
  * no se dibujan las texturas de herramienta (CLIP, NULL, SKY, HINT, AAATRIGGER...);
  * `func_detail` va como mundo;
  * las coordenadas de textura salen de los ejes de Hammer: con de_dust2 coinciden con las del .bsp compilado.
  
  La colisión es el contorno de todos los bloques sólidos juntos, incluidos los CLIP (rampas de escalera, paredes invisibles); HINT, SKIP, triggers y agua no son sólidos. Un .rmf no dice qué .wad usa: cargalos a mano.

## 86. Crear un mapa nuevo desde .bsp / .rmf
**Archivo > Mapa nuevo desde CS 1.6 (.bsp / .rmf)...** (o **Map tools > Construir > Crear desde .bsp / .rmf**, o el botón *Un mapa nuevo entero a partir de este...* del importador):
1. Elegir el .bsp o .rmf. El panel muestra qué .wad pide y cuáles faltan, para cargarlos ahí mismo.
2. Elegir el modo (DM, DMT, capturar la bandera, destruir el objetivo), el nombre (se propone `mp_<modo>_<mapa>`), los jugadores por equipo y qué hacer con el agua (piso o hueco).
3. **Crear el mapa nuevo** hace todo y lo guarda:
   * el cielo, sol y configuración de la escena Madrid de ese modo;
   * el mapa a tamaño real con sus texturas y la colisión de CS;
   * los nacimientos (CT equipo 0, T equipo 1; en DM repartidos por todo el piso);
   * botiquines junto a cada base;
   * las banderas detrás de cada base (capturar la bandera), o los sitios de bomba A y B con su DLL y la bomba junto a los terroristas (destruir el objetivo; si el mapa no tiene sitios, una zona cerca de los defensores);
   * sectores nuevos y la cámara de inicio.

Probado en el editor con de_dust2 desde el `.rmf`: los 32 nacimientos quedan bien y en la prueba de caminar se llega de la base T a A, a B y a la base CT, con las mismas distancias que con el `.bsp`.

## 87. Escaleras, rampas y escalones que el juego no dejaba subir; agua en las piletas
Los videos mostraban tres problemas distintos. Los tres están corregidos en el importador, así que sirven para cualquier mapa de CS que se importe:
* **Escalones**: en CS un jugador sube solo cualquier escalón de hasta 18 unidades (46 cm); en Torrente se frena con mucho menos (no subía al trampolín de pool_day, de 33 cm, ni las escaleras de dust2, de 40 cm). Ahora cada escalón bajo (con piso arriba y piso adelante) se convierte en una rampa corta en el `.hm` (unos 27°), apoyada en el piso de abajo y solo donde hay piso. Por ejemplo, el trampolín tiene rampa desde el borde de la pileta, pero sobre el agua sigue siendo un borde.
* **Rampas**: el compilador de CS "engorda" los pisos y las rampas hacia arriba (36 unidades), no a lo largo de su inclinación. Leer el clip hull suponiendo lo segundo dejaba la rampa de aim_map 28 cm por debajo de la que se ve, con un hueco abajo y un escalón de 30 cm arriba. Ahora vuelve exactamente a su lugar (medido en los .bsp: la diferencia es de menos de 1 cm). Además se corrigió:
  * un piso que sigue en una rampa suave ya no se recorta (en dust2 quedaba un hueco de 90 cm en medio);
  * el lado de una tabla fina cortada por el árbol del hull ya no sale como una pared de 58 cm sobre la tabla.
* **Cajas de colisión**: ya no salen de lo que se dibuja (que ponía cajas detrás de cada escalón, de cada borde de rampa y debajo de cada piso, aunque en CS esas colisiones no existen). Ahora salen de las paredes reales del hull: solo paredes más altas que un escalón y, cuando la pared tiene la parte de arriba inclinada (el costado de una rampa), en tramos que nunca sobresalen de la rampa.
* **Agua**: con las piletas como hueco, ahora se dibuja la superficie con el agua del Love Boat (`agua.tex`, semitransparente), y también el fondo y las paredes de la pileta. No tienen colisión: quien entra cae afuera del mapa, como antes.

Se comprobó con la prueba de caminar usando un escalón máximo de 20 cm (más exigente que el del juego):
* dust2: de la base T se llega a A, a B y a la base CT, con las mismas distancias que con 45 cm;
* aim_map: se llega a las dos rampas y balcones;
* pool_day: se llega al trampolín y al botiquín.

**No probado en el juego.**

Los mapas entregados (`mp_do_dust2`, `mp_dmt_aim_map`, `mp_dmt_pool_day`, `mp_dm_pool_day`) usan las escenas que mandaste (nacimientos, botiquines y cámara movidos). A dust2 se le devolvieron las dos zonas de bomba, la bomba y su DLL de modo (`mp_DestroyTheTarget_mp_do_dust2.dll`), porque la escena que llegó no las tenía y usaba la DLL del juego: sin ellas no hay objetivo, y con la DLL del juego la zona B no termina la ronda.

## 88. Destruir el objetivo: ganar volando todas las zonas; buscador de escenas y mapas; cómo funcionan los mapas DO del juego

### Bomba a las 0:00 (el reporte de los 10 segundos)
Lo que pasaba en tu prueba (bomba plantada con 10 s, a las 0:00 gana el rojo y los 40 s no se suman) era la primera versión del parche, que no funcionaba: miraba la `bomba` de la escena y no la que se planta (ver la corrección de §83). La DLL de `mp_do_dust2` que va en el zip está rehecha con la versión nueva: bomba de 40 s, el reloj espera a la bomba, y las zonas A y B. Se revisó desensamblando la DLL resultante. **No probado en el juego.**

### Ganar solo volando todas las zonas
En **Destruir el objetivo: sitios de bomba y la bomba**:
* **Ahora:** muestra lo que hace la DLL del mapa: la del juego (solo cuenta `bombZone`), *cualquiera gana*, o *hay que volar TODAS*.
* **Otra zona de bomba acá:** agrega una zona más (copia de `bombZone`) donde está la cámara, sin borrar las que ya hay. Se llaman `bombZone`, `bombZone_B`, `_C`, `_D` y `_E`: hasta 5 zonas.
* **Para ganar, volar TODAS las zonas de bomba antes de que termine el tiempo** (casilla) y **Hacer la DLL que cuenta todas las zonas**:
  * **destildada** (como el juego): los atacantes ganan cuando explota cualquier zona;
  * **tildada**: una zona que explota no termina la ronda. Ganan los atacantes cuando explota la última. Si el reloj llega a 0 antes (y no hay una bomba corriendo, si está la espera de §83), ganan los defensores.

Cómo está hecho: en la DLL de DO, donde el juego pregunta si `bombZone` está destruida (`+0x178`), se salta a código nuevo que busca cada zona por nombre (`ObjectByName`):
* en modo "cualquiera", basta una destruida;
* en modo "todas", tienen que estarlo `bombZone` y todas las demás. Una zona con nombre que no está en la escena no cuenta.

Se probó corriendo ese código en un emulador chico dentro de los tests, con todas las combinaciones de zonas destruidas o no, y junto con el parche de la bomba.

**Importante:** la bomba plantada se gasta. El arma la saca del jugador (`RemoveWeapon`) y la bomba se levanta del piso (la `bomba` de la escena, `bomba_target.nfo`). Por eso, con "todas", la escena recibe una bomba para levantar por cada zona (`bomba_2`, `bomba_3`..., copias de la primera, en el mismo lugar). No pude comprobar sin el juego si una bomba levantada vuelve a aparecer, ni si dos bombas plantadas en la misma ronda se llevan bien en red. **No probado en el juego.**

### Buscador en la lista de escenas y de mapas
En **Scene list** y **Maps list** (ventana DEBUG) hay un cuadro **search**, igual al de los módulos. Al escribir, quedan solo los nombres que tienen todas las palabras escritas, sin importar mayúsculas (por ejemplo, `do dust`). Muestra "N de M" y la **x** lo borra.

### Los mapas DO del juego: qué tienen en común y en qué cambian
Todas las DLL de DO del juego (`mp_DestroyTheTarget`, `mp_DestroyAlmacen`, `Garaje`, `Loveboat`, `TheMArb`, `TheMarbMO`, `Theghotic`, `Vertigo`) son **el mismo programa**: mismo tamaño (94 208 bytes) y cambian en 1 a 32 bytes. Lo que cambia es el nombre de mapa con el que se activan dos comportamientos especiales:
* **Tipo "plaza"** (por etapas): se activa con `nfos\mp_do_plaza.opt`; en las copias, el nombre propio del mapa (almacén, garaje, gótico, vértigo, marb MO). Hay botones (`Boton_portonarabe_01`, `_b`, `_b_2`, `_c`, `_c_02`, `_d`) que abren puertas por etapas, con una fase guardada en la DLL. Al pasar de etapa se suman 3 minutos al reloj. La ronda se gana al destruir `BombZone_final`.
* **Tipo "asalto"**: se activa con `nfos\mp_do_asalto.opt`. Otra configuración de reloj y fase, pero con `bombZone`.
* **Normal**: todos los demás. Una sola zona llamada `bombZone`: cuando se destruye ganan los atacantes, y a las 0:00 ganan los defensores.
* **Retoques puntuales:**
  * Almacén silencia una frase de voz (`frase_3_esp.wav`);
  * Love Boat cambia la cámara `camara_seg` por `mp_meneo.dll` (el bamboleo del barco);
  * TheMArb cambia un caso de un `switch`.

Escenas:
* **Una sola `bombZone` con `mp_DestroyTheTarget.dll`:** anderguater, asalto, chino, comercial, laberinto, madrid, metro, moonlight, museo y ruinas.
  * Con `bomba` para levantar: asalto, chino, comercial, madrid y museo.
  * Con paredes `Pared_*` que se rompen: madrid, chino y metro.
* **`BombZone_final` con botones y puertas, con DLL propia:** almacén, garaje, gótico, multimarb y vértigo. Plaza usa la DLL general, que la reconoce por el nombre.
* **Una sola `bombZone` con DLL propia:** loveboat y marb.

En todos, la bomba que se planta la crea el arma (`mp_bomb.dll`) con la `mp_bomba.dll` del juego y va a la lista de bombas de la escena; explota a los 20 s. Por eso el parche de tiempo y el de zonas funcionan sobre cualquiera de estas DLL. Las de tipo "plaza" ganan con `BombZone_final` en la última etapa, no con `bombZone`, así que en esos mapas la opción de zonas no cambia nada.

## 89. Agujeros en el piso que tiraban afuera del mapa; menú Help > About

### El borde de la zona A de dust2 (el video)
En la esquina de la zona hundida de A, al subir por el borde, el jugador caía afuera del mapa ("se ha suicidado"). Pasaba porque el piso del `.hm` tenía un agujero de unos 20 a 40 cm sin ningún piso abajo, y el juego tira al vacío a quien no tiene piso debajo.

Esos agujeros quedaban al recortar los pisos del clip hull en la esquina de un escalón o de un borde: una muesca o una cuña finita. En CS no importan, porque ahí el jugador se apoya en el hull del bloque de al lado. En dust2 había varios (también al lado de B y en otros bordes), en aim_map 11 y en pool_day 2.

El importador ahora hace dos cosas con todos los mapas que se importen:
* **Cierra los huecos chicos.** Mira los pisos desde arriba en una grilla de 3 cm. Todo hueco angosto (menos de 70 cm de ancho en cualquier punto, aunque sea largo) recibe un piso a la altura del piso más bajo que lo rodea, así que nunca queda por encima de los pisos de al lado. Lo mismo pasa con un agujero chico en un piso de arriba que deja caer a uno de abajo. Las aberturas anchas (pozos, piletas, afuera del mapa) se dejan como están: el interior de un sólido nunca es tan angosto, porque el hull agranda todo por el ancho del jugador.
* **Cierra las juntas.** Cada piso se extiende 1,5 cm más allá de sus bordes, así que una junta más fina que la grilla tampoco queda abierta.

Los cuatro mapas entregados (`mp_do_dust2`, `mp_dmt_aim_map`, `mp_dm_pool_day`, `mp_dmt_pool_day`) están rehechos con esto. Llevan tus escenas tal cual estaban en la última entrega, y dust2 lleva su DLL de modo de §88 (40 s, espera a la bomba, zonas A y B). Comprobado:
* después del cambio no queda ningún agujero a 15 m de las dos zonas de dust2;
* la prueba de caminar con escalón de 20 cm sigue llegando a A, a B y a la base contraria.

**No probado en el juego.**

### Help > About
En la barra de menú hay **Help** (Ayuda) con **About** (Acerca de). Abre una ventana con:
* el nombre y la versión del programa (`VToyEditor Plus+ v1.0`, la misma de las propiedades del `.exe`);
* el ícono del programa, centrado: el `.png` de la carpeta `icon` si existe, o el dibujado;
* "Realizado por Lahrenheit";
* el enlace `https://github.com/Lahrenheit`, que se abre en el navegador al hacer clic.

**OK** o **Esc** la cierra. Los datos están en `vtoy/__init__.py` (`APP_NAME`, `APP_VERSION`, `APP_AUTHOR`, `APP_URL`).

## 90. Destruir el objetivo: "todas las zonas" corregido, zonas en el HUD, y el error "no room" al aplicar la bomba

### Por qué la ronda no terminaba al volar A y B
El flag "zona destruida" que mira la DLL del juego (`BombZone +0x178`) **solo está prendido mientras la zona explota**. Dura unos 60 cuadros: después `ExplosionMove` lo vuelve a 0 y queda mostrado el modelo destruido. El juego gana en el primer cuadro de la explosión, así que con una sola zona no se nota. Con "todas las zonas", en cambio, cuando explotaba la segunda la primera ya había vuelto a 0, y nunca estaban las dos destruidas a la vez.

Ahora una zona cuenta como destruida mientras explota **o** mientras se ve su modelo destruido. Ese modelo es el actor `[zona+0x164]`; su byte de visible (`+0x64`) es lo que devuelve `ActorGetVisible`. Así queda destruida hasta el reinicio de la ronda, que vuelve a mostrar el modelo entero.

### Las zonas en el HUD
Casilla **"mostrar las zonas de bomba en el HUD"** (tildada por defecto).
* Pone un ícono por zona arriba a la derecha de la pantalla, donde mp_do_plaza muestra sus objetivos.
* Los íconos son los de mp_do_plaza: `armas_grupo_345.tex`, el entero y el destruido.
* Cada ícono cambia al de destruido cuando su zona explota.
* Solo aparece en el DO común: plaza y asalto ya tienen lo suyo.

### Cómo está hecho
El código nuevo va en una **sección propia** de la copia de la DLL (`.vtoyz`, 4 KB, agregada al final del archivo), en vez de en el poco espacio libre al final de `.text`. Tiene dos ganchos:
* la prueba de "zona destruida" del `Run` de la escena;
* el final del constructor de la escena, que crea los íconos con `ConvertPixelToRender` + `AddSprite`, igual que plaza.

No depende de dónde cargue Windows la DLL. El fuente está en `tools/asm/bombzones.s` y `tools/asm/build.sh` lo arma.

Se probó de dos formas:
* **Ejecutando el código de verdad** como programa de 32 bits en Linux, con el juego simulado (zonas, actores, `ObjectByName`, `AddSprite`, `SpriteSetVisible`): modo cualquiera, modo todas, una zona que ya explotó (flag apagado y modelo destruido visible), zona ausente, los íconos y su cambio. Es `tools/asm/harness.c`, y lo corre `tests/test_batch14.py`.
* **Revisando la DLL armada:** los ganchos saltan a la sección, y cada dirección que usa el código es la import correcta o la textura correcta.

### "make_bomb_dll failed: no room for the new code"
La copia de la DLL se modificaba encima de sí misma con cada botón. Una copia hecha por una versión anterior del editor (con el código en otro lugar) o una secuencia de cambios dejaba la cuenta del espacio libre mal hecha.

Ahora **cada botón rehace la copia desde la DLL original del juego** (`mp_DestroyTheTarget.dll`), con las zonas y el tiempo de bomba que ya tenía, más el cambio pedido. Además, el cálculo del espacio libre mira lo que realmente hay en el archivo.

### mp_do_dust2
El zip entregado viene con:
* A y B, y hay que volar **las dos**;
* las zonas en el HUD;
* bomba de 40 s y el reloj que espera a la bomba;
* dos bombas para levantar (`bomba` y `bomba_2`).

Si querés volver a "cualquiera gana", destildá la casilla y apretá **Hacer la DLL que cuenta todas las zonas**.

**No probado en el juego.**

## 91. dust2: el agujero de la pared de B (pasar agachado, balas) y las piedras donde uno se trababa

### El agujero
El agujero de la pared entre B y las piedras mide entre 1,15 y 1,5 m de alto. En CS se pasa agachado. La colisión salía del "clip hull" del jugador **parado** (72 unidades de alto), y para ese hull un hueco más bajo que el jugador no existe: CS lo rellena. Por eso en el `.hm` había una pared entera ahí, que también frenaba las balas.

Ahora la colisión sale del hull del jugador **agachado** (hull 3, 36 unidades de alto, `COLLISION_HULL = 3`).
* Pisos, paredes y rampas quedan igual: el hull se devuelve a la superficie real, ahora con 18 de alto en vez de 36.
* Los pasos que en CS solo se hacen agachado ahora están abiertos: piso en el agujero y nada que tape el hueco, así que las balas pasan.
* Los pocos lugares así que tiene dust2 cambian igual.

Comprobado en la prueba de caminar: con altura de jugador agachado se llega del lado de las piedras al agujero, y del agujero se baja a B. Desde B no se sube (está 3,6 m arriba), igual que en CS.

### Las piedras
En CS no se puede subir una cara más empinada que unos 45° (normal con z < 0,7): uno resbala. El juego, en cambio, toma como piso cualquier cara del `.hm` con y ≥ 0,3 (hasta unos 72°). Así uno trepaba caras de roca que en CS son paredes y quedaba metido en grietas entre piedras.

Ahora cada cara de ese rango (0,3 a 0,7) con más de un escalón de alto lleva una **caja de colisión desde su pie hasta su parte de arriba**, que choca como una pared. En dust2 son 104 cajas. También tapan el costado inclinado del agujero, que de otro modo dejaba entrar al interior de la pared.

### Los cuatro mapas
`mp_do_dust2`, `mp_dmt_aim_map`, `mp_dm_pool_day` y `mp_dmt_pool_day` están rehechos con esto y con tus escenas.
* dust2 lleva su DLL de §90: volar A y B, zonas en el HUD, 40 s y espera a la bomba.
* Prueba de caminar con escalón de 20 cm:
  * dust2 llega a A, a B y a la base contraria con las mismas distancias que antes;
  * en aim_map y en las dos pool_day se llega a todos los botiquines y nacimientos.

**No probado en el juego.**

## 92. Destruir el objetivo: el minimapa señala la zona más cercana que sigue en pie

El minimapa (`mp_Radar`) del DO común siempre señala `bombZone` (A): la DLL del juego lo fija una sola vez, al armar la escena, con `Radar::SetTargetName(0, "bombZone")`.

Casilla nueva: **"el minimapa señala la zona de bomba más cercana que sigue en pie"** (tildada por defecto).
* En cada cuadro de la ronda, el código de las zonas (§90) toma la posición del jugador local (`CGame::mainCharacter`), mide la distancia a cada zona que todavía no explotó y apunta el minimapa a la más cercana.
* Solo llama a `SetTargetName` cuando cambia la zona. Si ya no queda ninguna, usa `ClearTarget`.
* Cada máquina lo calcula para su propio jugador.
* Con el modo "todas las zonas": si estás más cerca de B y B sigue en pie, el minimapa señala B; cuando B explota, pasa a A.
* No se aplica a plaza ni a asalto, que manejan su propio minimapa.

Se probó ejecutando el código con el juego simulado (`tools/asm/harness.c`):
* sin jugador local no hace nada;
* cerca de B señala B;
* no se llama en cada cuadro;
* con B destruida pasa a la más cercana que queda;
* con todas destruidas limpia el minimapa;
* en una escena nueva vuelve a fijarlo;
* deja en paz plaza y asalto, y se apaga con la casilla.

`mp_do_dust2.zip` trae la DLL rehecha con esto. El mapa y la escena no cambian respecto de la entrega anterior. **No probado en el juego.**

## 93. "new_map_from_cs failed: No module named 'scipy'" (fy_nuketown)

**Qué pasaba.** Dos partes del importador usaban `scipy`, que no está en `requirements.txt` ni en tu Python:
* el cierre de agujeros chicos en el piso (§89);
* el borrado de caras de afuera de los `.rmf`.

En esta PC de pruebas estaba instalado, por eso no saltó. Además, como el error llegaba después de copiar la escena modelo con el nombre nuevo, quedaba un `mp_dmt_nuketown` que en realidad era Madrid.

**Arreglo:**
* `vtoy/ndi.py` hace en numpy puro lo poco que se usaba de `scipy.ndimage`:
  * piezas conectadas (`label`, `find_objects`);
  * crecer una máscara (`binary_dilation`);
  * el cierre de alturas (`grey_closing`);
  * "angosto en todas partes" (`narrow`).

  El importador ya no necesita `scipy`. Un test compara `ndi` con `scipy` donde está instalado; otro corre el importador con `scipy` bloqueado.
* Si "Crear un mapa nuevo desde .bsp / .rmf" falla a mitad de camino, borra los archivos que había creado con el nombre nuevo y vuelve a cargar la escena modelo.
* Los botiquines del mapa nuevo se ponen entre los nacimientos y el centro de cada base, **en el mismo piso que los nacimientos**. En fy_nuketown, uno caía adentro de una casa, debajo del techo.

**fy_nuketown** (con tus `.wad`):
* 98 de 98 texturas;
* 30 nacimientos (15 y 15);
* 6 botiquines;
* la prueba de caminar llega a todos;
* la revisión del mapa no encuentra problemas.

Va `mp_dmt_nuketown.zip` armado así. **No probado en el juego.**

## 94. de_aztec_go -> mp_do_aztec_go; texturas "{" sin borde azul

**El mapa.** Se convirtió con **Crear desde .bsp / .rmf**, modo DO:
* las 46 texturas vienen adentro del `.bsp`, así que no hace falta ningún `.wad`;
* 32 nacimientos (16 y 16);
* las dos `func_bomb_target` pasan a ser `bombZone` (A) y `bombZone_B`;
* la copia de la DLL de DO cuenta las dos zonas, con los íconos en el HUD y el minimapa que señala la zona más cercana;
* como en el juego, volar cualquiera de las dos gana la ronda.

Prueba de caminar con escalón de 20 cm:
* desde los nacimientos se llega a A (127 m), a B (106 m) y a la base contraria;
* se llega a los 6 botiquines;
* no hay agujeros en el piso a 15 m de las zonas;
* la revisión del mapa no encuentra problemas.

**Texturas "{" (enredaderas, plantas, rejas).** En Half-Life los píxeles transparentes de esas texturas son azules. Al achicarlas a medida potencia de 2, o al filtrarlas, ese azul se mezclaba en los bordes de las hojas. Ahora, antes de achicarlas, los píxeles transparentes toman el color de los visibles más cercanos (`_bleed_colours`), así que en los bordes no aparece azul.

**No probado en el juego.**

## 95. de_aztec -> mp_do_aztec; caras que dan al cielo

**El mapa.** Se convirtió con **Crear desde .bsp / .rmf**, modo DO:
* las 38 texturas vienen adentro del `.bsp` (lista 13 `.wad`, pero no hace falta ninguno);
* 32 nacimientos (16 y 16);
* `bombZone` (A) y `bombZone_B`, con los íconos en el HUD y el minimapa que señala la zona más cercana;
* como en el juego, volar cualquiera de las dos gana la ronda.

Prueba de caminar con escalón de 20 cm:
* desde los nacimientos se llega a A (109 m), a B (130 m), a la base contraria y a los 6 botiquines;
* cerca de las zonas, los dos lugares sin piso que marca la revisión son el interior de paredes y columnas (sólido en el mapa de CS, nadie entra);
* la revisión del mapa no encuentra problemas.

**Caras que dan al cielo.** de_aztec tiene "techos de cielo": bloques con la cara de abajo de cielo y la de arriba con la textura `barrel2b` (verde oliva).
* En CS esa cara de arriba no se ve nunca, porque queda adentro del bloque de cielo de encima.
* El importador la dibujaba igual, y en el mapa quedaban planchas oliva sobre las calles.

Ahora el importador le pregunta al árbol del propio mapa (hull 0) qué hay delante de cada cara del mundo. Las que dan a un bloque de cielo o a sólido, que CS nunca muestra, ya no se dibujan.
* de_aztec: 220 caras menos;
* de_aztec_go: 25;
* de_dust2: 164 (el dust2 ya entregado no se rehízo: esas caras no se ven desde adentro del mapa).

`mp_do_aztec_go.zip` va rehecho con esto. **No probado en el juego.**

## 96. mp_do_dust2_cs2, mp_do_mirage_cs2, mp_dmt_rifle_india

Convertidos con **Crear desde .bsp / .rmf**.
* Los `.rar` se abrieron con la libarchive del sistema.
* Las texturas vienen todas dentro de cada `.bsp` (dust2_cs2: 159, mirage_cs2: 171, india: 16), así que no hizo falta ningún `.wad`.
* Los nacimientos siguen la regla de siempre: `info_player_start` (CT) es el equipo 0 e `info_player_deathmatch` (T) el equipo 1, 16 de cada lado.
* En DO, las dos `func_bomb_target` son `bombZone` (A) y `bombZone_B`. La copia de la DLL trae los íconos en el HUD y el minimapa que señala la zona más cercana; volar cualquiera gana la ronda.

| mapa | modo | caminando (escalón 20 cm) |
|---|---|---|
| mp_do_dust2_cs2 | DO | A 139 m, B 113 m, base contraria 117 m; 6 botiquines; sin agujeros a 15 m de las zonas |
| mp_do_mirage_cs2 | DO | A 79 m, B 118 m, base contraria 120 m; 6 botiquines; sin agujeros a 15 m de las zonas |
| mp_dmt_rifle_india | DMT | se llega a los 6 botiquines y a los 32 nacimientos |

**Lo que no se trae: los modelos `.mdl`.**
* Son autos, combis, palmeras, toldos, bolsas de basura, macetas y carros: 88 en dust2_cs2 (13 modelos distintos) y 86 en mirage_cs2 (17).
* El importador lee los bloques del mapa, no los modelos de Half-Life. Esas cosas no aparecen.
* Tampoco chocan, salvo donde el autor del mapa puso bloques "clip" alrededor, que sí se importan como colisión.

En mirage_cs2:
* las 2 escaleras de mano (`func_ladder`) no se pueden trepar, porque el juego no tiene escaleras de mano;
* las 17 `func_breakable` (vidrios, cajas) quedan fijas.

**No probado en el juego.**

## 97. Modelos sueltos de los mapas de CS (.mdl): autos, palmeras, toldos...

Lo que el mapa pone con `cycler`, `cycler_sprite`, `env_model`, etc. con un `.mdl` ahora se importa.

**`vtoy/mdl.py`** lee los modelos de Half-Life (versión 10):
* las texturas propias (8 bits con paleta; las "masked" con transparencia), o las del `...T.mdl` cuando van aparte;
* la tabla de skins y los grupos de cuerpo (`body`, `skin` de la entidad);
* los huesos en la primera pose (secuencia 0, cuadro 0);
* las tiras y abanicos de triángulos.

**Dónde busca los modelos** (`models/de_mirage_cs2/van.mdl`): en la carpeta de arriba de la carpeta `maps` del mapa (`cstrike/`), junto al mapa y junto a los `.wad` cargados. Si el nombre difiere solo en mayúsculas, también lo encuentra. En **Crear desde .bsp / .rmf** se ve cuántos modelos encontró y cuántos faltan; el cartel dice dónde ponerlos.

**Cómo los pone:**
* Cada modelo va donde dice la entidad (origen y ángulos), con sus texturas convertidas en texturas nuevas del juego. Una misma imagen usada por dos modelos se escribe una sola vez.
* Los "cielos" (domos de nubes de más de 6000 unidades, como el `env.mdl` de dust2_cs2) no se traen: el juego tiene su propio cielo.
* **Colisión:** una caja alrededor de la parte de abajo (hasta 64 unidades) solo para los que **apoyan en el piso** (el árbol del mapa dice que debajo hay sólido) y **no son de textura calada**.
  * Tienen caja: autos, combis, el blindado, macetas, canastas, bancos, sillones, bolsas.
  * Se atraviesan, como en CS: palmeras, helechos, ramas, toldos colgados y la escenografía grande del fondo.

**Los dos mapas, rehechos:**
* `mp_do_dust2_cs2`: 54 modelos, 19 con caja;
* `mp_do_mirage_cs2`: 54 modelos, 9 con caja.

La prueba de caminar da lo mismo que antes: A, B, la base contraria y los botiquines con las mismas distancias. `props_check.png` muestra algunos de cerca (la combi, el auto, las palmeras). **No probado en el juego.**

## 98. mp_do_washingtonpark (Syphon Filter) y lluvia en el modo bomba (DO)

### El mapa
`mp_do_washingtonpark`: Washington Park de Syphon Filter, armado a partir del plano de la misión y del video. Es de noche, con lluvia y niebla.

Va de sur a norte:
* **Entrada:** la calle con su vereda. Ahí nacen los **T** (equipo 1, atacantes, 16 lugares) y está la bomba.
* **Sendero de entrada:** entre paredes de ladrillo, sube a la **plaza de la estatua** (pedestal, maceteros con seto, bancos, faroles).
* **Jardín del oeste:** sale de la plaza hacia el oeste y sube por un sendero entre setos altos. Después vuelve al centro.
* **Sendero central:** sube hacia el norte. Al este salen las **canchas de tenis**: cerco de alambre, líneas, red baja que sirve de cobertura.
* **Laberinto de setos:** varios caminos posibles.
* **Memorial:** escalones, plataforma y bloques grandes de piedra. Ahí nacen los **CT** (equipo 0, defensores, 16 lugares).

Hay árboles (el tronco es sólido; la copa se atraviesa) y faroles en los senderos.

**Objetivos:** tres zonas de bomba.
* `bombZone`: A, la estatua.
* `bombZone_B`: B, el jardín del oeste.
* `bombZone_C`: C, las canchas de tenis.

**Reglas**, las mismas que tu `mp_DestroyTheTargetCS.dll`:
* hay que volar **todas** antes de que se acabe el tiempo;
* hay iconos en el HUD;
* el minimapa señala la zona más cercana en pie;
* la bomba explota a los **40 s**;
* a las **0:00**, si hay una bomba puesta, el reloj muestra los segundos que le faltan;
* hay 3 bombas para levantar (una por zona).

**Clima:** la lluvia de Marbella, más el cielo y la niebla de Marbella. La escena parte de `mp_do_marb`.

Todo eso va en una sola copia nueva: `mp_DestroyTheTarget_mp_do_washingtonpark.dll`. No se reemplaza ninguna DLL del juego ni tu `mp_DestroyTheTargetCS.dll`.

Las texturas son todas del juego: césped, seto del laberinto, vereda, ladrillo, piedra, asfalto y alambrado del estadio.

### Lluvia en el modo bomba (sección DO del editor)
**Por qué hacía falta código nuevo.** Las DLL de DO del juego (`mp_DestroyTheTarget`, `mp_DestroyTheMArb`, etc.) **no tienen lluvia**: no importan `AddShower`. Por eso *Weather ▸ Make rain DLL* (que cambia el nombre del mapa que compara la DLL de DM/CTF) no sirve para DO.

**Qué hace la copia.** Repite exactamente lo que hace `mp_deathMatch` en Marbella:
* **al empezar la escena:** `AddShower(escena, (0, 5000, 0), 30000, 30000, (0, -1500, 0))`, guardada en el juego (`CGame +0x1334`), igual que el juego;
* **al terminar la escena:** `RemoveRenderObject` sobre la lluvia, para que no siga en el mapa siguiente.

**Cómo está hecha la copia:**
* Esas funciones de `vtKernel` entran como una **importación nueva** de la copia: se agrega una entrada a la tabla de importaciones, dentro de la sección `.vtoyz`. La tabla original queda intacta.
* Opción **rayos**: `ShowerSetIlumRayo(lluvia, 1)`, lo que hacen los mapas de la iglesia al aire libre. Marbella no tiene rayos, así que viene destildada.

**En el editor**, sección *Destroy the target*, bloque **Rain (storm) in this DO map**:
* casillas *rain like Marbella* y *lightning*;
* botón **Apply the rain to this map**.

**Compatibilidad: se suma, no pisa nada.** La lluvia va en la misma copia que las zonas (todas / cualquiera), el HUD, el minimapa y la bomba (segundos y espera a las 0:00):
* Aplicar la lluvia mantiene todo eso.
* Volver a aplicar zonas o bomba mantiene la lluvia.
* Sacar la lluvia deja la DLL igual a como sería sin ella: la tabla de importaciones y el final de la escena vuelven a ser los del juego.

Sirve aunque el mapa tenga una sola zona: en ese caso la prueba de la zona del juego no se toca.

Para el cielo oscuro: *Weather ▸ Storm look*.

**Lo que no está:** las salpicaduras de gotas en el piso alrededor del jugador (`gota_salpica`), que `mp_deathMatch` dibuja en cada cuadro. Solo está la lluvia en sí.

**Pruebas:**
* El código nuevo se corrió nativo en el arnés (`tools/asm/harness.c`) con el juego simulado: argumentos de Marbella, guardado en `+0x1334`, borrado al final una sola vez, rayos, y las dos líneas originales del final de la escena.
* Tests de las tablas: importaciones nuevas, saltos y restauración.

**No probado en el juego.**

## 99. mp_do_dust2_cs2 y mp_do_mirage_cs2 no iniciaban; salpicaduras de lluvia en DO

### Los dos mapas, rehechos
No tengo el juego para ver el error, así que comparé los dos mapas contra todos los del juego y contra los mapas nuestros que sí andan (`mp_do_dust2`, `mp_do_aztec`). Estos dos eran los únicos fuera de lo que el juego usa en cuatro cosas, y las cuatro se corrigen al importar.

**1. Nombres de textura largos.**
* *Antes:* `dust_vehicle_glass_opaque_color.tex` tiene 35 letras y `datepalm_fronds_01_saturated.tex` tiene 32. Llegaron con los modelos `.mdl` de §97.
* *En el juego:* ningún mapa usa un nombre de textura de más de **31 letras con ".tex"**.
* *Ahora:* las texturas nuevas se cortan a 27 letras más ".tex". Si dos nombres quedan iguales, el segundo lleva un número.

**2. Mallas gigantes.**
* *Antes:* el importador hacía una malla por textura con todo el mapa adentro, de hasta 14.121 vértices.
* *En el juego:* la malla más grande tiene 1.427 vértices. En `mp_do_dust2`, que anda, llegaba a 5.475.
* *Ahora:* cada textura se corta por cuadrados de 30 m del mapa, con 600 caras como máximo por malla:
  * dust2_cs2: 832 mallas, la más grande de 1.800 vértices;
  * mirage_cs2: 869 mallas, la más grande de 2.965 vértices.
  * El máximo de mallas en un mapa del juego es 971.

**3. Sectores.** Los sectores son lo que el juego mira para saber qué dibujar y contra qué chocar en cada lugar.
* *Antes:* 64 hojas de unos 23 m. En mirage, una hoja tenía **1.139** cajas de colisión y 94 mallas.
* *En el juego:* como mucho, 174 cajas y 54 mallas por hoja.
* *Ahora:* hojas de unos 6 m (1.024 hojas), y cada malla aparece solo donde está:
  * dust2_cs2: hasta 189 cajas y 43 mallas por hoja;
  * mirage_cs2: hasta 263 cajas y 56 mallas por hoja (tiene 16.305 cajas en total).

**4. Lo que se dibuja a la vez.** Como cada malla está ahora en su lugar, el juego ya no dibuja el mapa entero en cada cuadro.

Las texturas, la colisión, los nacimientos (T y CT), las zonas A y B, los botiquines y los modelos son los mismos de antes.

### Opción nueva: salpicaduras de las gotas en el piso (modo DO con lluvia)
Bloque *Rain (storm) in this DO map*: casilla **drops splash on the floor round the player (like Marbella)**.

Hace lo mismo que `mp_deathMatch` en Marbella, en cada cuadro:
1. Calcula un cuadrado de 4000 × 4000 a 2000 unidades por delante de la cámara.
2. Elige *intensidad de la lluvia × 20* puntos al azar dentro de ese cuadrado.
3. En cada punto busca el piso (`GetHeight`).
4. Donde hay piso pone una salpicadura corta: `AddParticleSystem` con `gota_salpica.tex`, con los mismos 20 valores que usa Marbella, y `SetParticleCountDown(…, 7)`.

**Cómo está hecho:**
* Hay un enganche nuevo al principio del `Run` de la escena. Toma las 4 instrucciones `push` y las 2 líneas que reemplaza, y conserva los indicadores de la comparación que el juego hace justo antes.
* Las funciones nuevas (`CameraGetViewMatrix`, `GetColumn`, `CameraGetPosition`, `ShowerGetIntensidad`, `Random`, `GetHeight`, `AddParticleSystem`, `SetParticleCountDown`) entran en la misma importación nueva de la lluvia.
* La sección `.vtoyz` pasa a 8 KB.
* Si una copia hecha antes tenía la sección chica, se rehace sola.

**Cuándo no hace nada:**
* sin lluvia;
* sin jugador local (el servidor);
* sin cámara.

**Compatibilidad:** se suma a lo demás, igual que la lluvia. No cambia las zonas, el HUD, el minimapa ni la bomba de 40 s con la espera a las 0:00. Si se saca, la DLL vuelve a ser la de antes.

Washington Park sigue **sin** salpicaduras, como pediste.

**Pruebas:** el código se corrió nativo en el arnés, con el juego simulado. Se comprobó:
* las líneas que reemplaza y los indicadores;
* la cantidad de gotas;
* el cuadrado delante de la cámara;
* los 20 argumentos;
* los casos sin lluvia, sin cámara y sin jugador.

**No probado en el juego.**

## 100. Armas por mapa en DMT / DM, mirage_cs2 (chapa de jungla, paredes invisibles) y revisión en Help ▸ About

### "weapons DLL failed: … unknown mode DLL" (mp_dmt_rifle_india)
**El problema.** Elegir las armas por mapa (por ejemplo, cuchillo y rifle) solo funcionaba con las DLL de capturar la bandera. Además, el cartel amarillo decía que no encontraba la DLL, cuando en realidad la encontraba pero no la sabía leer.

**Por qué.** Las DLL de deathmatch reparten las armas igual que las de bandera, pero con otros registros. Además, las balas de los grupos 3, 4 y 5 salen de una tabla propia de la DLL, y esa tabla se lee dos veces: al crear al jugador y al renacer.

**Qué cambié.** El editor ahora reconoce las dos formas de deathmatch:
* `mp_deathMatchTeam` y `mp_deathMatchChalet`: reparten las armas al crear al jugador y al renacer.
* `mp_deathMatch` y `mp_deathMarb`: reparten las armas en un solo lugar, cada vez que el jugador nace.

En las dos funciona lo mismo que en bandera:
* sacar grupos;
* fijar un arma;
* dejar varias armas de un grupo;
* volver a todas las armas.

Con un arma fija, las dos tablas de balas usan esa arma: el rifle recibe las balas del rifle aunque el jugador haya elegido la uzi en el menú.

Con todas las armas otra vez, la DLL queda igual a la del juego.

El cartel ahora distingue dos casos: la DLL no se encontró, o se encontró pero no se puede leer.

**Lo que no funciona todavía.** Las DLL de destruir el objetivo (DO) siguen sin poder elegir armas, porque mezclan el reparto con la bomba y el kit. Ahora el editor lo dice en lugar de pedir la DLL.

### mp_do_mirage_cs2
* **Paneles rompibles.** Son los `func_breakable` finos: la chapa, las tablas o el vidrio que tapan un agujero o una ventana. En CS se abren de un tiro; en Torrente quedarían para siempre. Ahora no se importan, así que el agujero queda abierto.
  * En mirage son 3:
    * la **chapa de la ventanita a ras del piso** (se pasa agachado);
    * la chapa de la ventana alta;
    * las tablas.
  * Las macetas rompibles (cajas de 26 × 26) se quedan.
* **Paredes invisibles.** Son entidades con *render amount* 0, como `nowallshot` y `babfl`. Antes se dibujaban semitransparentes y en el editor se veían como manchas azuladas sin textura. Ahora no se dibujan, pero siguen bloqueando como en CS.
* **Caras con la textura `{invis`.** En CS no se ven. Ahora tampoco se dibujan.
* **Agujeros en los techos.** Los "huecos" que se ven desde arriba con la cámara libre son techos que el mapa de CS no tiene: encima hay un bloque de cielo y CS no los dibuja. Desde la calle se ve el cielo, igual que en CS.
* **Ventanas abiertas.** Probé quitar la colisión de las paredes invisibles de las ventanas de forma automática. Con las vistas comprobé que también agarraba estantes, puertas falsas y nichos, así que lo saqué. Para una ventana puntual que siga bloqueando:
  * herramienta *Pen ▸ Delete collision inside outline*;
  * o decime dónde está y la abro.

### Help ▸ About
Debajo del link de GitHub, en amarillo: **rev v1.0.0 - fecha y hora** de esta entrega. Cada entrega del editor suma 1 al último número (v1.0.1, v1.0.2…). Está en `vtoy/__init__.py` (`APP_REV`, `APP_REV_DATE`).

**No probado en el juego.**

## 101. rifle_india: el hueco arriba de las puertas

### Qué pasaba
Los arcos de las puertas de awp_india están hechos de varias piezas. Algunas caras de esas piezas tocan, en el centro, otra pieza del arco. El filtro de §95 decidía si dibujar una cara mirando **un solo punto**, delante de su centro:
* si ese punto caía en sólido, la cara no se dibujaba;
* pero el resto de la cara sí se veía en CS.

Por eso quedaba un hueco entre la puerta y el arco, y a través de él se veía el cielo.

### Qué cambié en el importador
* Ahora se mira el centro **y cerca de cada esquina** de la cara.
* Solo se deja de dibujar una cara si **toda** ella da contra un bloque de **cielo**: el techo olivo de aztec (§95), que es lo que buscaba ese filtro.
* Una cara que solo toca sólido queda enterrada y se dibuja igual. No se ve y no deja grietas.

### Tu mapa
Arreglé el mapa que me mandaste, con tus cambios:
* La escena y tu DLL de armas (`mp_deathMatchTeamRifleIndia.dll`, cuchillo y rifle) quedan iguales, byte por byte.
* La colisión y el mapa de alturas no cambian.
* Se agregaron las 26 caras de arco que faltaban, en una malla nueva con la textura `in_24`, en el mismo lugar del mapa.
* Los sectores se rehicieron con hojas de unos 5 m.

En el zip va solo tu DLL de armas. El tuyo traía también copias de `mp_CameraStartPosition.dll`, `mp_CStartPoint.dll` y `mp_salud.dll`, que son idénticas a las del juego.

Revisé las 10 puertas en vistas de antes y después: en todas el hueco desapareció.

**No probado en el juego.**

## 102. Botiquines: tiempo para volver a aparecer, por mapa

### Cómo funciona en el juego
En `mp_salud.dll`:
* al levantar un botiquín, el botiquín se esconde y guarda la hora (`GetTime`, en ms);
* en cada cuadro, si pasaron más de **5000 ms**, vuelve a mostrarse.

Son **5 s** para el grande y para el chico, en todos los mapas. Lo que da cada uno (50 / 25) sí es del botiquín de la escena, y la vida nunca pasa de 100.

### En el editor
*Game mode / sky / spawns / music ▸ Health packs: time to come back*:
* muestra cuántos botiquines hay, el tiempo actual y la DLL que usan;
* **Apply to this map** hace una copia `mp_salud@<mapa>.dll` con el tiempo elegido (de 1 a 600 s), y los botiquines de la escena pasan a usarla;
* **Game's time (5 s)** vuelve a la DLL del juego.

**Cómo es la copia:**
* Se cambia un solo número: la constante de 5000 que la DLL lee en un único lugar.
* La DLL del juego no se toca.
* *Export this map as .zip* incluye la copia en `dll/`. Hay que ponerla junto a las demás DLL del juego, en el servidor y en la PC de cada jugador.

**No probado en el juego.**

## 103. Los cuadrados negros de aztec y lluvia sin tormenta

### Cuadrados negros (`black.tex`)
En de_aztec, los huecos entre cajas y algunos rincones usan la textura `black` de CS. En Torrente se ven como cuadrados negros.

**Por qué no conviene borrar esa malla.** Al borrar una malla, el editor también borra la colisión que hay dentro de su volumen, y por eso se iban escaleras y paredes.

**Herramienta nueva.** En *Textures: search / replace* está **Use the textures around it** (por defecto, `black.tex`).
* Cada cara negra toma la textura de las caras con las que comparte un borde, la más común. Si no toca ninguna, toma la de la cara más cercana.
* Si la vecina está en el mismo plano, sigue su mismo mapeo y la textura continúa sin corte. Si no, usa la escala de esa textura.
* **Solo cambia el dibujo:** la colisión y el mapa de alturas quedan idénticos (lo comprueba el test).

**mp_do_aztec (sobre el que te entregué):** las 60 caras negras quedaron con las texturas de alrededor:
* las caras de las cajas (`AzStatA/B/C`);
* el piso;
* la piedra y el musgo.

La comparación antes y después está en `mp_do_aztec_black.png`.

**Otros mapas con `black.tex`:** dust2_cs2, mirage_cs2 y nuketown. Ahí no lo apliqué, porque en algún caso puede ser negro a propósito (un interior oscuro). Si lo querés, es un botón.

### Lluvia sin tormenta
La lluvia de Marbella es el objeto `vtShower` de `vtKernel`, y la tormenta viene incluida:
* **relámpagos:** mientras su indicador +0xE8 esté prendido, que viene prendido;
* **truenos:** seis sonidos (`trueno.wav`, `trueno_2/3`, `trueno bajo_1/2/3`), en +0xB4…+0xC8.

`AddShower` devuelve el objeto mismo. Así, la copia DO puede, justo después de crearlo:
* apagar los relámpagos;
* vaciar los seis sonidos de trueno. Cada lugar que los usa salta un sonido vacío, y al cerrar la escena también se omiten.

El sonido de la lluvia (`LLUVIA_2.wav`) queda.

**En el editor**, sección DO, bloque *Rain*: la casilla **storm: thunder and lightning flashes (like Marbella)**.
* Tildada (como venía): tormenta, igual que Marbella.
* Destildada: **lluvia tranquila**.

**Lo que cambia respecto de antes:**
* Reemplaza a la casilla anterior de "lightning". Esa casilla no hacía falta: el relámpago ya viene prendido.
* Las copias hechas antes (Washington Park) siguen siendo con tormenta.

**Probado con el arnés:**
* con tormenta, el objeto queda intacto;
* sin tormenta, el indicador y los seis sonidos quedan en 0 y el de la lluvia queda.

**No probado en el juego.**

## 104. Paredes grises en dust2_cs2 y mirage_cs2: la luz del mapa de CS (lightmaps)
**Qué pasaba.** No faltaba ninguna textura: las 175 y 184 texturas del mapa están en el zip y se cargan. Pero en estos mapas de CS2 pasados a CS 1.6, muchas texturas son grises:
* `dust_brick01`: color medio (131, 127, 122), casi sin contraste;
* `dust_wall01`, `dust_wall03`, `dust_bote05`, etc.

En CS, el color tostado y las sombras los pone la **luz del mapa**: cada pared se dibuja como *textura × lightmap* (sol cálido, ambiente azulado, sombras). El juego no tenía esa luz, así que esas paredes quedaban grises y planas, como en el video.

**Lo que hace ahora.** El juego ya sabe dibujar un material con **dos texturas**: la segunda multiplicada ×2 (`MODULATE2X` en la etapa 1 de `vtKernel`). Es lo que usan sus propios mapas con las texturas `glow_*` / `Grad_*`. El editor:
1. lee los lightmaps del `.bsp` (estilo 0 de cada cara);
2. los acomoda en páginas de 512×512, con cada cara alineada a los bloques DXT para que no se mezclen colores;
3. las guarda como texturas nuevas `<mapa>_lm0.tex`, `_lm1`… Nunca pisan una del juego;
4. le da a cada malla hecha desde el `.bsp` esa segunda textura y segundas coordenadas (vértice tipo 1, como los del juego).

**Brillo:**
* 128 deja la textura igual;
* la luz de sol típica queda en ~140 (un poco más clara y cálida);
* las sombras, más oscuras.

Los triángulos que no salen de una cara del `.bsp` (autos, palmeras, mallas propias) reciben la luz típica del mapa.

**No cambia:** las colisiones, el height map ni la cantidad de mallas.

**En el editor:**
* **Importar .bsp** y **Create from .bsp**: casilla nueva *its light: sun, shadows, lamps*, tildada por defecto.
* **Textures**: *the .bsp this map was made from* + **Add the light of the .bsp (sun, shadows)**, para un mapa ya hecho. Dónde quedó apoyado el mapa lo encuentra solo, comparando sus paredes con las del `.bsp`.

**Los mapas del usuario** (con sus cambios):
* `mp_do_dust2_cs2.zip`: 687 mallas con luz, 14 texturas de luz;
* `mp_do_mirage_cs2.zip`: 696 mallas con luz, 13 texturas de luz.

**Prueba nueva:** una arena con lightmaps (piso claro, paredes oscuras). Comprueba:
* las mallas importadas toman la luz;
* las del mapa no se tocan;
* las colisiones quedan igual;
* en un mapa importado sin luz, la ubicación se encuentra sola y la luz se agrega una sola vez.

**No probado en el juego.**

## 105. Bomba en 0:00, HUD de DO, cierre al salir, agua de aztec, clima en todos los modos, luz de CS, autos, HD, About
**Versión:** el About muestra ahora `versión - rev fecha hora` (ahora `v1.0.5 - rev 21/11/2026 09:28`), el enlace `https://github.com/Lahrenheit/VToyEditorPlus` y, debajo del título, "Based on Patoke's VToyEditor". También se actualizó `version_info.txt`.

### La bomba que explota en 0:00 y gana el rojo
En el video, la bomba se plantó en 0:08. El reloj pasó a 0:33 (el tiempo que le quedaba a la bomba más 2 s), pero la explosión llegó recién en 0:00, junto con el "fuera de tiempo", y ganó el rojo.

Lo que fallaba:
* la explosión llega desde el servidor con un poco de demora;
* la bomba que explota sale enseguida de la lista de bombas de la escena. Por eso el control "una bomba que explotó hace un momento" no la encontraba.

**Arreglo** (código de la bomba, versión 2):
* el Run de la escena anota cuándo vio por última vez una bomba activa o explotando, aunque después salga de la lista;
* en 0:00 se esperan 3 s más si eso pasó hace menos de 6 s, y la ronda la gana la explosión;
* el reloj muestra ahora el tiempo de la bomba más 3 s (antes, más 2).

Un arnés nuevo (`tools/asm/otharness.c`) corre ese código de verdad (32 bits) con el juego simulado:
* el tiempo de plantado se corre una sola vez;
* 0:00 con la bomba activa;
* la bomba atrasada;
* la bomba que explotó y salió de la lista;
* ninguna bomba.

**Ojo con "ALL must be blown up":** las copias `mp_DestroyTheTargetCS*` de dust2 y mirage tienen esa casilla tildada. Con ella, volar una sola zona no gana: hay que volarlas todas antes de 0:00. Para jugar como en CS 1.6 (cualquier zona gana), hay que destildarla.

### El HUD de DO que quedaba en otros mapas, y el cierre del juego al salir
Los iconos de objetivos que agrega la copia DO (AddSprite) nunca se sacaban:
* quedaban en pantalla en el mapa siguiente;
* como la escena se rehace en cada ronda (`__ReStart__` → `Reset`), se juntaban de a 4 por ronda.

Ahora el final de la escena los saca con `RemoveRenderObject`, como hace el juego con sus propios iconos en ese mismo lugar. Para la cantidad de iconos se usa una variable nueva (`V_NSPR`).

Creo que la acumulación de iconos también explica el cierre del juego al salir después de jugar mucho ese mapa: sprites viejos apuntando a texturas ya liberadas. No lo pude comprobar.

Además, la lluvia tranquila ahora libera (`ReleaseSound`) los seis truenos en lugar de solo vaciarlos. Antes se perdían seis sonidos por ronda.

**En el editor:** si la DLL del mapa la hizo un editor anterior, la sección DO lo avisa en amarillo y ofrece **Update the map's DLL**, que la rehace con todo lo que tenía.

### El agua que parpadea (aztec)
El `func_water` de CS traía todas sus caras:
* la superficie, vista de arriba y de abajo;
* el fondo, apoyado en el piso de la pileta (el mismo plano: parpadea);
* los costados bajo el agua.

Cambios:
* **Textures > Water that flickers in the game**: deja solo la superficie, con el material de dos caras. En aztec pasa de 830 triángulos a 67. La colisión no cambia.
* **Al importar un .bsp**: el agua ya viene solo con su superficie.

### Clima en todos los modos (Gameplay > Weather)
Sección nueva en *Map tools > Gameplay*. Tiene:
* lluvia;
* tormenta (truenos y relámpagos) o lluvia tranquila;
* salpicaduras (solo DO);
* **volumen de los truenos** y **de la lluvia**, de 0 a 100 %.

Cómo funciona en cada modo:
* **DO:** igual que antes, la copia de la DLL de DO (mantiene zonas y tiempo de bomba).
* **DM / DMT / banderas:**
  * una copia de la DLL del modo que llueve en ESTE mapa (`patch_map_name`, ahora con la marca `VTOYMAP`);
  * más una sección `.vtoyw` (`tools/asm/weather.s`) cuyo único `call [AddShower]` pasa por un stub;
  * ese stub llama a `AddShower` y después a `fix_shower` (`tools/asm/shower.inc`, que también usa la copia DO).
* **Las armas elegidas para el mapa se mantienen**, y "Weapons" mantiene la lluvia.

**Volumen:**
* El juego pone el volumen de cada trueno justo antes de sonarlo (intensidad × 7 + 0,3), así que no se puede bajar desde la DLL.
* En su lugar, el editor hace copias más bajas de los wav del juego, solo para el mapa (`wavs/<mapa>_<vol>_trueno.wav`…; PCM 8/16/24/32 bits o float).
* `fix_shower` libera el sonido del juego y carga la copia (`LoadSound`, igual que lo hace vtShower).
* Las copias van en el zip del mapa y el instalador nunca reemplaza un archivo distinto. Los sonidos del juego y los otros mapas no cambian.

El bloque de lluvia que estaba en la sección DO pasó a esta sección. *Weather* (Look y el panel principal) quedó con el cielo de tormenta y la luna.

### La luz de CS: modelos, vista en el editor, guardar con o sin
* **Modelos** (autos, palmeras, macetas, cajas): toman la luz del piso que tienen debajo, como en CS. Un mesh que es todo modelo recibe una sola luz; un mesh del mapa con algunos triángulos sueltos, una por triángulo. Antes recibían una luz "típica" o quedaban sin luz.
* **Color:** el tono ahora aplica la gamma a cada color por separado, como la gamma de luz de CS. El sol naranja de mirage queda cálido, no anaranjado.
* **Editor:**
  * la vista dibuja la segunda textura ×2, como el juego (atributo 3, `uTexture1` / `uUseLM` en el shader);
  * casilla *show the CS light in the editor*;
  * **Take the CS light off** deja el mapa como antes (`lightmap.strip`), y *Add the light* la vuelve a poner;
  * el mapa se guarda como se ve;
  * el `.bsp` usado queda recordado por mapa.

### Autos indestructibles con la forma del auto, y la vuelta
* **Make it indestructible:** las cajas de colisión siguen el perfil del auto (`meshbox.profile_boxes`: 16 cortes a lo largo, unidos cuando son parecidos). Capó y baúl quedan bajos y la cabina alta, así se ve y se dispara por encima de las partes bajas. Son de 3 a 6 cajas según el modelo.
* **Make it a car that can be blown up again:** vuelve a `mp_CCar` y saca las cajas de adentro del auto. También existe para todos los autos de decorado del mapa.

### HD
* **Mesh o prop seleccionado** que cambia con la distancia: **HD: full detail at any distance (this one)**. Con **back to the game's far versions** vuelve a como estaba.
* **Módulos con modelo `_hd`:** muestran "HD" y **back to the game's model**.

**Probado:** con pruebas nuevas y arneses de 32 bits. **No probado en el juego.**

## 106. mp_do_mirage_cs2: paredes transparentes en el mercado (y huecos en dust2_cs2)
**El problema.** En el mercado faltaban las paredes de yeso de atrás de los estantes (`plaster_int02`), estantes `{pve_Hshelf01` y partes del techo. Por ahí se veía afuera del mapa.

**Por qué.** No las borraste vos: el mapa ya salió así de mi primera conversión. El importador de ese momento probaba solo el **centro** de cada cara. Si delante del centro había sólido (el estante pegado a la pared, otro bloque), la daba por "enterrada" y no la dibujaba. Después se corrigió: ahora prueba el centro y cerca de cada esquina, y descarta la cara solo si todo da a sólido o cielo. Pero los mapas ya hechos conservaban el hueco.
* mirage: 83 caras faltantes (mercado, techos `de_mwall44`, `cxdecwdd`, `de_mfence01`, `hwwall`…);
* dust2_cs2: 34 (piso bajo la estructura de madera, cajas `ikcrateb`, `dust_rollupdoor`…).

**Herramienta nueva** (*Textures*, debajo de la luz de CS): **Walls with no texture (see-through): draw again the faces of the .bsp missing**, con el mismo campo del `.bsp`.
* Compara cada cara que hoy dibujaría el importador con los triángulos del mapa (mallas y props): su centro y un punto cerca de cada esquina.
* Si ninguna parte está dibujada, la cara vuelve como malla nueva:
  * con la textura que el mapa ya usa para esa textura de CS;
  * si no hay ninguna, la que tiene el mismo nombre o la que trae el `.bsp`.
* Una cara dibujada en parte cuenta como dibujada, para no superponer dos caras que parpadeen.
* Si el mapa tiene la luz de CS, las caras nuevas la reciben medida contra la de todo el mapa (`lightmap.reference`). Así no salen más claras que el resto. Se agrega una página de luz nueva (`_lm0_2`) y no se toca ninguna textura existente.
* No cambian la colisión, el height map ni las demás mallas. Ojo: también vuelve una cara que hayas borrado a propósito.

**Mapas:** `mp_do_mirage_cs2.zip` y `mp_do_dust2_cs2.zip` rehechos sobre la última versión entregada (con luz y DLL al día):
* mirage: 841 → 883 mallas;
* dust2: 801 → 822 mallas.

**No probado en el juego.**

## 107. DLL comunes para los mapas DO de CS 1.6 y luz de CS en los 8 mapas
### Las dos DLL
Son copias de `mp_DestroyTheTarget.dll`, hechas siempre desde la del juego. La original no se toca.

**`mp_DestroyTheTargetCS.dll`**, una sola para `mp_do_dust2`, `mp_do_dust2_cs2` y `mp_do_mirage_cs2` (los tres zips traen el mismo archivo, byte por byte):
* zonas `bombZone` y `bombZone_B`: hay que volar **las dos** antes de 0:00 para ganar la ronda;
* el mapa trae dos bombas para levantar, una por zona;
* iconos de las zonas en el HUD; el minimapa apunta a la zona más cercana que sigue en pie;
* la bomba explota a los **40 s** de plantada;
* si en 0:00 hay una bomba puesta, el contador muestra los segundos que le quedan y la ronda sigue hasta que explota.

**`mp_DestroyTheTargetCS-Aztec.dll`**, para `mp_do_aztec`: lo mismo, más lluvia sin tormenta (sin truenos ni relámpagos) y salpicaduras en el piso.

Cada escena usa ahora esa DLL. Las copias anteriores (`mp_DestroyTheTarget_mp_do_dust2.dll`, `mp_DestroyTheTargetCS_mp_do_*.dll`, `mp_DestroyTheTarget_mp_do_aztec.dll`) quedan sin usar.

### Luz de CS en todos
`mp_dmt_rifle_india`, `mp_dm_pool_day`, `mp_dmt_pool_day`, `mp_do_dust2`, `mp_dmt_aim_map` y `mp_do_aztec` no la tenían; dust2_cs2 y mirage_cs2 se volvieron a iluminar con los arreglos de abajo.

Arreglos en `lightmap.apply` que aparecieron con los mapas viejos:
* **Triángulos sobre varias caras.** Los mapas hechos con un importador anterior tienen polígonos que cubren varias caras del `.bsp` en un mismo plano. El triángulo tomaba la luz de una sola cara y estiraba su borde sobre las demás: por ejemplo, un triángulo negro en el piso de aim_map, que salía de la sombra de abajo de una caja. Ahora ese triángulo se corta por las caras (`_cut_along_faces`), cada pedazo con su luz. La textura no cambia de lugar.
* **Carteles y tablas finas.** El dorso de un bloque fino está a una unidad del frente y casi siempre oscuro contra la pared. Ahora se elige primero la cara que mira hacia el mismo lado que el triángulo. Esto arregla, por ejemplo, el cartel "FY_POOL RULES", que salía mitad negro.
* **Agua con `!`.** CS la dibuja sin luz; ahora también queda así. El agua de pool_day (`bluewater`, sin `!`) sí lleva luz, como en CS.
* Al iluminar varios mapas seguidos se podía usar la tabla de caras del mapa anterior (caché por dirección de memoria). Corregido.

**No probado en el juego.**

## 108. Bomba en tiempo extra: explota en 0:00 y la ronda siguiente arranca con su tiempo
Problemas del video de prueba (los mismos en todos los mapas DO de CS, porque comparten la DLL):
1. **La bomba explotaba con el reloj en 0:02.** Cuando el reloj llega a 0:00 con una bomba puesta, el código le ponía los segundos que le faltaban a la bomba **más 3**. Ahora le pone **sus propios segundos**: el reloj marca 0:00 cuando explota. Si llega a 0:00 una fracción antes, agrega 0,25 s y sigue marcando 0:00. Si la bomba ya explotó pero la ronda todavía no se dio por ganada, espera de a 0,9 s, también en 0:00, hasta 3 s.
2. **La ronda siguiente arrancaba en 0:03, parada, y ganaba el rojo.** Durante el marcador de fin de ronda el reloj del juego queda congelado (en 0:02). Al reanudarse se le vencía el tiempo de golpe, y ese "0:00" viejo llegaba después de que la ronda nueva ya había puesto 7:00. Antes, la espera de 3 s lo tomaba por propio: ponía 0:03, y después el juego daba la victoria por tiempo al rojo. Con el juego original pasaría lo mismo si una bomba ganaba con menos de un minuto.

Ahora un 0:00 que no es de la ronda actual se ignora y no toca el reloj:
* la ronda ya está ganada (`[escena+0x638]`, "reinicio pendiente");
* o el reloj tiene minutos o más de medio segundo (la ronda nueva ya lo reinició).

Código de la bomba **versión 3**: las copias anteriores aparecen como "desactualizadas" en el editor y se actualizan al volver a aplicar el tiempo de bomba. El harness nativo (`tools/asm/otharness.c`) prueba los casos nuevos.

`mp_DestroyTheTargetCS.dll` y `mp_DestroyTheTargetCS-Aztec.dll` rehechas, y también los 4 zips DO.

**No probado en el juego.**

## 109. DO: una zona volada no admite otra bomba; calcos que parpadeaban; el "espejo" antes de B
### No se puede volver a plantar en una zona ya volada
Cuando hay que volar todas las zonas, la que ya explotó aceptaba otra bomba. La bomba (`mp_bomb.dll`) solo descarta una zona mientras está explotando (`+0x178`, ~60 cuadros). El "Estás en el objetivo / Pon la bomba" sale del radio de la zona: `BombZone::Run` compara la distancia con `[zona+0x160]` y manda `__enterRadius__`.

El código de zonas (`.vtoyz`, `rzero` en `tools/asm/bombzones.s`, cada cuadro):
* cuando una zona queda destruida, guarda su radio y lo pone en 0: nadie "entra" y no se puede plantar;
* cuando el reinicio de la ronda la muestra entera de nuevo, le devuelve el radio;
* si el radio guardado era de otro objeto (otra ronda u otro mapa), lo descarta.

Lo prueba `harness.c`. Las DLL anteriores aparecen como desactualizadas ("a zone already blown up takes a second bomb").

### Calcos que parpadeaban (dust2_cs2, sitio B)
Carteles, molduras y manchas de los mapas de CS son brushes de entidad (`{dust_kasbah`, `{dust_overlay1/2`, `{dust_bsite`, `dust_paper02`…) a **1 unidad** delante de la pared. CS dibuja las entidades después del mundo; Torrente las ordena solo por profundidad, y a la distancia los dos planos se pelean.

Ahora quedan a `bspfix.OVERLAY_GAP` = **4 unidades** de CS de su pared:
* en las importaciones nuevas (`convert(lift=True)`);
* en los mapas ya hechos, con **Blinking decals / dark see-through sheets: fix them from the .bsp** (en *Textures*). Mueve solo los triángulos dibujados con la textura de ese calco, con vértices propios, y conserva su luz.

### El "espejo" antes de entrar a B (dust2_cs2)
Era un rayo de sol: `func_illusionary` aditivo (render mode 5, `fade02` y `black`). CS suma sus colores a la imagen y sus partes negras desaparecen. Torrente lo mostraba como una lámina oscura transparente con bordes negros.

Los brushes aditivos ya no se dibujan (`invisible_entity`). Con la misma herramienta se sacan de los mapas ya hechos, solo los triángulos con la textura de esa cara. Así una pared o un auto pegado a un bloqueador invisible no se tocan.

### Mapas
| Mapa | Triángulos de calcos movidos | Triángulos del rayo sacados |
|---|---|---|
| dust2_cs2 | 195 | 39 |
| mirage_cs2 | 39 | — |
| aztec | 52 | — |
| pool_day (dm / dmt) | 13 | — |

En todos, después de arreglar: 0 caras del `.bsp` faltantes. Las DLL `mp_DestroyTheTargetCS*.dll` fueron rehechas.

**No probado en el juego.**

## 110. mp_do_aztec se cerraba al terminar de cargar: mallas demasiado grandes
**El problema.** La barra de carga llegaba al final y el juego se cerraba sin mensaje. La DLL de aztec (`mp_DestroyTheTargetCS-Aztec.dll`) tiene todos los enganches en orden y los puntos de importación correctos. La diferencia está en el mapa.

**Por qué.** aztec se hizo con un importador anterior, que armaba una malla por textura con todo el mapa adentro. La más grande tenía 7.331 vértices. Con la luz de CS cada vértice ocupa 40 bytes en vez de 32, y quedó en **7.837 vértices: 313 KB** en un solo bloque.

| Mapa | Malla más grande | Tamaño | ¿Funciona? |
|---|---|---|---|
| Mapas del juego | 1.427 vértices | — | sí |
| dust2 (con luz) | — | 234 KB | sí |
| mirage_cs2 | — | 128 KB | sí |
| dust2_cs2 | — | 81 KB | sí |
| aztec (con luz) | 7.837 vértices | 313 KB | no |

Todo lo que funciona está por debajo de 256 KB. No tengo el juego para confirmarlo, pero es lo único de aztec fuera de lo que funciona.

**Herramienta nueva:** **Cut meshes too big for the game (the game closes after loading)**, en *Textures*. Corta cada malla de más de `MESH_MAX_VERTICES` = 2.000 vértices:
* la divide por la mitad del lado más largo, una y otra vez, hasta que cada parte quede por debajo del límite;
* los triángulos, las texturas y la luz quedan iguales;
* la colisión no cambia;
* cada parte queda en los sectores que toca.

Aplicar la luz de CS (`bsp_light`) ahora la usa sola.

**Mapas:**
* aztec: 51 → 55 mallas, la más grande de 1.989 vértices. Mismos 14.541 triángulos, misma área, mismas 2.622 cajas.
* dust2: 34 → 40 mallas.
* pool_day dm / dmt: 26 → 27 mallas.
* rifle_india, aim_map, dust2_cs2 y mirage_cs2 ya estaban por debajo.

**No probado en el juego.**

## 111. dust2_cs2: parpadeos y la caja del medio; mirage_cs2: rejas y barandas que dejan pasar las balas
**Parpadeos (dust2_cs2, también mirage_cs2).** Los videos señalaban dos cosas distintas:
* **Placas finas dibujadas dos veces.** La paja bajo los techos, las rejas, los tablones y las tapas de cajas son placas de 1 a 3 unidades con una cara de cada lado. El juego dibuja cada cara de los dos lados, así que en el mismo lugar quedan dos imágenes casi pegadas que pelean a la distancia. Ahora se dibuja una sola: la otra (la que mira a la pared de al lado) se saca. Herramienta nueva `bspfix.thin_backs`.
* **Calcos tallados en el mundo.** Los paneles tallados de dust2_cs2 (`{dust_kasbah`) no son entidades: son caras del mundo, dos espalda con espalda en el mismo plano, a 1 unidad de la pared. El arreglo de §109 solo miraba entidades, y además un calco apoyado sobre varias caras de pared quedaba sin mover. Ahora también se apartan 4 unidades de la pared. Para reconocer qué triángulo es de cuál cara se mira hacia dónde da cada uno.

El botón **Blinking decals / dark see-through sheets** (en *Textures*) hace las tres cosas en un mapa ya hecho: aparta los calcos, saca los rayos de luz y saca la cara de atrás de las placas finas.

**La caja del medio (dust2_cs2).** Al frente de la caja, detrás del pallet, el importador viejo había dibujado solo un pedazo de la cara: por el resto se veía el cielo. **Walls with no texture (see-through)** ya agregaba las caras que faltaban enteras. Ahora también agrega los pedazos que faltan de una cara dibujada en parte (`bspimport.uncovered_parts`), con su textura y su luz.
* dust2_cs2: 7 pedazos (la caja y 4 más).
* mirage_cs2: 32 pedazos (cajas, libros, maderas).

**Rejas y barandas (mirage_cs2).** La colisión de un mapa de CS sale de su "clip hull": lo sólido agrandado por la caja del jugador. Ahí un hueco más angosto que el jugador queda relleno: entre los barrotes de una ventana, entre los caños de una baranda. La pared queda como una placa entera, y como Torrente usa la misma colisión para jugadores y balas, las balas frenaban en el aire. En CS las balas usan lo sólido de verdad y pasan por los huecos.

Herramienta nueva **Bars, grilles, railings: bullets through the gaps (from the .bsp)**, en *Textures* (`open_bsp_grilles`; también al importar un .bsp nuevo). Para cada pared de la colisión:
* palpa lo sólido de verdad en una grilla de 2 unidades, de frente hasta el fondo de la pared;
* un **hueco** es un lugar vacío con algo sólido de verdad a los dos lados, más cerca que el ancho del jugador (barrote a izquierda y derecha, o caño arriba y abajo);
* un vacío que llega al borde de la pared sin nada del otro lado **no** es hueco: un CLIP invisible (sobre un muro bajo, en el borde del mapa) queda como estaba;
* los barrotes pintados en una textura transparente también cuentan como sólidos donde está el dibujo. La ventana azul de mirage es así: barrotes `{desert_wire51` en un brush que no es sólido, con un CLIP detrás.

La pared se reemplaza por los barrotes, los caños, los postes y el muro alrededor (caras en el .hm y cajas). Las balas pasan por los huecos y los jugadores siguen frenando en la estructura.

Para que un jugador no se meta entre dos postes, solo se abren huecos de hasta 16 unidades de ancho (unos 40 cm). Los huecos entre caños de una baranda (de arriba a abajo) se abren hasta 38 unidades de alto.

mirage_cs2: se recortaron 745 paredes. Las cajas pasaron de 728 a 4.556 y las caras del .hm de 828 a 4.691; el mapa queda en 20.109 cajas en total (antes 16.281). Esto incluye:
* la ventana con rejas del edificio azul: quedan los 6 barrotes y el marco;
* la baranda grande de medio, frente a la pared rosa del agujero: quedan los caños, los postes y el muro de abajo.

También: un panel rompible (`func_breakable` fino) se sacaba siempre como "abierto"; ahora solo si tiene aire de los dos lados, porque un tablón apoyado en una caja tiene que quedar.

**No probado en el juego.**

## 112. mp_do_aztec: el agua del río seguía parpadeando
**Por qué.** aztec se hizo con un importador anterior, que dibujaba todas las caras del agua:
* la superficie;
* la parte de abajo de la superficie, en el mismo plano;
* el fondo, apoyado sobre el lecho del río;
* los costados, apoyados contra las orillas.

Como el juego dibuja cada cara de los dos lados, en el mismo lugar quedaban dos o tres imágenes que se pisaban. El importador de ahora solo dibuja la superficie, pero el mapa ya estaba hecho.

**Arreglo.** El botón **Blinking decals / dark see-through sheets** ahora también saca del mapa los triángulos del agua que el importador ya no dibuja. Solo queda la superficie, que se ve igual desde abajo porque se dibuja de los dos lados.
* Para el agua de una entidad (`func_water`), una cara que mira hacia arriba cuenta como superficie si no tiene agua de la misma entidad encima. Así el agua a distintos niveles conserva cada nivel.
* El agua del mundo (texturas `!`) conserva solo las caras que miran hacia arriba.
* Un triángulo con la textura del agua que cae sobre otra cara del mapa (el lecho, la orilla) ahora sí se saca. Antes se dejaba por si era un tope invisible contra una pared. Ahora solo se deja si esa otra cara tiene la misma textura.
* `thin_backs` ya no mira las caras de agua que no se dibujan. Si no, podía quedarse con la de abajo y borrar la superficie.

**aztec.** Se sacaron 786 triángulos: el agua, que antes tenía 953 triángulos, quedó con los 67 de la superficie. También se sacaron las caras de atrás de 340 triángulos de placas finas (§111). La DLL no cambió.

**No probado en el juego.**

## 113. DO: el juego se cerraba solo unos segundos después de salir del mapa (aztec)
**Qué pasaba.** Al salir de aztec, el juego desarma la escena con su destructor. Este es el orden de la DLL de DO del juego:
1. saca dos sprites;
2. desconecta;
3. borra objetos;
4. `RemoveSceneObjects(6)`: libera los objetos de la escena de una vez;
5. `DeleteSky`;
6. suelta sus sonidos.

Las copias hechas por el editor sacaban la lluvia (`RemoveRenderObject`) y los iconos del HUD (`RemoveSprite`) en el paso 6. Para entonces el paso 4 ya podía haber liberado esos objetos, y se liberaban dos veces. El cierre llega unos segundos después, cuando se reusa esa memoria.

**Confirmado en `vtKernel`:** el constructor de `vtShower` le pone tipo 6 a la lluvia (`[obj+8] = 6`, igual que a los sistemas de partículas de las salpicaduras). `RemoveSceneObjects(6)` borra todos los objetos de tipo 6. Así que la copia vieja borraba la lluvia por segunda vez. Pasa al salir y también cuando la ronda termina y la escena se rehace, como cuando el amarillo gana después de volar los dos sites. Los sprites del HUD son de tipo 2: a esos no los toca.

`mp_deathMatch` saca su propia lluvia de Marbella **al principio** de su destructor, antes de todo eso. Lo vi en su código: `RemoveRenderObject([CGame+0x1334])` antes de `DisconnectClientFromServer` y de `RemoveSceneObjects(6)`. Ahí lo hacía mal la copia de aztec, la única con lluvia. Revisé también lo demás en `vtKernel`: el destructor de la lluvia acepta los truenos vacíos de la lluvia sin tormenta, así que eso no era el problema.

**Arreglo.** El enganche del final de la escena pasa al principio del destructor, en el mismo lugar que usa `mp_deathMatch`: después del primer sprite, en `mov eax,[esi+604h] / test eax,eax`. Son instrucciones sin direcciones absolutas, así que no hay reubicaciones. El código hace lo mismo que antes y después repite esas dos líneas con sus flags (`push` destino / `mov` / `test` / `ret`).
* En el arnés (`harness.c`), el retorno ahora controla `eax` y el flag ZF de esas dos líneas.
* Una copia hecha antes queda marcada como desactualizada ("the game can close by itself a few seconds after leaving the map"). Al rehacerla se restaura el lugar viejo y se engancha el nuevo. Lo probé con la DLL de aztec que te había mandado.

**DLL nuevas:**
* `mp_DestroyTheTargetCS-Aztec.dll` (con lluvia).
* `mp_DestroyTheTargetCS.dll` (sin lluvia). Los iconos del HUD también se sacan ahora en el lugar correcto. Va dentro de los zips de dust2, dust2_cs2 y mirage_cs2.

**No probado en el juego.**

## 114. fy_pool_day: la franja negra al costado del cartel de reglas
**Qué era.** El cartel ("FY_POOL RULES") es un brush de 1 unidad de espesor, a 1 unidad de la pared. Desde §109 su frente se aparta 4 unidades para que no parpadee, pero sus bordes (también de 1 unidad) quedaban pegados a la pared. Con la luz de CS esos bordes salen negros, así que de costado se veía una franja oscura, como una sombra.

**Arreglo.** Los bordes de un calco que se aparta de la pared ya no se dibujan (`bspfix.decal_sides`). Esto vale solo si todo el brush es fino en esa dirección: un calco entero, no una caja que casualmente queda cerca de una pared.
* Al importar un .bsp: se saltean.
* En un mapa ya hecho: los saca el botón **Blinking decals / dark see-through sheets**.

En pool_day son 8 caras: el cartel de reglas y el de "No crapping". Al rehacer pool_day, el mismo botón también sacó la cara de atrás de 404 triángulos de placas finas (§111): azulejos blancos, acero, vidrios. El material se dibuja de los dos lados, así que se siguen viendo.

**Mapas:** `mp_dm_pool_day` y `mp_dmt_pool_day`.

**No probado en el juego.**

## 115. Triángulos encimados al poner la luz de CS (parpadeos), y la espalda de los calcos
**Triángulos encimados.** Al poner la luz de CS, `_cut_along_faces` corta los triángulos que pasan por encima de varias caras del .bsp. Para eso buscaba caras en un margen de 1,5 unidades del plano del triángulo. En el frente de un calco (a 1 unidad de su pared) entraban dos grupos de caras: las del propio calco y las de la pared. Los pedazos de las dos se sumaban, así que el triángulo quedaba cubierto dos veces, cada vez con otra luz, y eso parpadeaba.

Ahora:
* solo se usan las caras del plano más cercano;
* si los pedazos suman más del 102 % del triángulo (caras encimadas), el triángulo queda entero.

Triángulos encimados que había en los mapas ya hechos:

| Mapa | Triángulos encimados |
|---|---|
| dust2_cs2 | 810 (610 de los paneles tallados `dust_kasbah`) |
| aztec | 187 |
| pool_day | 14 (los dos carteles) |
| dust2 | 12 |

Todos se rehicieron. Lo que queda ya venía así en el mapa importado, antes de poner la luz:
* pool_day y dust2: 0;
* dust2_cs2: 15, casi todos dentro de modelos (la limusina);
* aztec: 45, maderas y un generic que en el .bsp ya están repetidos.

**La espalda de los calcos.** El cartel "No crapping" de pool_day tiene la espalda con la textura del otro cartel. Por eso `thin_backs` no la emparejaba con su frente, y la espalda quedaba sobre el plano de la pared, parpadeando con ella. Ahora `decal_sides` también deja afuera la cara de un calco que mira a la pared.

**No probado en el juego.**

## 116. Dos mapas nuevos: mp_do_inferno_csgo y mp_do_cbble_csgo (DO 16 contra 16)
Los dos se hicieron con **New map from CS** (modo DO, 16 por equipo), la luz de CS 1.6 y el DLL compartido de dust2 / mirage (`mp_DestroyTheTargetCS.dll`: las dos zonas, HUD, radar, bomba de 40 s, sin replantar). El DLL no cambió.

| Mapa | De | Texturas | Inicios (CT / T) |
|---|---|---|---|
| `mp_do_inferno_csgo` | `de_inferno_go.bsp` | `inferno_go.wad` (212 de 213; `reflect1`, de `decals.wad`, sale con una textura de Torrente) | 9 / 11 en el .bsp → 16 / 16 |
| `mp_do_cbble_csgo` | `de_cbble_csgo.bsp` | 116 dentro del .bsp, 9 de `halflife.wad` | 16 / 16 |

**Más puntos de inicio.** Si el mapa de CS tiene menos inicios que los pedidos por equipo, ahora el importador agrega los que faltan al lado de los del equipo (`bspimport.more_starts`). Cada uno:
* está sobre el piso, con la caja del jugador libre y lugar alrededor;
* queda a 56 unidades o más de los otros y lejos de los modelos;
* se llega caminando derecho desde el inicio más cercano del equipo (sin pared ni pozo en el medio, escalones de hasta 18).

En inferno se agregaron 7 inicios CT y 5 T.

**Caras apretadas contra otra (parpadeos y manchas oscuras).** En cbble había 602 pares de caras pegadas en el mismo plano, mirando para lados opuestos. Por ejemplo:
* el fondo de una caja (`func_wall`) apoyado en el piso;
* la parte de arriba de una viga contra el techo;
* dos `func_wall` que se tocan.

CS no las muestra. Torrente dibuja cada cara de los dos lados, así que las dos peleaban en el mismo lugar. Herramienta nueva `bspfix.buried_faces`: saca una cara cuando se cumplen las tres condiciones:
* caras opuestas a menos de 0,6 unidades la tapan entera;
* esas caras son de brushes que no dejan ver a través;
* justo delante de ella hay sólido de esos brushes.

Una caja sobre una reja (`{`) queda como está. Ahora el importador no las dibuja, y **Blinking decals / dark see-through sheets** las saca de los mapas ya hechos. Pares que se pisan, antes → después:
* cbble: 602 → 42;
* inferno: 1.789 → 561. Casi todos los que quedan están dentro de modelos (faroles, pallets, tachos) y tienen la misma textura de los dos lados.

**Hojas y carteles de los modelos dibujados dos veces.** Los modelos de CS (yucas, álamos, faroles, pallets de inferno) hacen las hojas con dos triángulos espalda con espalda. En Torrente los dos se dibujan de los dos lados y se pisan. Ahora queda uno de cada par:
* el importador no dibuja el segundo;
* el mismo botón los saca de los mapas ya hechos (`remove_twin_triangles`).

**Arreglo.** Reconstruir caras (`restore_bsp_faces`) se rompía con mapas que tienen calcos. El cálculo de caras faltantes compara cada cara con y sin el calco movido, pero las dos listas no salían iguales: los bordes del calco se dejaban afuera solo en una. Ahora las dos dejan afuera las mismas caras.

Rejas y barandas (§111): en inferno se recortaron 378 paredes y en cbble 295.

**No probado en el juego.**

## 117. Aviso de versión nueva (GitHub)
Al iniciar, el editor busca en segundo plano si hay una versión más nueva en los *releases* de `https://github.com/Lahrenheit/VToyEditorPlus`. No hace esperar: si no hay conexión, no pasa nada.

**Si encuentra una más nueva** que la propia (`APP_REV`, ahora `v1.0.16`), sale un cartel con:
* cuál es (por ejemplo "Hay una versión más reciente del editor: v1.0.17"), cuál es esta, la fecha y las primeras líneas de sus notas;
* el link a su página de GitHub, para descargarla a mano;
* **Descargar y descomprimir junto al programa**:
  * baja el `.zip` del release (o el código fuente si el release no trae `.zip`);
  * lo descomprime en una carpeta **nueva** al lado del programa, por ejemplo `VToyEditorPlus-v1.0.17`;
  * después está el botón **Abrir la carpeta**.

No se pisa nada: el programa que está abierto, `vtoy_editor.json` y los demás archivos quedan como estaban. Para pasar a la versión nueva hay que cerrar el editor y abrir el `VToyEditor` de esa carpeta. Cuando funcione, la carpeta vieja se puede borrar.

**Menús:**
* *Settings > Buscar versiones nuevas al iniciar* prende o apaga la búsqueda (`check_updates` en `vtoy_editor.json`, prendida por defecto). La misma casilla está en el cartel.
* *Help > Buscar versiones nuevas ahora* busca en cualquier momento. Si ya es la última o no hay conexión, también lo avisa.

**Para que funcione**, cada versión tiene que publicarse como *release* en GitHub:
* con un tag con números, por ejemplo `v1.0.17` (se comparan los números con los de `APP_REV`);
* con el `.zip` del programa adjunto (si hay varios, se prefiere uno con "win", "exe" o "editor" en el nombre).

No se cuentan los borradores ni los *pre-release*.

`vtoy/updater.py` (nuevo); los `.bat` de compilación lo incluyen con `--hidden-import vtoy.updater`.

**No probado en Windows:** desde acá no hay acceso a internet ni a la ventana del editor. Probé la búsqueda y la descarga con respuestas simuladas.

## 118. Actualizar solo: .7z, cerrar, reemplazar y volver a abrir
**Releases en .7z.** El archivo del release puede ser `.zip` o `.7z`. Para descomprimir un `.7z` el editor usa, en este orden:
1. `py7zr` (ahora está en `requirements.txt` y `build_exe.bat` lo mete en el .exe);
2. el `7z.exe` de 7-Zip, si está instalado;
3. el `tar.exe` de Windows.

Si ninguno puede, lo avisa: hay que instalar 7-Zip o subir un `.zip`. Si el archivo trae una sola carpeta arriba (por ejemplo `VToyEditor/…`), se usa lo que hay adentro.

**Descargar y actualizar.** El botón del cartel ahora:
1. baja el release y lo descomprime en `_vtoy_update`, al lado del programa;
2. avisa: **"Para actualizar es necesario cerrar el editor: se reemplazan sus archivos por los nuevos y se vuelve a abrir"**;
3. si no hay cambios sin guardar, cuenta 10 segundos y cierra el editor solo.

En el cartel hay dos botones:
* **Cerrar y actualizar ahora**. Si hay cambios sin guardar, primero pregunta si guardarlos, como siempre al salir.
* **Más tarde**: la actualización se hace cuando se cierre el editor.

**Al cerrar** se abre una ventanita de consola que:
1. espera a que el editor termine;
2. copia los archivos nuevos sobre los del programa con `robocopy`, reintentando si alguno sigue bloqueado; `vtoy_editor.json`, `imgui.ini` y `vtoy_editor.log` no se tocan;
3. borra `_vtoy_update`;
4. abre el editor nuevo y se borra a sí misma.

Si la copia falla, la ventana queda abierta y dice dónde están los archivos nuevos para copiarlos a mano.

**Cuándo no reemplaza nada:** si lo descargado no tiene el programa en su primer nivel (`VToyEditor.exe`, o `run_editor.py` + `vtoy` si es el código fuente), o si no es Windows. En esos casos los archivos quedan en `_vtoy_update` con el botón **Abrir la carpeta**.

**Para el release:** subí el contenido de la carpeta `dist\VToyEditor` (`VToyEditor.exe` + `_internal`) comprimido en `.zip` o `.7z`, con un tag como `v1.0.18`.

**No probado en Windows:** desde acá no hay Windows ni internet. Se probó con descargas simuladas: el .zip, el .7z con otra herramienta de descompresión, y el contenido del script de reemplazo.

## 119. Una sola versión: la de cada entrega
Antes había una versión fija, "v1.0", en el título del About y en las propiedades del .exe. Se sacó. Ahora la versión es una sola: `APP_REV` de `vtoy/__init__.py`, que es la que sube en cada entrega (ahora `v1.0.18`).

* **About:** el título dice solo **VToyEditor Plus+**. Debajo, en amarillo, sigue `v1.0.18 - rev fecha hora`.
* **Búsqueda de versiones nuevas (§117):** compara con ese mismo número.
* **Propiedades del .exe** (*Detalles*): versión del archivo y del producto `1.0.18` (`filevers` 1.0.18.0). `version_info.txt` ya no se edita a mano: lo escribe `tools/make_version_info.py` a partir de `APP_REV`. `build_exe.bat` lo corre antes de compilar, así cada .exe sale con su número.

Una prueba verifica que `version_info.txt` coincida con `APP_REV`.

**No probado en Windows** (el .exe no se compiló acá).

## 120. README en tres idiomas, manual de usuario en PDF (español, inglés y portugués)
* **README nuevo** (`README.md`): qué hace el programa, cómo instalarlo y abrirlo, primeros pasos y atajos principales, en **inglés, español y portugués**. El README técnico anterior (§1–§119) pasó a este archivo, `docs/CHANGELOG.md`. Las secciones nuevas se agregan acá.
* **Manual de usuario en tres idiomas**: `docs/Manual_VToyEditorPlus_es.pdf`, `_en.pdf` y `_pt.pdf` (27–28 páginas cada uno). Tienen:
  * carátula con el **icono del programa** (V+), que también está en el encabezado de cada página y en "Acerca de este manual";
  * **índice con enlaces**: cada título lleva a su página, y el pie de cada página tiene **▲ Índice** (▲ Contents) para volver;
  * marcadores del PDF y enlaces entre capítulos.

  Capítulos:
  1. Introducción y las piezas de un mapa
  2. Instalación, configuración y actualizaciones
  3. La pantalla del editor (con un dibujo de sus partes)
  4. Moverse y seleccionar
  5. Editar lo que hay en el mapa
  6. Todas las herramientas del mapa por categoría
  7. Modos de juego y tutorial "un mapa desde cero"
  8. Mapas desde Counter-Strike 1.6
  9. Mapas desde Torrente, el juego
  10. Guardar, probar y compartir
  11. Solución de problemas
  12. Atajos de teclado

  Los nombres de menús y botones son los que muestra el editor en cada idioma.
* **Cómo se arma:** `python tools/make_manual.py` arma los tres; `python tools/make_manual.py en` arma uno solo. Necesita `reportlab` (el editor no). Cada frase está en el script como `t(español, inglés, portugués)`, y la versión sale de `APP_REV`.
* **Ayuda ▸ Manual de usuario (PDF)** abre el manual en el idioma del editor. Si no está, abre el inglés. `build_exe.bat` incluye los tres en el .exe.

## 121. Escaleras de inferno y cbble, objetos con triángulos de luz
Volví a armar **mp_do_inferno_csgo** y **mp_do_cbble_csgo** con estos tres arreglos.

**1. Ranuras en el piso de las escaleras.** La colisión del piso sale del "hull" de CS, y en las escaleras quedaba cortada en pedazos con ranuras de 4 a 13 cm sin piso, de lado a lado de la escalera:
* en una escalera de inferno, la pendiente sobre los escalones tenía una ranura de 5 unidades en el medio;
* en cbble, cada pisada terminaba unos cm antes de la rampa del escalón siguiente.

En el juego, ahí el jugador no encuentra piso: se frena o se traba en cada escalón. Función nueva `bspimport.bridge_plane_gaps`: cierra la ranura con una tira que une los dos bordes cuando se cumplen estas condiciones:
* dos pisos tienen bordes enfrentados (hasta 18° de diferencia);
* están a menos de 40 cm uno del otro;
* sus alturas difieren menos de 20 cm;
* no hay ya otro piso en ese lugar.

Un jugador de CS (81 cm de ancho) nunca cae por esas ranuras, así que nunca son a propósito.

Si del otro lado de la ranura el piso está más abajo (hasta 46 cm), se pone una rampa de escalón que baja desde el borde de arriba hasta ese piso. Es el caso de las escaleras de cbble: la pisada terminaba 9 cm antes del escalón y el contraescalón estaba cortado. Si la caída es más alta, es un borde de verdad y queda como está.

Puntos con ranura (barrido de todo el mapa):

| Mapa | Antes | Después |
|---|---|---|
| cbble | 304 | 91 |
| inferno | 309 | 356 |

Lo que queda en inferno está casi todo en una línea de techos (a 458 unidades de altura, donde no se juega), que el barrido ahora cuenta porque del otro lado hay un piso nuevo. Las escaleras que revisé de los dos mapas quedaron sin ninguna ranura.

**2. Rampas de los escalones.** Cada escalón de hasta 46 cm se convierte en una rampa dos veces más larga que alta. Cuando la pisada es más corta que eso, el pie de la rampa quedaba colgando sobre la rampa de abajo y formaba un escalón. Ahora la rampa termina donde termina su pisada (`_tread`), así que la escalera queda como una sola pendiente pareja.

**Botón nuevo** en *Aspecto ▸ Texturas* (sección de CS): **Escaleras: volver a hacer la colisión del piso desde el .bsp** (`rebuild_bsp_floor`). Rehace todo el `.hm` del mapa con estas reglas, en un solo paso de deshacer. Las cajas de colisión quedan como están. Si el mapa tiene rejas o barandas, después hay que apretar otra vez el botón de rejas.

**3. Objetos con triángulos claros y oscuros.** Con la luz de CS, cada triángulo de un objeto (modelos, cajas, piezas de pared que no coinciden con ninguna cara del .bsp) tomaba la luz del piso que tenía debajo de su propio centro. Por eso un objeto salía en parches de triángulos claros y oscuros. Ahora:
* **una pieza de pared o piso** que las caras del .bsp no tapan del todo toma la luz de la cara de al lado, en su propio lugar (`lightmap._beside_faces`);
* **un objeto** (triángulos unidos por sus esquinas) toma una sola luz: la del piso debajo de su centro, como CS ilumina sus modelos (`lightmap.objects_of`).

**No probado en el juego.**

## 122. inferno y cbble: pared invisible en banana, escaleras donde uno se hundía, el canal, tachos y cuadros
Volví a armar **mp_do_inferno_csgo** y **mp_do_cbble_csgo** con estos arreglos. Todos están en la importación de mapas de CS y en el botón **Escaleras: volver a hacer la colisión del piso desde el .bsp** (que ahora también cambia las cajas de colisión que corresponden).

**1. Pared invisible en banana (inferno).** El hull agachado de CS (hull 3, el que usa la colisión desde §91) tenía, por un error del compilador, un hueco vacío debajo del piso de banana. La pared de ese hueco salía 56 cm por encima del piso, de lado a lado de la calle, y además llevaba cajas de colisión detrás: frenaba a los jugadores y a las balas. Una pared real nunca atraviesa un piso por el medio, así que ahora:
* una pared con el mismo piso de los dos lados de su borde de arriba se recorta hasta ese piso (`bspimport.trim_pierced_walls`);
* sus cajas de colisión se rehacen con la pared recortada.

En inferno se recortaron 465 paredes; en cbble, 381.

**2. Escaleras donde uno se hundía (cbble).** Debajo de la rampa de cada escalón quedaba la pisada plana original, unos cm más abajo. Además, debajo de las escaleras que en CS son una entidad sólida (`func_wall`) quedaba el piso de la calle. En el juego el jugador terminaba en esos pisos de abajo: se hundía en la escalera, quedaba caminando adentro y a veces caía bajo el mapa. Ahora (`bspimport.drop_buried_floors`):
* se saca la parte de un piso que tiene otro piso a menos de 85 cm encima (ahí nadie entra: en CS el agachado mide 91 cm);
* debajo de la parte de arriba de una entidad sólida (escalera, caja) se saca el piso del mapa a cualquier profundidad, hasta la base de la entidad. Un puente en el aire no cuenta: el piso queda.

**3. Escalones chicos sin contraescalón.** Cuando el escalón es chico, o pertenece a otro sólido (el primer escalón de una escalera `func_wall`, de 20 cm, o el escalón de 10 cm del canal de inferno), el hull no deja pared debajo del borde. Entonces `step_ramps` no hacía rampa y el jugador se frenaba ahí. Ahora el borde de un piso que está sobre otro piso más bajo (hasta 46 cm), sin pared debajo, lleva una rampa hasta abajo (`bspimport.lip_ramps`): 980 en inferno y 944 en cbble.

**4. Pasos para agacharse.** CS tiene pasos que solo se atraviesan agachado, como el desagüe al final del canal de inferno, cuyo dintel está a 1,3 m del piso. El jugador de Torrente no se agacha: el dintel lo frenaba, y como al canal se entra saltando desde 1,2 m, quedaba encerrado. Las paredes que cuelgan entre la altura de agachado (80 cm) y la de parado (183 cm), con piso de los dos lados, se sacan (`bspimport.drop_hanging_walls`). El jugador pasa parado.

**5. Cerrar trampas.** Botón nuevo en *Buscador de caídas y trampas*: **Cerrar las trampas** (`close_traps`). Recorre el mapa como un jugador desde los puntos de aparición y busca lugares a los que se cae pero de los que no se sale caminando (por ejemplo, el pozo de cbble que en CS se sale por una escalera de mano). En cada borde por donde se cae ahí pone cajas de colisión invisibles. La prueba de caminar (`navgrid`) ahora también ve las caídas por encima de un borde con pared debajo: antes la pared de abajo cortaba el paso y esos lugares no aparecían ni en el *Buscador de caídas y trampas*. Los mapas llevan:
* inferno: 2 trampas cerradas con 62 cajas: el canal (por el borde de la calle y por la entrada del costado) y un hueco debajo de una escalera;
* cbble: 9 trampas cerradas con 186 cajas, entre ellas el pozo de la escalera de mano y las franjas de 40 cm entre la escalera `func_wall` y las paredes (quedan 13 chicas, de 1–2 lugares, sin tocar).

En los dos mapas, desde los puntos de inicio T se sigue llegando caminando a los dos sitios de bomba y a la base CT.

**6. Objetos con caras casi negras (los tachos azules).** CS ilumina un brush chico, como un barril, con uno o dos puntos de luz por cara. Esos puntos muchas veces caen adentro de la pared o del barril de al lado, así que una cara salía casi negra al lado de otra clara. Ahora una cara chica (hasta 48 unidades) toma al menos 0,55 de la luz habitual de las caras que la rodean (`lightmap.lift_small_faces`). La sombra se mantiene y desaparecen los parches negros. En un rincón oscuro, donde todo alrededor está oscuro, la cara sigue oscura.

**7. Cuadros que parpadeaban (cbble).** El estandarte CT está 2 unidades delante de la pared, encima de una chapa de revoque que está a 1 unidad. Las dos se movían a 4 unidades de la pared y quedaban en el mismo plano, así que parpadeaban. Ahora un decal puesto encima de otro queda 2 unidades delante de ese otro (`overlay_shifts(layered=True)`). *Corregir decals* también arregla los mapas hechos antes: encuentra los decals que una versión vieja ya había movido y los lleva al lugar nuevo.

Comprobado con la prueba de caminar del editor, no en el juego:
* banana: no hay pared ni caja por encima del piso en la línea del hueco, y desde T se sube por banana hasta B;
* el canal de inferno: el escalón de 10 cm tiene rampa y no se puede caer adentro;
* la escalera `func_wall` de cbble: no queda ningún piso debajo de las rampas ni debajo de la escalera;
* tachos de A en inferno: la cara más oscura pasó de 36 a 60 (de 255), las claras siguen en 135–140;
* el estandarte CT de cbble quedó a 5 cm de la chapa de atrás (antes, en el mismo plano).

**No probado en el juego.**

## 123. DLL para servidor, lluvia en DM, herramienta Mover, luz de CS en DEBUG, .map de Hammer y barandas de mp_b_loveboats
**1. DLL para servidor (`serverdll/`).** Las DLL de módulo importan el motor como `vtKernel`; el servidor dedicado usa `vtServer`. Cada vez que el editor hace una DLL de modo propia del mapa (lluvia, armas, bombas, banderas, botiquines…), también escribe su copia para servidor en la carpeta **`serverdll`** de la carpeta de exportación, con el mismo nombre (`dllpatch.server_dll`). La copia es el mismo archivo con ese nombre de import cambiado (los dos nombres miden 8 letras, así que nada más se mueve). La DLL del juego y la del mapa no se tocan. *Exportar mapa (zip)* también las copia y las mete en el zip dentro de `serverdll/`. El instalador de zips no instala esa carpeta: va en el servidor, en la carpeta del juego, en lugar de la DLL del cliente.

**2. DLL de servidor de todos los mapas.** *File → DLL de servidor de todos los mapas…* revisa todas las escenas del juego, lista las que usan una DLL de modo propia (no una de las del juego) y pregunta si guardar todas las copias para servidor en `serverdll/`.

**3. File → Reempaquetar VPK.** Ahora también está en el menú *File*.

**4. Lluvia/tormenta en DM.** La DLL de deathmatch (y la de equipos y la de banderas) hace llover en un mapa comparando byte a byte el `map_name` de la escena (por ejemplo `nfos\mp_dm_marb.opt`) con un texto dentro de la DLL. El editor escribía `nfos\<nombre de la escena>.opt`: si el .opt no se llama como la escena, o tiene otras mayúsculas, no llovía. Ahora escribe el `map_name` exacto de la escena (`rain_map_name`). Además, en *Clima* hay un selector **poner el código de lluvia en la DLL de modo de**: la de este mapa, Deathmatch, Deathmatch por equipos, Capturar la bandera o Destruir el objetivo. Cada DLL hace la lluvia a su manera (DO usa la lluvia propia del editor; DM, DMT y banderas usan la de Marbella). Si elegís otro modo, el mapa pasa a jugarse en ese modo.

**5. Herramienta Mover.** El plano de arrastre estaba a la altura del origen del objeto, que muchas veces queda lejos de la malla. Mirando casi horizontal, el rayo cortaba el plano a kilómetros y el objeto salía disparado fuera de la vista. Ahora:
* el plano pasa por el punto agarrado (el centro del gizmo o el punto de la malla bajo el mouse);
* el punto nunca se aleja más de 3 veces la distancia al objeto (`tools.ray_plane_y_capped`).

**6. Luz de CS en DEBUG.** Si el mapa vino de un `.bsp`, `.rmf` o `.map`, la ventana DEBUG tiene la sección **Luz de CS**, igual que en *Texturas*. Muestra de qué archivo se hizo el mapa (se recuerda por mapa) y vuelve a cargar su `.bsp`. La luz está solo en el mapa compilado: para un `.rmf` / `.map` hay que elegir el `.bsp` hecho desde él.

**7. Archivos .map de Hammer / J.A.C.K.** Se pueden importar y crear mapas desde `.map` (formatos Valve 220 y Quake), igual que desde `.rmf` (`vtoy/mapfile.py`).

**8. mp_b_loveboats: barandas de las pasarelas.** Las cajas de colisión de las barandas de las rampas eran una sola caja alta, derecha, del punto más bajo al más alto de la rampa, más 1,1 m. Sobre la parte baja de la rampa quedaba una pared invisible de hasta 1,3 m encima de la baranda: frenaba las balas (el video: los disparos pegan en el aire en la bajada). Como las cajas del juego solo giran sobre el eje vertical, una baranda en pendiente ahora es una fila de cajas cortas de 15 cm (`twinships.rail_boxes`), cada una de la altura de la baranda que se ve (88 cm sobre las tablas) siguiendo la pendiente. Las paredes de colisión del piso (.hm) de las barandas bajaron de 115 a 95 cm. Para mapas hechos antes: botón **Barandas: colisión solo donde se ven** en *Barcos gemelos* (`fix_twin_rails`). En el mapa del usuario: 30 barandas, 30 cajas altas sacadas, 366 cajas nuevas. El zip arreglado cambia solo `nfos/mp_b_loveboats.opt` y `.hm` y agrega `serverdll/mp_CaptureLoveboats.dll`.

**No probado en el juego.**

## 124. Formas nuevas: tubos, caños, half pipe, arcos, cuartos, cúpulas, caracol y más
En *Formas* (antes: caja, cilindro, cono, rampa, escalera, pirámide, pared, disco y por puntos) hay 15 formas nuevas (`vtoy/shapes.py`):

| Forma | Qué es | Colisión |
|---|---|---|
| Tubo | cilindro hueco parado (chimenea, silo, pozo); *espesor de la pared* | una caja fina por cada lado: por adentro queda libre |
| Caño acostado | un túnel a lo largo de su profundidad | caras de piso/pared: por adentro se camina |
| Half pipe | canal en U | caras de piso |
| Quarter pipe | rampa curva: plana adelante, vertical atrás | caras de piso |
| Arco | pared con portal redondo; *ancho de los pilares* | pilares + cajas escalonadas sobre el arco: el portal queda libre |
| Pared con puerta | puerta de 1,2 x 2,2 m en el medio | 3 cajas: la puerta queda libre |
| Cuarto / casilla | 4 paredes, techo y puerta adelante | una caja por pared, el dintel y el techo |
| Cúpula, esfera | media esfera / esfera (elipsoides con ancho, alto y profundidad) | caras de piso (la esfera: caja ajustada) |
| Escalera caracol | una vuelta completa alrededor de una columna; *escalones*, *radio de la columna* | caras de piso |
| Aro / neumático | toro acostado; el alto es su grosor | caras de piso |
| Estrella | prisma con *puntas de la estrella* (5 por defecto) | caja ajustada |
| Pirámide escalonada / podio | bloques cada vez más chicos | caras de piso |
| Puente arqueado | pasarela con arco, las puntas en el piso; *espesor del piso* | caras de piso |
| Techo a dos aguas | cuña triangular | caras de piso |

Las formas huecas sacan sus cajas de `shapes.local_boxes`, giradas solo sobre el eje vertical como las del juego. Al elegir una forma se cargan su tamaño, lados, escalones y espesor por defecto. Las pruebas (`tests/test_batch19.py`) comprueban que cada forma es un sólido cerrado con las normales hacia afuera, que las cajas dejan libres la puerta, el portal y el interior del tubo, y que dentro del caño se camina sobre su piso.

**No probado en el juego.**

## 125. Disparo de prueba, revisión antes de exportar, copias en círculo, imán al mover, piezas compartidas, barandas, selector de texturas, historial de deshacer y radar de DO

**1. Disparo de prueba (herramienta 0).** Es una herramienta nueva (tecla **0**, o *Herramientas del mapa → Colisión → Disparo de prueba*). Hacé clic en la vista, o usá *Disparar al centro de la vista*: el editor tira un rayo y busca tres cosas:
* la superficie que se ve (los triángulos de las mallas, `facepaint.pick`);
* la primera caja de colisión, tomada como el juego la gira, sobre el eje vertical (`state_plus._ray_obbs`), no por su caja envolvente;
* la primera cara del mapa de alturas `.hm` (`ray_hm_faces`).

El resultado puede ser:
* **PARED INVISIBLE** (rojo): una caja o cara `.hm` frena el disparo más de 15 cm antes de lo que se ve, o donde no se ve nada;
* **SIN COLISIÓN** (amarillo): el disparo atraviesa lo que se ve;
* **bien** (verde).

En la vista se dibujan la línea del disparo, los puntos donde pega y la caja que lo frena. Debajo del resultado hay botones para *Editar esta caja* o *Borrar esta caja*. Con esto se hubiera visto enseguida la pared invisible de las barandas de mp_b_loveboats (§123).

**2. Revisión antes de exportar.** *Revisar el mapa* ahora también avisa:
* si los equipos tienen distinta cantidad de puntos de inicio (en DMT, B y DO);
* si un punto de inicio queda **dentro de una caja de colisión** (error: el jugador queda trabado);
* si una pieza de malla tiene más de 65536 vértices (error: el juego no la puede dibujar);
* qué objetos que se ven no tienen (casi) colisión. Esto es solo una sugerencia (gris): en los mapas del juego muchos objetos no tienen colisión a propósito, como techos, paredes lejanas o decoración.

*Exportar mapa* hace esa revisión primero. Si hay errores o avisos, los muestra y ofrece *Exportar igual* o *Revisar de nuevo*.

**3. Copias en círculo.** En *Grupo / imán / copias*: N copias de lo seleccionado alrededor de un centro (el último punto medido, o lo que mira el centro de la vista), repartidas en los grados que elijas. Opcionalmente, cada copia se gira según su lugar (`ring_copy`). La colisión las acompaña.

**4. Imán al mover.** La grilla y el piso ahora actúan **mientras arrastrás** con la herramienta Mover, no solo al soltar. Se agregó la opción **pegarse a los costados de lo que está cerca**: el objeto alinea sus caras con las de los objetos cercanos (de costado, al ras, o apoyado arriba) si están a menos de la distancia elegida (`snap_to_edges`). Deja afuera los objetos enormes, como el piso de todo el mapa.

**5. Piezas.**
* Al ponerlas con un giro, las cajas de colisión mantienen su propio giro más el de la pieza. Antes se perdía: solo se intercambiaban los lados a 90°.
* *Compartir una pieza...* la guarda como archivo `.vtpf`, y *Agregar un archivo de pieza* la suma a tus piezas. El archivo se revisa: solo puede tener datos del editor.
* Al compartir, se muestra el tamaño y qué tiene cada pieza.

**6. Barandas automáticas.** La escalera, la rampa, el puente arqueado y la escalera caracol tienen la opción **con barandas**. Se crean postes cada 1,5 m como máximo y un pasamanos a 90 cm sobre los escalones o la pasarela (`shapes.rail_faces`). La colisión es una fila de cajas cortas, giradas solo sobre el eje vertical, de la altura de la baranda que se ve (`shapes.rail_boxes`), como en §123.

**7. Selector de texturas.** Hay un botón **...** al lado de cada campo de textura: formas, sólidos, relleno, pintar caras, camino, agua, reemplazar textura y mapa en blanco. Abre una ventana con miniaturas, búsqueda y tres listas: las texturas del mapa, todas las del juego o las favoritas (clic derecho agrega o saca una favorita; se guardan en la configuración).

**8. Historial de deshacer.** *Edit → Historial de deshacer...* lista los pasos con su hora. Un clic vuelve a justo después de ese paso. Los pasos deshechos aparecen en gris, y un clic los rehace hasta ahí.

**9. Radar de DO.** El juego no tiene mapa, solo el radar que apunta a la zona donde plantar la bomba. En *Juego → Radar (destruir el objetivo)*:
* se ve a qué zona apunta: la DLL del juego apunta siempre a la primera; una DLL de varias zonas hecha por el editor con "el minimapa apunta a la zona más cercana" apunta a la más cercana que sigue en pie;
* se lista, para cada punto de inicio, la zona y la distancia.

Con *mostrar el radar en la vista* aparecen:
* en la esquina de la vista, un radar como el del juego, que gira con la cámara y apunta a esa zona desde donde estás;
* en el mapa, líneas desde cada punto de inicio hasta su zona.

**No probado en el juego.**

## 126. Novedades en el aviso de versión nueva
Cuando el editor encuentra una versión nueva, el aviso muestra debajo una sección **Novedades** con las notas escritas en la release de GitHub. Por ejemplo, en la 1.0.23:
* Arreglada colisiones
* Agregado nuevos objetos para colocación en mapas nuevos

Cómo funciona:
* Si te salteaste varias versiones, aparecen las notas de todas las más nuevas que la tuya, la más nueva primero, cada una con su número y fecha (`updater.newest` → `changes`).
* Las versiones sin notas no aparecen. Si ninguna tiene notas, no se muestra la sección.
* El Markdown de GitHub se pasa a texto (`updater.plain_notes`):
  * las viñetas `-`, `*`, `+` y las numeradas pasan a `•`;
  * se sacan los `#` de los títulos, `**negrita**`, `` `código` ``, las imágenes, los comentarios HTML y las líneas `---`;
  * los links `[texto](url)` quedan como texto.
* Las notas largas se desplazan dentro de un recuadro.
* La comprobación al iniciar sigue activada por defecto (Settings → *Check for newer versions on start*).

**No probado en el juego.**

## 127. Guardado automático, aislar, corte por altura, líneas de visión, terreno con lomas y video del mapa

**1. Guardado automático y recuperación.**
* Con cambios sin guardar, el editor escribe cada 3 minutos (*Settings → Guardado automático cada…*, 0 = no) una **copia de trabajo** en `autosave/` al lado del programa, en un archivo `.vtas` por escena con la escena, el mapa y el `.hm` que se esté editando. No toca nada del juego ni durante un arrastre.
* Al abrir un mapa cuya copia es más nueva que lo guardado, aparece **Hay trabajo sin guardar**, con tres opciones:
  * *Recuperarlos*: un solo paso de deshacer (`recover_autosave`);
  * *Descartarlos*;
  * *Después*.
* Al guardar escena y mapa, la copia se borra. Si una copia es más vieja que lo guardado, no se ofrece.

**2. Aislar y corte por altura.**
* Ocultar (H) y mostrar todo (Shift+H) ya existían.
* Nuevo **Aislar la selección (I)**: solo se dibuja lo seleccionado (y su grupo). Con I otra vez vuelve todo como estaba. Lo oculto "para siempre" no se mezcla con lo aislado.
* Nuevo **Corte por altura (K)**: no se dibuja nada del mapa por encima de una altura (el shader descarta los fragmentos con `WorldY > uClipY`), para ver el interior de un piso desde arriba. Arriba de la vista aparece una barra con la altura y botones ±1 m; en *Opciones de vista*, "a la altura de mis ojos" y "2,5 m sobre lo que miro".
* Lo que queda entero por encima del corte no se puede seleccionar con el clic.

**3. Líneas de visión entre puntos de inicio (spawn kill).** En *Juego*:
* La *Revisión de puntos de inicio* ya avisaba, de ojos a ojos y entre equipos, si un punto de inicio ve uno del otro equipo. Esta sección es más completa:
  * revisa cada par de puntos de inicio enemigos (en deathmatch, todos contra todos), desde los ojos de uno (1,60 m) hasta el pecho del otro (1,10 m), en los dos sentidos;
  * usa lo mismo que tapa la vista en esa revisión: triángulos del mapa y cajas de colisión (`spawn_sightlines`, `can_see`).
* Lista los pares que se ven, el más cercano primero (en rojo los de menos de 40 m), y cuáles son los más vistos.
* En la vista dibuja líneas rojas (cerca) y amarillas (lejos).
* Las rejas, los vidrios y las cajas de colisión cuentan como paredes; los autos y otros modelos de la escena no tapan.

**4. Terreno con lomas.** Nueva forma *Terreno con lomas* en *Formas* (`shapes.terrain_faces`):
* una grilla (celdas por lado) con N lomas suaves según una disposición (*Otras lomas* cambia la disposición); el alto es la loma más alta;
* *Levantar una loma* / *Cavar un pozo* donde mira la vista, con radio y alto;
* el borde queda plano para unirse con el piso;
* lleva solo colisión de piso: se camina por encima.

**5. Video del mapa.** En *Juego y archivos → Video del mapa*:
* volás a un lugar y tocás *Agregar este punto de cámara*; el recorrido pasa suavemente (Catmull-Rom) por todos los puntos, a velocidad pareja, girando por el lado corto;
* *Reproducirlo en la vista* lo muestra antes;
* *Hacer el video* dibuja cada cuadro (`capture_wh`) y escribe un **GIF** en la carpeta `screenshots`, o un **MP4** si `ffmpeg` está instalado; tamaño de 640×360 a 1920×1080 (no más grande que la ventana) y 15, 24 o 30 cuadros por segundo.

**No probado en el juego.**

## 128. Vistas guardadas, imán al rotar, grilla en la vista, reemplazar en todo el mapa, ficha del mapa y vista previa automática

**1. Vistas guardadas.**
* **Ctrl+Shift+1 … 9** guarda dónde está la cámara (posición y hacia dónde mira); **Ctrl+1 … 9** vuelve ahí.
* Cada mapa tiene sus nueve vistas, guardadas en la configuración.
* En *Aspecto → Vistas guardadas* se ponen nombres, se borran o se guardan otra vez (*View → Vistas guardadas…*).
* Con Ctrl apretado, los números ya no cambian de herramienta.

**2. Imán al rotar.** En *Grupo / imán / copias*: "girar de a" libre, 5°, 15°, 45° o 90°. Mientras arrastrás con Rotar, el giro salta de a ese paso (se guarda en la configuración).

**3. Grilla en la vista.** *View → Grilla en la vista* (también en *Grupo / imán / copias*) dibuja un cuadriculado del tamaño del paso de la grilla del imán (100 cm si está apagada), con una línea más clara cada 10.
* Aparece a la altura de lo que mira el centro de la vista.
* Mientras movés un objeto, aparece debajo de él.

**4. Reemplazar en todo el mapa.** En *Construir*: seleccionás uno de los objetos a reemplazar y tocás *Este se reemplaza*; después seleccionás lo que va en su lugar y tocás *Reemplazar las N copias* (`replace_everywhere`).
* Cuentan como copias:
  * los módulos del mismo tipo y modelo (barriles, autos, botiquines…);
  * los props de la misma malla.
* Cada copia nueva queda en el lugar y con el giro de la vieja.
* Las viejas se van con su colisión, y las nuevas traen la colisión del objeto elegido.
* Es un solo paso de deshacer.

**5. Ficha del mapa en el zip.** *Exportar mapa* tiene *agregar una ficha (LEEME) e imágenes*, con autor (se recuerda), versión y notas. El zip lleva:
* `LEEME_<mapa>.txt`, en español, con nombre, autor, versión, fecha, modo de juego, puntos de inicio por equipo, tamaño, DLL de modo propias, notas y cómo instalarlo (con el editor, a mano y en el servidor);
* `vista_previa_<mapa>.png`, la imagen del menú;
* `captura_<mapa>.png`, la última captura del mapa con F12.

El instalador de zips no toca esos archivos.

**6. Vista previa automática.** Al guardar un mapa que todavía no tiene imagen para el menú del juego (`texs/<mapa>-tbn.tex`), el editor la hace solo, encuadrando el área de juego como *Capturar automático*, y lo avisa. Se cambia cuando quieras en *Vista previa del mapa*, y se apaga en *Settings → Hacer la vista previa del mapa al guardarlo por primera vez*.

**7. Pruebas.** La copia del juego de las pruebas (`make_game_copy`) ahora tiene su propia carpeta `texs`, con enlaces a las texturas compartidas. Las texturas nuevas que escribe el editor (luz de CS, vistas previas…) quedan en la copia y no se acumulan en los datos compartidos. Antes se acumulaban, y después de muchas corridas la luz de CS no encontraba un nombre libre (`mp_dm_almacen_lm0_199`). Se borraron esas texturas sobrantes de los datos de prueba.

**No probado en el juego.**

## 129. Huecos en paredes y pisos, mover la textura de una cara, vistas ortográficas, imán a vértices, notas, mapas recientes y tamaño de letra

**1. Huecos en paredes y pisos.** En *Construir → Huecos en paredes y pisos* (`vtoy/holecut.py`, `cut_hole`).
* Mirás una pared o un piso del mapa y tocás *Marcar el lugar donde mira la vista*. Un contorno amarillo muestra el hueco; en naranja, su profundidad o el grosor de la pared.
* Tipos con medidas listas: puerta, ventana, hueco redondeado, bache, pozo, escotilla y nicho.
* Formas: rectángulo o redondo, con ancho, alto/largo, giro y **borde irregular** (roto, con otra disposición si no te gusta).
* **Atraviesa** (puerta, ventana, escotilla): el editor mide el grosor de la pared o del piso (lo primero que encuentra detrás, hasta 1,2 m), corta los dos lados y forra el hueco con sus costados. Si detrás no hay nada, avisa que el hueco da al vacío.
* **Tiene fondo** (bache, pozo, nicho): corta la superficie y arma los costados y el fondo a la profundidad elegida.
* En paredes, *su parte de abajo sobre el piso* apoya la puerta en el piso que hay debajo.
* Se corta:
  * los triángulos de todas las mallas propias del mapa, en todos sus niveles de detalle, con la textura sin moverse;
  * las caras del `.hm`: se puede pasar por la puerta y caer en el pozo, y el fondo es piso;
  * las cajas de colisión: se parten alrededor del hueco, y el pozo lleva una caja debajo del fondo.
* Los props (copias de una malla) no se cortan.
* Los costados usan la textura de la pared o del piso, u otra que elijas. Se deshace con un solo Ctrl+Z.

**2. Mover / girar la textura.** Al final de *Pintar caras*, sobre la cara que mira el centro de la vista (un triángulo, el área plana o todo el material, según *qué pintar*):
* mover a los costados y arriba/abajo, con el paso que elijas;
* girar 90°, espejar, más grande, más chica;
* **una vez sobre la cara (ajustar)**: la textura entra justa, por ejemplo un cartel o una puerta;
* **alinearla con las caras de al lado**: la proyecta según las coordenadas del mapa cada N cm, así una pared larga no queda cortada (`texture_faces`).

**3. Vistas ortográficas.** **F6** desde arriba, **F7** de frente, **F8** de costado, **F5** vuelve a la perspectiva. También están en *View*.
* Sin perspectiva, mirando lo que miraba la vista.
* La rueda hace zoom, el botón derecho mueve, WASD desplaza.
* Abajo se ve cuántos metros de ancho tiene la pantalla.
* No hay niebla ni cielo, y la selección con clic funciona igual.

**4. Imán a vértices.** Mientras arrastrás con Mover, **mantené V**: la esquina más cercana del objeto se pega a la esquina de otro objeto cercano (a menos de 40 cm; `snap_to_vertex`).

**5. Notas en el mapa.** En *Revisar → Notas en el mapa*:
* escribís la nota y la agregás donde mira la vista;
* se ve en la vista con un cartel amarillo;
* en la lista se marca como hecha, se borra o tiene *Ir a*;
* se guarda solo en el editor, nunca en el juego.

**6. Mapas recientes.** *File → Mapas recientes* tiene los últimos 10. Si hay cambios sin guardar, pregunta si guardar antes de abrir otro.

**7. Tamaño de las letras.** *Settings → Tamaño de las letras del editor*, de 0,75 a 2.

**No probado en el juego.**

## 130. Mapas del menú del juego (scenes.txt) y revisar todos los mapas

**1. scenes.txt.** El menú del juego muestra los mapas de `scenes.txt`, que está suelto en la carpeta de Torrente Online (al lado de `demo.vpk`). Cada línea es `MODO NOMBRE ESCENA`, por ejemplo `DESTROY D_ALMACEN MP_DO_ALMACEN`. Hasta ahora el editor no lo tocaba y había que agregar los mapas nuevos a mano. Ahora (`state_plus5.py`):
* **Juego y archivos → Mapas del menú del juego** (también en *File*) muestra la lista con buscador, en orden:
  * cada mapa con su modo (DM, DMTEAM, CAPTURE, DESTROY), nombre y escena, editables;
  * botones para subir, bajar o borrar;
  * las líneas vacías que separan grupos se ven como `------` y quedan donde están.
* *Agregar este mapa* pone el mapa abierto después de los otros de su modo. El nombre sale de la escena: `MP_DO_X` da `D_X`, `MP_DMT_X` da `DMT_X`, `MP_B_X` da `C_X` y `MP_DM_X` da `DM_X`.
* *Revisar* avisa:
  * líneas cuya escena no existe (el menú muestra un mapa que no abre);
  * escenas repetidas;
  * un modo que no es el de la escena (solo para las cuatro DLL estándar: los mapas del juego usan DLL propias, como `mp_deathMatchChalet.dll`);
  * las escenas `mp_` del juego que no están en la lista, cada una con *Agregar*.
* *Guardar scenes.txt* conserva los saltos de línea del archivo (CRLF), deja el anterior como `scenes.txt.bak` y, la primera vez, el original como `scenes.txt.orig`.
* **Al instalar un zip**, si sus escenas no están en `scenes.txt`, pregunta si agregarlas.
* La **revisión del mapa** avisa si el mapa abierto no está en `scenes.txt`, y por lo tanto no aparece en el menú. Así también se avisa al exportar.

**2. Revisar todos los mapas.** En *Revisar → Revisar todos los mapas*:
* corre la revisión del mapa de todas las escenas, una tras otra, en segundo plano y en un editor aparte (el mapa abierto no se toca), con barra de progreso y *Detener*;
* después muestra cuántos errores y avisos tiene cada mapa, cuáles son, si falta en el menú, y *Abrir* (`check_all_maps`).

**No probado en el juego.**

## 131. Las viñetas de Novedades salían como "?"
La letra del editor solo tiene los caracteres Latin-1: letras con tilde y ñ, sí; la viñeta `•` (U+2022), no. Por eso las notas de las versiones nuevas mostraban `?` en lugar de la viñeta.

Ahora `updater.plain_notes` pasa las viñetas de las notas a un guion `- `. Además, `latin1_text` adapta lo que esa letra no puede dibujar:
* viñetas y rayas (`•`, `◦`, `–`, `—`) a `-`;
* comillas tipográficas a comillas rectas;
* `…` a `...`;
* `→` a `->`;
* los emoji se omiten.

Lo mismo se aplica al nombre de la versión que muestra el aviso. Ningún otro texto del editor ni de las traducciones usa caracteres fuera de Latin-1 (revisado).

**No probado en el juego.**

## 132. Huecos donde el jugador cae y muere, más formas de huecos, moverlos en X / Z, texturas de huecos, mira y caras traseras

**1. Huecos del suelo donde el jugador cae** (*Construir*, `floorholes.py`, `state_plus6.py`). En mp_dm_callejon las zanjas y las alcantarillas abiertas de la calle se ven, pero la colisión del suelo (`.hm`) las sigue tapando: el jugador camina por encima. La herramienta:
* *Buscar los huecos que tapa la colisión del suelo* mira el mapa desde arriba, en una grilla de 10 cm:
  * compara lo que se ve (mallas y props en su lugar) con el suelo de colisión por capas (un piso sobre otro, un techo sobre la calle);
  * un hueco es un lugar donde lo que se ve está más de 40 cm por debajo del suelo de colisión y nada lo tapa hasta 1,2 m por encima (un auto, una tabla);
  * tiene que estar rodeado de suelo visible (no el borde del mapa), y medir entre 0,25 y 2500 m².
* La lista muestra cada hueco con su área, la altura del suelo y del fondo (o *el vacío*), *ir* y una casilla. Vienen marcados los que están a la altura de la calle. En la vista, los contornos amarillos son los marcados.
* *Que los jugadores caigan en los huecos marcados*:
  * quita de la colisión del suelo el contorno del hueco, en ese suelo y en todos los de abajo;
  * parte las cajas de colisión que lo atraviesan;
  * pone 60 m más abajo un suelo al que nadie sobrevive al caer (el juego solo deja caer si hay algún suelo debajo; es lo mismo que con las piletas, `bspimport.KILL_DROP`).
* Los suelos mortales no cuentan como suelo en búsquedas posteriores.

**mp_dm_callejon 1.02:** se encontraron 31 huecos tapados. Se abrieron los 29 de la calle:
* las 5 zanjas (`roturacarretera.tex`);
* 13 alcantarillas abiertas (`pared_puerto.tex`);
* 11 pozos de 1,5 m con escalera (`contenedor y senales.tex`, `Flagoneta_int.tex`).

Se cortaron 80 caras del suelo y se partieron 97 cajas (las paredes y la escalera de los pozos), que quedaron en 42. No se abrieron los otros 2, que están en lo alto (a 4,5 m y a 7,5 m) y no son de la calle. La escena, las texturas y las DLL quedan iguales; solo cambian `mp_dm_callejon.hm` y `.opt`. Se comprobó que en el centro de cada hueco el suelo de debajo es el mortal y que al lado sigue la calle. Al caer, el jugador atraviesa el fondo que se ve en las zanjas y los pozos.

**2. Herramienta de huecos:**
* **Formas nuevas:** arco (lados rectos y arriba redondo: puertas y ventanas en arco), medio círculo, octógono, hexágono, triángulo y rombo (`holecut.SHAPES`).
* **Tipos nuevos:** puerta en arco, ventana en arco, ventana redonda, ventana octogonal, hornacina en arco, alcantarilla abierta y zanja.
* **Modo nuevo, *el jugador cae y muere*:** solo en suelos. Corta el piso, reviste el pozo hasta la profundidad elegida, quita la colisión del suelo y las cajas de abajo, y pone el suelo mortal 60 m abajo.
* **Moverlo desde el punto marcado:** en X / Z (en una pared: de costado / arriba), con campos y botones de ±10 cm.
* **Imán a una grilla:** pone el centro del hueco en una grilla de N cm, para alinear ventanas de una fachada o alcantarillas de una calle (`holecut.move_on_surface`). Se muestra el centro resultante.
* **Arreglo:** al partir cajas, una caja girada respecto del hueco se cortaba aunque solo la tocara el rectángulo que encierra al hueco (en callejon, postes y bordillos al lado de las zanjas). Ahora se recorta con el contorno real del hueco.

**3. Texturas de huecos.** Debajo de *textura de sus costados* aparecen botones con texturas:
* primero las de los huecos de este mapa (las que recubren paredes y fondo de lo que encontró la búsqueda, en verde);
* después las de otros mapas.

Se guardan en la configuración (`hole_textures`, las 24 últimas) junto con una copia del `.tex` en `vtoy_hole_textures/`. Si otro mapa usa una que el juego no tiene, la copia se pone en `texs/` al cortar. Las texturas que se le ponen a un hueco también se guardan.

**4. Mira** (*View → Crosshair*):
* un punto, una cruz, un círculo o cruz y círculo en el centro de la vista, que es donde mira la cámara y donde caen *Marcar el punto*, las notas, etc.;
* al lado, la distancia, la textura y las coordenadas de lo que apunta (se puede apagar).

**5. Ocultar caras traseras** ahora viene apagado. La primera vez que se abre esta versión se apaga aunque estuviera guardado encendido; después se recuerda lo que elijas. También está en el menú *View*.

**No probado en el juego.**

## 133. Fondo negro en los huecos y la caída que mata

**1. Fondo negro.** En las alcantarillas y en dos zanjas de mp_dm_callejon no había fondo, y por el hueco se veía el cielo del mapa. Ahora, al abrir los huecos (*Huecos del suelo donde el jugador cae*, casilla *fondo negro*, marcada por defecto), cada hueco recibe un piso negro, solo visible y sin colisión, para que el jugador lo atraviese al caer:
* si el hueco tiene fondo, el piso va 2 cm por encima de ese fondo, para taparlo;
* si no tiene fondo, va 3 cm por debajo de sus paredes;
* si tampoco tiene paredes, va 3 m abajo.

El piso es 30 cm más ancho que el contorno encontrado, para que no quede una rendija en los bordes (`floorholes.bottom_faces`). La textura `hueco_negro.tex` (16×16, negra) se crea en `texs/` si no está, y sale en el zip del mapa. El modo *el jugador cae y muere* de la herramienta de huecos también le pone el fondo negro al final del pozo.

**mp_dm_callejon 1.03:** los mismos 29 huecos de la calle que en la 1.02, ahora con fondo negro:
* 5 zanjas: a 3,5 y 7 m;
* 11 pozos con escalera: a 1,44 m;
* 13 alcantarillas: a 1,62 m.

Mirando hacia abajo en una grilla de 5 cm sobre todos los huecos, antes se veía el vacío en 15.564 puntos y ahora en ninguno.

**2. La caída mata.** Se leyó en `mp_player.dll` cómo calcula el juego el daño por caída (función que llama a `CTorrente::FallDeath`). Al tocar el suelo, si la caída fue de más de 550 unidades (5,5 m), resta `(caída − 550) × 0,2` de vida, y con menos de 1 de vida llama a `FallDeath`. La caída hasta el suelo mortal es de 60 m más la profundidad del hueco, o sea un daño de unos 1090: mata siempre (con 100 de vida alcanza con caer unos 10,5 m). El suelo mortal es el único lugar donde se puede caer dentro de un hueco: no quedan colisiones de suelo ni cajas en el camino.

**No probado en el juego.**

## 134. Suelos mortales a 11 m, lugares donde CS mata, y mp_dmt_rio

**1. Suelos mortales a 11 m** (antes a 60 m). El daño de caída sale de `mp_player.dll`:
* al tocar el suelo, si la caída fue de más de 5,5 m resta `(caída − 5,5 m) × 0,2` de vida;
* la vida es de 100 como máximo: el botiquín la corta en 100 (`mp_salud.dll`);
* entonces desde 10,5 m nadie sobrevive.

`bspimport.KILL_DROP` pasa a 1100 cm (11 m, con 10 de daño de margen). Afecta a las piletas-hueco, a *Huecos del suelo donde el jugador cae* y al modo *el jugador cae y muere*. La caída dura menos y se reaparece antes.

**Botón *Suelos mortales a 11 m*** (en *Huecos del suelo donde el jugador cae*, `set_deadly_depth`): acerca los suelos mortales de los mapas hechos antes. Para reconocerlos (`floorholes.deadly_faces`), un suelo mortal tiene que:
* ser un rectángulo plano de al menos 1 m;
* no tener nada visible encima (mirando desde arriba);
* no tener ningún suelo entre él y el hueco;
* estar a 60 m (o 11 m) del suelo que lo rodea, que es desde donde se cae.

Los suelos invisibles comunes (rampas de escalones, tiras de 3 cm) no cuentan. Para mover el suelo mortal se toma como referencia el suelo del borde del hueco: en las piletas, el borde de baldosas.

**2. Lugares donde CS mata.** Al importar un `.bsp`, cada `trigger_hurt` de 100 de daño o más (el pozo o el barranco donde en CS uno muere al caer) se trata como un hueco. Se sacan los suelos que hay adentro y se pone un suelo mortal 11 m debajo de su parte de arriba (`bspimport.deadly_volumes`, `bsp_deadly_zones`).

**Arreglos al abrir huecos:**
* **Laderas:** de un piso inclinado solo se saca la parte que queda dentro del hueco y por debajo de su borde (`floorholes.open_faces`). Antes se sacaba entero dentro del contorno, aunque subiera por la ladera.
* **Cajas:** una caja que atraviesa un hueco conserva las partes que quedan por encima y por debajo de él (`holecut.split_boxes`). Antes perdía toda la columna dentro del contorno, y una pared alta que bajaba hasta el hueco quedaba abierta de arriba abajo.

**3. mp_dmt_rio** (cs_rio de CS 1.6, de Mataleone y Crocodilo). Se hizo con *Crear desde .bsp* desde `mp_dmt_madrid` (cielo, sol y configuración), en deathmatch por equipos.

*Puntos de inicio:* 16 por equipo. CS trae 10 CT y 10 T y se agregaron 6 al lado de cada base (CT → equipo 0, T → equipo 1).

*Texturas:* 161 en total:
* 88 vienen dentro del `.bsp`;
* 65 salen de `halflife.wad` y `cstrike.wad`;
* las 8 de `cs_bdog.wad`, que no está, se dibujan con parecidas de otros `.wad` de CS:

| Original | Se usa |
|---|---|
| `Brick05-10/11/12` | `cxbrickh` (ladrillo rojo, chateau.wad) |
| `Ceiling01` | `fifties_ceil01` (halflife.wad) |
| `CrateTop01` | `djcratetop` (cs_cbble.wad) |
| `GravelGrass04`, `Ivy01`, `Ivy01a` | `cstlgrass` (cs_cbble.wad) |

*Luz:* la de CS (lightmaps), en las 295 mallas.

*Colisión:*
* 5.449 cajas;
* 27.638 caras de piso y pared, con las escaleras convertidas en rampas;
* 178 paredes de rejas y barandas recortadas a los barrotes;
* 1 trampa cerrada con 25 cajas;
* las 2 zonas donde CS mata (los barrancos de los bordes norte y sur) tienen el suelo mortal a 11 m.

*Comprobado en el editor:*
* ningún punto de inicio ni botiquín queda sobre un suelo mortal;
* cada equipo llega caminando a la base del otro (mediana 58–66 m). Dos inicios T en un techo alto no se alcanzan desde la base CT: se baja de ahí, no se sube;
* en las zonas donde CS mata no se perdió ningún piso que estuviera por encima de su borde;
* la revisión del mapa no encontró problemas.

**Mapas rehechos con 11 m:** mp_dm_callejon 1.04, mp_dm_pool_day y mp_dmt_pool_day (en estos dos solo cambia el `.hm`).

**No probado en el juego.**

## 135. "HTTP Error 403: rate limit exceeded" al buscar versiones nuevas

La API de GitHub responde 60 consultas por hora por conexión, sin cuenta. El límite se cuenta por dirección IP, y la comparten todos los que salen a Internet por la misma: una conexión compartida o de celular, o un proveedor con CGNAT. Por eso puede aparecer el error aunque el editor solo consulte una vez al abrirse.

Ahora, cuando la API rechaza la consulta, el editor usa dos fuentes que no tienen ese límite (`updater.releases_from_feed`, `updater.assets_of`):
* **el feed de versiones** (`github.com/Lahrenheit/VToyEditorPlus/releases.atom`), que trae la versión, la fecha, la página y las notas. Las notas vienen en HTML: las listas se pasan a "- " y las entidades se decodifican;
* **la página de archivos de la versión** (`releases/expanded_assets/<tag>`), de la que sale el `.zip` / `.7z` para *Descargar e instalar*. Si no hay ninguno, se usa el zip del código (`archive/refs/tags/<tag>.zip`).

Si también falla lo otro (sin conexión), el aviso dice *GitHub limita las consultas desde esta conexión (60 por hora) - probá de nuevo después de las HH:MM*, con la hora a la que GitHub vuelve a aceptar consultas (`X-RateLimit-Reset`), en vez del error en inglés.

**No probado en el juego.**

## 136. El aviso mostraba "v10.11.26", una pre-release ya borrada

Cuando GitHub limita las consultas, el editor lee el feed de versiones (§135). Pero el feed lista **todas las etiquetas** del repositorio: también las que no tienen versión publicada, o cuya versión se borró, como la etiqueta `v10.11.26`, que sigue existiendo. Además, el feed no indica cuáles son pre-releases. Por eso el aviso mostró "v10.11.26", con el mensaje del commit (*Update README.md*) como notas.

Ahora (`updater.newest`):
* **Números de versión:** se descartan las etiquetas que no pueden ser una versión de este programa. El primer número puede ser como mucho uno más que el actual: de v1.0.35 se acepta v2.x, pero no v10.11.26 (`updater.plausible`). Esto vale también cuando responde la API.
* **Versiones leídas del feed:** cada una se busca en su página (`updater.feed_release_ok`). Se deja afuera si no tiene página de versión (404: la etiqueta no tiene versión o se borró) o si su página tiene la marca *Pre-release*. Solo después se elige la más nueva, y se arma *What's new* con las que quedan.

**No probado en el juego.**

## 137. Minimapa en el radar del modo DO (como CS:GO / CS2)

El radar de DO (`mp_Radar.dll`) solo muestra un círculo, una flecha hacia el objetivo y dos puntos. Ahora puede mostrar **el mapa visto desde arriba**, redondo y girando con el jugador: lo que tiene adelante queda arriba.

*Juego > Minimapa en el radar (DO)* (`state.make_minimap`, `vtoy/minimap.py`):
* **La imagen** (`texs/<mapa>-radar.tex`, hasta 1024 px): el suelo al que se llega caminando desde los puntos de inicio (grilla de navegación más hasta 4 pisos del `.hm`), más claro cuanto más alto; bordes marcados; las zonas de bomba en naranja con su letra **A / B**. Lo que no se pisa queda oscuro.
* **La DLL del radar** (`mp_Radar_<mapa>.dll`, una copia; el original no se toca): una sección nueva (`.vtmm`, código en `vtoy/minimap_code.py`, armado con `tools/build_minimap_asm.py`) engancha `Run` y el destructor del radar por su tabla virtual. Cada cuadro arma el disco con 15 franjas horizontales giradas alrededor del centro, cada una con su parte de la imagen; un aro (`vtoy_radar_aro.tex`) tapa las esquinas y la flecha del juego, en el centro, marca al jugador. Los dos puntos de los objetivos se ubican con la misma cuenta que el mapa, y la flecha hacia el objetivo pasa al borde del disco. Si el juego oculta el radar, el minimapa también se oculta.
* **La DLL de modo**: una copia `<dll>_<mapa>.dll` que carga `mp_Radar_<mapa>.dll` en vez de `mp_Radar.dll` (el nombre nuevo va en una sección `.vtrn`). Rehacer la DLL de DO (bombas, armas, lluvia) conserva el minimapa.
* **Opciones:** metros del centro al borde (30 por defecto); *gira para el otro lado*, *dado vuelta* y *espejado* por si en el juego se ve mal; *Quitar el minimapa*; *Imagen del minimapa (PNG)*.
* **Exportar el mapa:** el zip lleva la imagen, el aro y las dos DLL (también en `serverdll`). El servidor y todos los jugadores necesitan las dos DLL en la carpeta del juego.

Verificado emulando el código del radar (unicorn): las franjas, el giro, los puntos y la flecha, a 1920×1080. Tests en `tests/test_batch26.py`.

**Mapa de prueba:** mp_do_dust2 con minimapa.

**No probado en el juego.**

## 138. Instalar una versión nueva de un mapa reemplaza la anterior

*Instalar mapa desde zip* no reemplazaba ningún archivo que ya existiera: si era distinto, lo salteaba y lo avisaba. Por eso, al instalar mp_do_dust2 con minimapa encima de una versión anterior, quedó la escena vieja, que sigue cargando la DLL de modo y el radar de antes. El minimapa no aparecía.

Ahora (`state.install_map_zip`), un archivo distinto **se reemplaza** si es del mismo mapa:
* lo escribió una instalación anterior de ese mapa (`vtoy_installed/<mapa>.json`), o
* lleva el nombre del mapa: la escena, el `.opt`, el `.hm`, las texturas `<mapa>_lm*` / `<mapa>-radar`, las copias de DLL `*_<mapa>.dll`.

El archivo viejo queda como `<archivo>.vtoybak`. Los archivos de los mapas del juego (`gamemode.STOCK_SCENES`, las 84 escenas de Torrente Online) y cualquier otro archivo distinto **nunca** se reemplazan, como antes. El aviso dice cuántos se reemplazaron. *Uninstall* sigue borrando lo que se instaló, también lo de instalaciones anteriores del mismo mapa.

**No probado en el juego.**

## 139. Exportar el mapa: un clic, siempre un .zip en la carpeta export

*File > Export this map as .zip* (y *Instalar / compartir mapas > Export this map as .zip*):
* **Un solo clic.** Antes, el primer *Export* solo revisaba el mapa; si había algún aviso (un mapa con DLL propia, de lluvia o de minimapa, siempre tiene uno) no exportaba y había que apretar *Export* otra vez. Ahora revisa y exporta en el mismo clic; solo un **error** pide *Export anyway*.
* **Siempre un .zip** (`state.export_zip_path`): si se borra el nombre, va `export/<mapa>.zip`; un nombre suelto va a la carpeta export; una carpeta recibe `<mapa>.zip`; si falta `.zip` se agrega.
* La ventana muestra **dónde se guarda** antes de exportar y, al terminar, *Exportado: <ruta>* con **Abrir la carpeta export**. Ya no se cierra al hacer clic afuera.

**No probado en el juego.**

## 140. Decals (glows): el nombre va sin .tex — en el juego ya no salen como un cuadrado blanco

Un decal (los brillos de las luces, la luna) guarda el **nombre de su textura sin `.tex`**: los mapas del juego usan `glow10`, `glowmalibu3`, `glow`... y el juego le agrega `.tex` al cargarlo. Si el decal se llamaba `glow4.tex`, el juego buscaba `glow4.tex.tex`, no la encontraba y dibujaba **un cuadrado blanco** (en el editor se veía bien, porque el editor encuentra la textura con o sin `.tex`).

* **Al guardar el mapa** (`state.save_map`, `opt.fix_decal_names`), todo decal se escribe sin `.tex` (ni carpeta): los mapas que ya lo tenían mal se arreglan con solo guardarlos. El registro dice cuántos se corrigieron.
* **Al escribir la textura** de un decal, o al agregar uno nuevo, se quita el `.tex` (`opt.decal_name`); el campo lo explica al pasar el mouse. Un decal nuevo empieza con `glow`, el brillo del juego.
* **Revisar el mapa** avisa de un decal con `.tex` en el nombre o cuya textura no existe (los dos casos salen como un cuadrado blanco en el juego).

**No probado en el juego.**

## 141. Ctrl+Z ya no toca la niebla, el cielo ni la cámara

Deshacer (por ejemplo, un borrado) volvía a poner la niebla, el cielo y los planos de cámara de antes, aunque se hubieran cambiado después. Peor: al cargar otro mapa, Ctrl+Z traía la niebla y la cámara del mapa anterior.

* Un paso de deshacer guarda el mapa y los módulos; la niebla / cielo / cámara solo vuelven si **ese** paso los cambió (`push_undo(env=True)`: niebla, cámara, cielo, *storm sky*, cielo PNG, distancia de vista, clima).
* Cargar un mapa **vacía el historial** de deshacer.
* Copiar la niebla, el cielo y la cámara del mapa anterior es ahora un comando propio: *Edit > Copy fog / sky / camera from the previous map*, **Ctrl+Shift+L** (tecla libre).

## 142. Calidad de imagen: antialiasing, filtro anisotrópico, capturas en alta calidad

Se analizó pasar el editor a DirectX: se queda en **OpenGL** (imgui_bundle, PyOpenGL y el renderer funcionan igual en todas las PC; DirectX obligaría a reescribir el renderer sin ganar velocidad). En cambio, *Settings > Image quality*:
* **Antialiasing** MSAA x2 / x4 / x8 (4 por defecto; se aplica al volver a abrir el editor; si la placa no lo tiene, abre sin él).
* **Filtro anisotrópico** hasta x16 (16 por defecto), al instante.
* **Captura en alta calidad** (Shift+F12): se dibuja 2–4 veces más grande sin las marcas del editor y se achica (LANCZOS).

## 143. Menú Atajos: todos los atajos, y se pueden cambiar

* Menú **Shortcuts**: la lista de todos los atajos (`app/keymap.py`), con las teclas fijas aparte. Clic en una tecla y se aprieta la nueva; avisa si ya la usa otro comando (o el buscador Ctrl+P). *All back to the default keys*.
* Se guardan en `vtoy_editor.json` (`keymap`). Los menús muestran la tecla elegida.
* Nuevos: **Ctrl+S** guardar, **Ctrl+Shift+H** ocultar todo, **Ctrl+← / Ctrl+→** girar el punto de inicio (u objeto) seleccionado, **Shift+F12** captura HQ.

## 144. Alias, ocultar todo, puntos de inicio derechos

* **Alias** para mallas, props, luces, decals y módulos (*DEBUG > Selection*, campo *alias*): solo del editor, se guardan por mapa en la configuración. Salen en las listas; *View > Find by alias*.
* **Hide all / Show all** al lado de *Lock all / Unlock all* (mallas, props, módulos, luces, decals).
* **Girar a izquierda / derecha** el punto de inicio seleccionado; *Straighten all start points* los deja en múltiplos del paso (sin diagonales).
* Seleccionar una malla en la vista la marca y la muestra en la lista *Map Mesh* de DEBUG.

## 145. Texturas: PNG ↔ tex, carpetas enteras, conversor, repetición, imagen en una pared

Menú **Textures** y la ventana *Scene Textures*:
* Reemplazar una textura por un PNG / exportarla como PNG.
* **Exportar todas** las texturas del mapa como PNG; **importar una carpeta** de imágenes que reemplazan las texturas del mismo nombre (HD), en un solo paso de deshacer.
* **Conversor** tex / dds / png / jpg / bmp / tga (DXT1 / DXT5 / auto, mipmaps, potencia de dos).
* **Repetición** de una textura: cada 32 … 1024 cm, x2, /2.
* **Imagen en una pared** (grafiti, póster): PNG con transparencia, JPG, DDS o .tex, apoyada en la pared que se mira.

## 146. Objetos: decoraciones de temporada, modelos .mdl, mallas convertidas en modelo

Menú **Objects**:
* **Decoraciones** con su `.nfo` y texturas propias en `nfos/Objetos_vtoy` (`vtoy/seasonal.py`, `vtoy/nfobuild.py`): calabaza, calabaza tallada, pila de calabazas, árbol de Navidad, campana, guirnalda, **regalo rojo** (lunares celestes, moño verde), **regalo amarillo** (lunares blancos, moño celeste), pila de regalos, muñeco de nieve. Con caja de colisión opcional.
* **Modelos de Half-Life / CS 1.6** (`.mdl`) → `.nfo` + texturas, eligiendo el módulo.
* **Una malla del mapa → modelo `.nfo`** (*DEBUG > Selection*): la colisión del mapa queda como estaba; el modelo aparece en el visor de NFO.
* *Place…* de la ventana de modelos pregunta primero el **tipo de módulo** (rendernfo, animatedrendernfo, mp_cosa, mp_door, mp_ccar…), cada uno con lo que hace.
* Las mallas colocadas (escaleras, rampas…) se mueven, giran y escalan después y el `.hm` las sigue (verificado guardando y volviendo a abrir). Los números de giro / escala vuelven a 0 al reabrir: la transformación queda aplicada a la malla.

## 147. Instalar un zip: scenes.txt, carpeta del servidor, DLL en su lugar

* **scenes.txt**: al instalar, el mapa se agrega solo según su modo (*Settings*, se puede apagar). Exportar un mapa guarda su línea (`scenes_txt_line.txt` y el manifiesto).
* **Carpeta del servidor** (*Settings*): las DLL de servidor del zip van a `comun/bin/release` del servidor (si no está elegida, se pregunta). Las del cliente van a `comun/bin/release` del juego (*Game DLL folder*). Lo que se pisa queda como `.vtoybak`.
* **Exportar** con barra de progreso en %.
* **Escenas**: filtro DO / DM / DMT / B / CA con el total y los filtrados; cada escena puede elegir su `.opt` y su `.hm`; *Look for .opt / .hm that no scene uses* (nunca los del juego ni los de la escena abierta; se mueven a `vtoy_deleted/`).
* El lector de `.7z` (`tools/sevenzip_min.py`) ahora entiende el filtro x86 (BCJ) para abrir `comun.7z`.

## 148. Modo CA - Carrera Armada

`gamemode.MODES["CA"]`: `mp_CarreraArmada.dll` (con `mp_CArmas.dll`), escenas `mp_ca_*`, línea de `scenes.txt` como DM con nombre `CA_…` (Main.dll solo conoce DM / DMTEAM / CAPTURE / DESTROY). Mínimo 8 puntos de inicio.

## 149. Clima: cantidad de lluvia y nieve

* **Cantidad** de lluvia: 10–100 % de las 3000 gotas del juego (es el máximo: los arreglos del juego son de ese tamaño).
* **Nieve**: misma dinámica que la lluvia pero lenta, con la textura `texs/vtoy_copo.tex`, sin sonido de lluvia, sin truenos ni relámpagos. Va en el zip del mapa.
* El código nuevo de la DLL (`tools/asm/shower.inc`) se probó compilado y emulado (`wharness.c`).

## 150. Decals: dónde los dibuja el juego, y hasta qué distancia

* Algunos mapas del juego listan sus decals en los sectores (museo: 362) y otros en ninguno (loveboat, ruinas, laberinto). No hay un límite chico de decals.
* **Un decal movido** que estaba listado en sectores lejanos pasa a los sectores donde está ahora (`crop.resector_decals`, al guardar el mapa). Los que no están en ningún sector quedan igual.
* La distancia: el juego dibuja un decal mientras está dentro del **plano lejano de la cámara** (no hay distancia por decal en el `.opt`). La sección Decals lo muestra y tiene *Decals seen from the whole map*.

## 151. Armas en el piso (mp_cetme y las demás)

*Objects > Weapons on the floor*: `mp_Cetme`, `mp_rifle`, `mp_uzi`, `mp_escopeta`, `mp_pistola`, `mp_metralleta`, `mp_bazoka`, `mp_LanzaGranadas`, `mp_lanzaLLamas`, `mp_pistolaBengalas`, con la munición que dan (*DEBUG > Selection*).
* Las DLL de armas de `comun/bin/release` (CFireArm) leen los mismos datos que las armas de *Torrente, el juego*: `[modelo][matriz][str][str][u32 0][u32 munición]` (`modules.WEAPONS`). El modelo es el del juego (`nfos/cetme.NFO`…).
* Ningún mapa Online tiene armas en el piso: **experimental**, hay que probarlo en el juego con otros jugadores.
* Otras DLL de `comun.7z` revisadas: las de modo ya están (DM, DMT, CTF, DO, CA, sus copias por mapa); el resto son armas, balas y piezas del jugador / cliente, no objetos de un mapa.

## 152. Autotest y luz automática

* **Help > Self-test**: revisa Python y sus módulos, la carpeta del juego (y si se puede escribir), las DLL, que cada escena se lea y se escriba igual, `scenes.txt`, el mapa / `.hm` / texturas / modelos abiertos, el conversor de texturas, el creador de modelos, el parche de clima (en una copia), la exportación del zip, los atajos, las traducciones, OpenGL y el lector de .7z. Todo en una carpeta temporal. Informe para copiar o guardar; abajo, una **prueba de atajos** (muestra el último reconocido).
* **Textures > Automatic light** (`vtoy/autolight.py`): páginas de luz para el mapa abierto, como la luz de CS: **sombras del sol** (la dirección de la luz principal del mapa, o la que se elija; mapa de sombras por software), **la luz de las lámparas** del `.opt` con sus sombras (rayos contra los triángulos cercanos), brillo general y detalle (32–96 cm por texel). Se suma a la luz que el juego ya da (128 = sin cambio). Las mallas con brillos / degradés propios del juego no se tocan. Un paso de deshacer; *Take the light off*.
* **READMEs**: `README_es.md`, `README_en.md`, `README_pt.md` (el `README.md` enlaza a los tres).
* **mp_dm_subte** (entregado aparte): puntos de inicio todos equipo 0 y en orden, ángulos derechos, colisión entera en los vagones estacionados.

**No probado en el juego.**

## 153. Paquetes de modelos: .rar, .7z, .zip, modelos de Source y mapas .bsp

* **Lector de RAR** propio (`vtoy/unrar.py`, sin programas externos): RAR4 (método 2.9 con los filtros estándar E8/E8E9/delta/RGB/audio) y RAR5 (LZ + filtros delta/E8/E8E9/ARM), con CRC32 por archivo. El de 7z pasó a `vtoy/sevenzip.py`.
* **Modelos de Counter-Strike: Source / Garry's Mod** (`vtoy/srcmdl.py`): MDL v44–49 + VVD + VTX, texturas VTF 7.x (`vtoy/vtf.py`) y VMT (`$basetexture`, `$alphatest`, `$translucent`, `$nocull` = dos caras). Los de Half-Life / CS 1.6 ya estaban; ahora se orientan bien (`nfobuild.orient`) y las texturas con transparencia (`{`) no dejan borde azul.
* *Objects > Model from .mdl*: **Open a pack (.zip / .7z / .rar) or a map (.bsp)...** abre el paquete (también paquetes dentro de paquetes), encuentra los modelos y también los que un `.bsp` trae adentro (Source: su pakfile).

## 154. Paquete de Navidad y Halloween, y cielos

* *Objects > Seasonal decorations*: 141 modelos nuevos en secciones (Navidad, Navidad modelos, Halloween, Halloween modelos, objetos de mapas de Navidad/Halloween, decoraciones de mapas). Los regalos de Source tienen 5 **papeles de regalo**. Muestra el tamaño y los triángulos.
* **Cielos HD** (1024): `cielo_halloween_atardecer`, `cielo_halloween_nublado`, `cielo_navidad_noche`, `cielo_invierno_luna` en *Sky > Skies of the editor*. **Import a CS sky box** arma el cielo del juego con las 6 caras de `gfx/env` o `materials/skybox` (si falta una cara usa la opuesta).

## 155. Decoraciones sacadas de mapas de CS (.bsp)

*Objects > Decorations from a map (.bsp...)*: los carteles, posters, grafitis, tiras de luces y guirnaldas de un mapa de CS 1.6 (texturas transparentes y las que lo dicen en el nombre) se vuelven modelos: un cuadro parado, una tira repetida o la pieza del propio mapa. El negro puede ser transparente (luces dibujadas sobre negro). Sección propia en el menú.

## 156. Armas en el editor, minas, Place here

* Los módulos de armas (`mp_cetme`...) se **dibujan** en el editor con su modelo. *Place here* lista todos los módulos (armas incluidas).
* Nuevos: `mp_minas` y `mp_MinasRemotas`.
* `mp_pistola`: aviso. Todos los jugadores ya tienen la pistola y agarrarla del piso colgó el juego.
* Que el arma vuelva a aparecer necesita código nuevo en cada DLL de arma (la de los botiquines sí tiene tiempo de reaparición): se explica en la ventana.

## 157. DEBUG: vista previa de cada mapa, scenes.txt, filtro de modos

* La vista previa (DEBUG) es la del mapa que se está cargando, no la última capturada.
* **Hacer scenes.txt** con todos los mapas de la lista de escenas, o solo con los del modo filtrado (por ejemplo CA). **Copiar la línea de scenes.txt** de la escena elegida.
* El filtro de modos también en la lista de mapas (`.opt`).
* Calidad de imagen por defecto: antialiasing y anisotrópico apagados, captura HQ x1.

## 158. Luz artificial automática y sombra de los jugadores

* *Automatic light > Automatic artificial light*: hace las luces del `.opt` según el cielo (día o noche, dónde está el sol o la luna, sus colores) y las lámparas (decals de brillo, piezas de lámparas / neones): DIRECTIONAL (sol, relleno, desde arriba), una AMBIENT y una POINT (o SPOT) por lámpara.
* **Sombra de los jugadores**: la DLL del modo usa `shadow_light_direction` de la escena (la dirección en que viaja la luz principal). Los mapas convertidos de *Torrente, el juego* la tenían en cero (sin sombra). Botones: del sol del mapa, del cielo, derecho hacia abajo, apagada. El conversor ya la pone.

## 159. Colisión fina

*Collision > fine collision* (`vtoy/finebox.py`): la colisión que sigue el volumen real del objeto (malla, prop o modelo puesto: RenderNFO, decoraciones) sin pasarse.
* **Cómo:** el objeto se llena de cubitos en su propio marco (girado como el objeto; el juego solo gira las cajas en vertical). Se rellena lo que el objeto encierra y se juntan los cubos en cajas exactas. Después cada cara que da al aire se acerca a la superficie real, con precisión menor a un cubo.
* **Lo vacío queda abierto:** abajo de un vagón, entre las patas de una mesa, adentro de un arco.
* **Varias piezas:** las mallas seleccionadas se juntan y se separan en objetos, cada uno con su giro (una malla suele tener la misma cara de muchos vagones).
* **Opciones:**
  * detalle (cm);
  * máximo de cajas por objeto;
  * sólido por dentro si el contorno es cerrado (autos o cajones sin piso);
  * cerrar rendijas;
  * dejar afuera piezas sueltas chicas;
  * **margen extra a los costados** (la colisión del jugador es más angosta que su cuerpo);
  * quitar las cajas viejas que quedan dentro del objeto (solo las de su volumen girado).
* **Vista previa** en celeste antes de hacerla; un paso de deshacer.

## 160. Vista previa del mapa con objetos que se mueven (.KEY)

Al capturar la vista previa, si la escena tiene módulos con animación `.KEY` (un tren, un ascensor...), pregunta por cada modelo: **como está puesto**, **en movimiento** (en un momento de la animación, 0–100 %) u **oculto**. Se puede dejar de preguntar.

## 161. Mapas entregados aparte

* **mp_dm_subte** 1.02: los huecos bajo las puntas de los vagones se pueden pasar y disparar. v1.05 (sobre la v1.04 del usuario): sin los 12 escalones de las vías (geometría, cajas de colisión y `.hm`), con los huecos del piso y de la pared tapados.
* **mp_b_cyr_natal** 1.1: decoración navideña simétrica entre el lado rojo y el amarillo (130 piezas) y texturas nevadas / heladas propias (`mp_b_cyr_natal_*`), sin tocar las de `mp_b_cyr`.
* Paquetes de modelos navideños y de Halloween en `.nfo` y cielos en `.tex` 1024.


## 162. Vista previa texturada de rampas, escaleras y piezas, con su colisión

En *Shapes* (caja, cilindro, rampa, escalera…) y en *Create solid* (tablón, bloque, pared, rampa, baranda): **la pieza se ve texturada donde se va a crear, con su colisión en celeste** (las cajas, o las caras de piso por donde se camina en rampas y escaleras), antes de crearla. Se calcula solo cuando cambia algo y se dibuja mientras el panel está abierto. Es lo mismo que se crea (`shape_preview` / `solid_preview` usan el mismo código que `add_shape` / `add_solid`, sin tocar el mapa).


## 163. "Colisión fina" en minúscula

El nombre de la colisión que sigue el volumen real del objeto se escribe en minúscula: *Colisión fina* / *Colisão fina* / *Fine collision* (botones, títulos, manual).


## 164. Cuchillo y kit para desactivar la bomba en el piso

*Objects > Weapons on the floor* suma `mp_navaja` (cuchillo, `nfos/Cuchillo.NFO`) y `mp_kit` (kit para desactivar la bomba de los modos de destruir, `nfos/Llave.NFO`). Las DLL vienen con el juego (`comun/bin/release`). Se dibujan en el editor como las demás armas.
* `mp_navaja`: aviso. Todos los jugadores ya tienen el cuchillo; agarrarlo del piso puede colgar el juego, como pasó con la pistola.
* `mp_kit`: experimental. Ningún mapa del juego lo pone en el piso.
* Traducidos también los nombres de las minas y el aviso de la pistola, que estaban sin traducir.

## 165. Armas del piso: el juego ya no se cierra al agarrarlas, y pueden reaparecer como los botiquines

**Por qué se cerraba.** Dos fallas, vistas en las DLL del juego:
* El juego nombra cada arma en la red por `atoi(nombre del objeto)` (`CWeapon::Get` → `SendGetWeaponMsg`; el cliente busca el objeto llamado con ese número). Un arma llamada `cetme_1` es el número 0 para todos, y en cada PC el objeto "0" es un **jugador** (los jugadores se llaman "0" … "31"): el juego llamaba a una función de arma sobre un jugador.
* Cada jugador lleva un arma de cada grupo (pistola / fusiles / pesadas / minas; las reparte el modo). Agarrar otra del mismo grupo la cambia: `CTorrente::AddWeapon` le pide al servidor que cree la vieja a sus pies, el servidor se la da enseguida (está parado encima), eso tira la otra, y así sin fin hasta que el juego se cierra.

**Arreglo.**
* Cada arma del piso se llama con un número propio (**30001**, 30002…; los números que crea el servidor arrancan en 0). Los mapas hechos antes se arreglan solos al guardar (`prepare_floor_weapons`).
* Cada arma del piso usa una copia parcheada de su DLL (`mp_Cetme@g.dll`…; la original no se toca). El código nuevo (`tools/asm/respawn.s`, enganchado en `Get`, ranura 7 de la tabla del arma) le pone 0 balas al arma del mismo grupo que lleva el jugador de esa PC (`CGame::mainCharacter`, importado de Script.dll) justo antes de que el juego haga el cambio: con 0 balas `AddWeapon` no tira nada y cambia el arma como siempre. Hace las mismas comprobaciones que `Get` / `AddWeapon` (no tomada, sin dueño, jugador vivo, no es la misma arma que ya tiene).
* La copia de la DLL va en el zip del mapa y su copia de servidor en `serverdll/` (también se arregló que las copias de servidor no se escribían si no había carpeta de servidor elegida).

**Reaparición (como los botiquines).** En *Objects > Weapons on the floor*: "reaparece después de que la agarran", con segundos y cantidad de copias, al poner un arma o para la seleccionada. El editor apila N copias en el mismo lugar con `mp_Cetme@r<segundos>.dll`: se ve una por vez; cuando agarran una, la de abajo aparece a los segundos elegidos (cada PC con su reloj, sin mensajes nuevos). Reaparece N − 1 veces por ronda. Las armas que tiran los jugadores al morir no se tocan.

Probado con el código corriendo nativo con el juego simulado (`tools/asm/rharness.c`) y parcheando las 14 DLL de armas del juego.

## 166. Cambiar el módulo de un objeto, y vista previa de las decoraciones de temporada

* **Cambiar el módulo**: al seleccionar un objeto que muestra un modelo, el combo *module* deja elegir otro tipo (por ejemplo **RenderNFO → mp_Door**, que en el juego no se puede atravesar) y *Change* lo cambia: mismo modelo, posición, rotación, escala y nombre; los campos del tipo nuevo arrancan como en los mapas del juego (la animación `.KEY` se conserva entre los tipos que la llevan igual). Si pasa a ser un arma, recibe su número y su copia de DLL. Se deshace con Ctrl+Z (`change_module_kind`).
* **Vista previa en *Seasonal decorations***: al elegir una decoración (o su papel de regalo) se ve delante de la cámara, como en la ventana *Models*, antes de ponerla. "Recolocar aquí" la trae a donde mirás y "Ocultar vista previa" la saca.

## 167. Armas del piso: cambio como en el juego normal, y sin .KEY

* **Cambio normal**: al agarrar un arma del mismo grupo que la que llevás, el juego **tira la vieja** a tus pies, como siempre; si es la **misma arma** que ya tenés, no tira nada y solo suma balas. Ya no se hacen las copias `@g` de la 1.0.44 (que dejaban la vieja en 0 balas): al guardar, las armas que las usaban vuelven a la DLL del juego. El arreglo del cierre (cada arma con su número 30001…, §165) se mantiene, y la reaparición (`@r`) también.
* **Animación de reposo**: en el juego las armas del piso no usan `.KEY`; el juego las gira y las sube y baja solo (`CBonus::DoAnimation`). Los `.KEY` de las armas (`cetme_caminar`, `cetme_reposo`…) son los de cuando están en la mano; en el piso saltan o se ven mal. El editor le ponía `cetme_caminar.key` al poner un arma desde la lista de modelos, y además le cortaba las balas. Ahora un arma nunca recibe `.KEY`, conserva sus balas, y las que ya tenían uno (o la cola rota) se arreglan al guardar. Para los demás objetos animados se elige primero el `.KEY` de reposo.

## 168. Sombras de los objetos .nfo en el lightmap, y sombra del personaje en mapas importados

* *Automatic light*: casilla nueva "los objetos .nfo de la escena hacen sombra" (árboles, muñecos de nieve, autos…). Los modelos de `rendernfo`, `mp_ccar`, `mp_door`, `mp_coxe`, `mp_moto` y `mp_personaje` se usan como bloqueadores al hornear (los que tienen `.KEY` no, porque se mueven).
* Mapas importados / convertidos y escenas nuevas: la dirección de la sombra del personaje sale del sol del mapa (antes se copiaba la de la escena modelo, que en varias es (0,0,0): sin sombra). Al abrir un mapa con la sombra apagada o casi horizontal, se corrige.

## 169. Colisión fina exacta y editor de colisión

* **Sin márgenes**: la colisión fina queda exactamente sobre el objeto, sin centímetros de más.
* **Exacta en las paredes**: la grilla ahora pasa por cada cara plana del modelo, así una pared cierra el paso entre dos cubos en vez de llenar uno. Un rectángulo da una caja de su medida justa; una L o un escalón terminan justo en las paredes (antes podían sobresalir hasta un cubo). Probado también girado.
* **Editor de colisión** (herramienta *Collision*):
  * caja seleccionada: se ven sus 8 esquinas en naranja; arrastrar una cambia el tamaño desde ahí (la esquina opuesta queda fija, se mantiene el giro; Shift = arriba / abajo); botón *Duplicar caja*;
  * caras de piso (*Floor faces near here* → *Editar puntos*): arrastrar un punto, clic en un lado = punto nuevo, Alt+clic = borrar punto; también con números exactos, + y x por punto. Todo se deshace con Ctrl+Z.

## 170. Nieve: copo HD, velocidad, viento y sonido

* Textura de copo nueva de 64×64 (`vtoy_copo_hd.tex`: centro, seis brazos y brillo).
* Controles en *Weather*: velocidad de caída (40–900 cm/s), viento de costado (0–900) y presets *Nevada suave / Nevada / Ventisca*.
* Sonido: sin sonido, nieve cayendo (viento suave) o ventisca (viento fuerte con ráfagas). Los `.wav` los genera el editor (`wavs/vtoy_nieve_viento.wav`, `wavs/vtoy_ventisca.wav`), reemplazan el loop de lluvia y van en el zip del mapa.

## 171. Nombres repetidos al guardar

El aviso de "duplicado" ahora explica qué pasa (el juego busca los objetos por nombre y se cierra al cargar), lista los nombres repetidos en rojo con *Seleccionar* y *Renombrar* por cada uno, y *Renombrar todos* (el primero conserva el nombre; las armas reciben su número). Después, *Guardar ahora*. Se deshace con Ctrl+Z.

## 172. Mapas BSP pesados

Al importar un `.bsp` (Counter-Strike), si el mapa pasa el límite del juego (unos 45.000 triángulos; el más pesado del juego tiene ~40.000) el editor une las piezas planas del mismo plano y textura (`vtoy/polyreduce.py`) y usa la luz automática en vez de la del CS. Si sigue pesado, lo avisa.

## 173. Otros

* Visor de modelos (.nfo físicos, animados…): muestra también los objetos del editor de `nfos/Objetos_vtoy` (marcados `[vtoy]`, al final).
* Elemento *mesh* (Map parts y Selección): posición xyz, grados xyz y "la textura se repite cada".
* 61 modelos navideños y de Halloween de Shaiya (`.SMOD`) en *Seasonal decorations* (Navidad (modelos) / Halloween (modelos)); el trineo con 4 colores.

## 174. Un solo .exe

`build_exe.bat` arma ahora `dist\VToyEditor.exe` en **un solo archivo** (sin carpeta `_internal`). La configuración (`vtoy_editor.json`, `imgui.ini`), el log y las exportaciones se escriben al lado del .exe. Tarda un poco más en abrir (se descomprime en una carpeta temporal cada vez). `build_exe.bat onedir` arma como antes.
**Para el release:** subí `VToyEditor.exe` (solo, o en un `.zip`).

## 175. Mapas de Counter-Strike: Source (.bsp VBSP)

*Import* y *Mapa nuevo desde CS* aceptan ahora mapas de **Counter-Strike: Source** (también HL2 / GMod, VBSP versiones 19–21), además de los de CS 1.6 (`vtoy/vbsp.py`):
* **Geometría**: las caras de los brushes (sin las de herramientas: nodraw, cielo, clip, trigger, hint, skip) y los **desplazamientos** (el piso irregular de de_dust2, cs_office…), teselados como en Source. Lumps comprimidos con LZMA también.
* **Materiales** (.vmt → `$basetexture` → .vtf; los de tipo *patch* siguen su *include*), buscados en este orden: el zip del propio mapa, la carpeta `cstrike` que está sobre `maps` y sus `*_dir.vpk` (y `hl2`), y las carpetas / `.vpk` que se agreguen en la lista de paquetes (botones nuevos). Lector de `.vpk` de Valve v1 y v2.
* **Props static** (`sprp`): sus modelos Source (.mdl/.vvd/.vtx) se colocan con su giro y sus texturas, con caja de colisión como los de CS 1.6.
* Puntos de inicio: `info_player_counterterrorist` → equipo 0, `info_player_terrorist` → equipo 1.
* Luz: como el .bsp de Source no trae la luz de CS 1.6, usa la luz automática (sombras del sol). Si pasa el límite de triángulos se reduce igual que los de CS 1.6 (§172).
* Probado con un mapa VBSP armado en los tests (cuarto, desplazamiento, material en el zip, props) y un modelo Source real; **no con un mapa real de CS: Source**.

## 176. Renombrar mapa: la DLL de modo del juego se deja como está

Al renombrar un mapa (o crear uno desde otro), si la DLL de modo del juego tiene la lluvia de **otro** mapa (por ejemplo `mp_CaptureTheFlag*.dll` compara `nfos\mp_b_marb.opt`), ya no se hace una copia "con clima" para el mapa nuevo: eso le ponía la lluvia de marb al mapa renombrado. Solo se rehace la copia que el editor hizo para ese mismo mapa.

## 177. Autos estacionados como parte del mapa, y mover / girar toda la selección

* **Modelo → mesh del mapa** (*Selección* de un módulo con modelo → *Hacerlo parte del mapa*): un auto (u otro modelo) pasa a ser un mesh estático del `.opt` en el mismo lugar, con sus texturas. Colisión: sus propias cajas (los autos del juego las traen en el .NFO) o colisión fina, o ninguna. Se puede sacar el módulo de la escena. Se deshace con Ctrl+Z.
* **Mover / girar la selección** (*Selección* de un mesh o prop, y *Bajar al piso / alinear*): **Mover acá** (el primero seleccionado queda donde mira el centro de la vista, el grupo mantiene sus distancias), **mover x y z** con valores, y **Girar izquierda / derecha** los grados que pongas, alrededor del centro del grupo. Vale para el grupo de Ctrl+clic (meshes, props, módulos...). La colisión va con ellos (Ajustes). La posición, rotación y escala de un mesh solo ya estaban.

## 178. Counter-Strike: Source: colisión de los brushes, skybox 3D, mapas grandes

* La colisión sale de los **brushes** del mapa (lo mismo con lo que choca CS: Source: sólidos, ventanas, rejas y paredes invisibles *player clip*), no de lo que se dibuja; los **desplazamientos** chocan con su propia superficie (el brush que los lleva no, como en Source).
* El **skybox 3D** (la maqueta chiquita que el juego dibuja de fondo, junto a la `sky_camera`) ya no se importa, ni sus props.
* Los **desplazamientos** guardan solo los puntos que necesitan (los planos o casi planos quedan con pocos triángulos; error < 6 unidades, unos 15 cm).
* de_cache_rework: los brushes y displacements bajaron de 267.000 a unos 50.000 triángulos.
* Mapas con decenas de miles de caras: la búsqueda de pisos (escalones → rampas) y de caras dobles usa una grilla; antes tardaba más de media hora.

## 179. Nieve: el copo en un solo nivel

`vtoy_copo_hd.tex` se guarda como la gota de lluvia del juego (`gota_lluvia.tex`): DXT5 sin mipmaps. La 1.0.45 lo guardaba con mipmaps; al abrir el editor se rehace solo.


## 180. Buscador de caídas y trampas: no se cae a través de un piso

* **Caídas:** al bajar de un borde, el buscador ahora cae en el **primer piso** que hay debajo. Antes, si al lado de una pared no había lugar para pararse en la calle, "caía" al terreno escondido debajo de la calle y lo marcaba como trampa. En de_cache_rework eso daba 9 trampas falsas; ahora quedan solo lugares de una celda.
* **Huecos del piso:** pasando el borde de un piso, una piedra o un cordón (un piso más alto) ya no cuenta como rendija.
* **de_cache_rework (mp_do_cache):** se probó tirarse de todos los bordes de más de 1 m (383 caídas, celdas de 30 cm): en ninguna el personaje cae dentro de una pared o de una caja, y desde cada lugar donde cae puede seguir caminando.

## 181. Counter-Strike: Source: todo con cosas de CS: Source

* **Materiales que faltan** (los de Half-Life 2 cuando no se dan los `.vpk` de hl2): en vez de una textura de Torrente parecida se usa una **de CS: Source** del mismo tipo y carpeta (ladrillo por ladrillo, pared de hormigón por pared de hormigón, puerta de metal por puerta de metal...), nunca un mapa de relieve ni una herramienta.
* El **`$color`** de un material (el tinte: los contenedores verdes, amarillos...) se aplica a su textura.
* **Props (.mdl):** se usa su **nivel de detalle más liviano** (el que CS: Source dibuja de lejos): un árbol grande pasa de 10.900 a 2.070 triángulos. Las plantas ahora sí se importan.
* **Cielo:** el skybox del mapa (`skyname`, sus 6 caras) pasa a ser el cielo de la escena; si no está (uno de hl2), un cielo de día de CS: Source (`militia`).

## 182. Peso del mapa: menos piezas, texturas con el nombre del mapa, texturas chicas más chicas

* Panel nuevo **Weight of the map (pieces, triangles, textures)** (debajo de *Map Mesh*): cuenta piezas, props, triángulos y texturas, y cuántos grupos de piezas chicas se pueden juntar (los mapas del juego: hasta unas 1000 piezas y 40.000 triángulos).
* **Join small pieces:** las piezas del mismo material que están cerca (cuadros de 60 m) se juntan en una, hasta el tamaño de las del juego (1400 vértices). Los triángulos y las texturas no cambian; las piezas que usan los props quedan como están.
* **Name the map's own textures after it:** las texturas propias del mapa pasan a llamarse `<mapa>_<nombre>.tex` (27 letras como mucho), en el mapa y en el disco; el cielo, `cielo_<mapa>.tex`. Las del juego (la lista `vtoy/assets/game_files.txt`) no se tocan.
* **Make small textures 256:** las texturas propias del mapa (con su nombre) que cubren menos de 25 m² pasan a 256 × 256.
* Al crear un mapa desde CS (1.6 o Source) se hacen las tres cosas solas, y además:
  * los materiales que el compilador copia por cubemap (`maps/<mapa>/metal/metalroof005a_-122_1933_-34`) usan una sola textura: de_cache_rework pasó de 514 a 290 texturas de paredes.
  * la vista previa del mapa la dibuja el propio editor (§185), no queda la del mapa de plantilla.

## 183. Exportar: sin los archivos del propio juego

En el zip de un mapa nuevo ya no van los archivos que trae todo Torrente Online (el NFO de la bomba, los botiquines, sus texturas...); el `vtoy_manifest.json` los nombra en `from_game`. Un mapa del juego modificado sigue llevando todo, por si se cambió alguno de sus archivos.

## 184. Clima: registro paso a paso y nieve sin el copo (para encontrar el cierre)

* **write vtoy_clima.log:** la copia del DLL escribe en `vtoy_clima.log` (carpeta del juego) una letra por paso mientras arma la lluvia o la nieve: A inicio, D gotas, S nieve, T / t / n copo pedido / obtenido / no encontrado, C calma, V / v sonido, Z listo. Si termina en Z y el juego se cierra, el cierre está en el dibujo, no al armarla. (Importa CreateFileA / SetFilePointer / WriteFile / CloseHandle de kernel32; la tabla de importaciones del DO ya no puede pisar el código que está en 0x1C00.)
* **the editor's flake** (sin marcar): la nieve usa la imagen de la gota del juego, sin `GetTexture`. Sirve para probar si el cierre viene del copo.
* Probado en el arnés (`tools/asm/wharness.c`): "ASTtZ", el archivo se cierra cada vez.

## 185. Imagen del mapa sin la vista 3D

**Picture of the whole map from above** (junto a *Capture window...*): el editor dibuja todo el mapa desde una esquina alta, con sus texturas, páginas de luz y props (`vtoy/softrender.py`, numpy, unos segundos para 200.000 triángulos). Después, *Save preview*.

## 186. Escaleras de mano de CS, techo bajo y huecos

* **Escaleras de mano:** el juego no tiene. Cada escalera de CS (func_ladder en 1.6, brushes de escalera en Source) pasa a ser una escalera invisible delante (cajas y pisos de 40 cm, 25 cm de fondo), del piso al lugar al que lleva. El lado de la pared se reconoce porque detrás está alto.
* **Buscador de trampas:** un piso con menos de 1,65 m de techo no es lugar para pararse (antes: 1,05 m). En de_cache ya no marca el espacio bajo la loma.
* **Huecos del piso:** un punto suelto (una esquina junto a una pared) ya no cuenta como rendija.
* **Stairs out of the traps** (junto a *Close the traps*): en vez de paredes, una escalera invisible (escalones de 40 cm) desde el piso de cada trampa hasta donde uno se tiró, una cada 15 m de su borde, solo donde entra (su piso bajo cada escalón). Las vías de un metro, un pozo del que en CS se sale saltando agachado (1,65 m).
* Al crear un mapa desde CS se hace solo: primero las escaleras y, a lo que quede, las paredes. Así nadie queda trabado.

## 187. Otros

* **Make them meshes (N selected):** varios autos o adornos seleccionados (Ctrl+clic) pasan a ser piezas del mapa de una vez, en un solo paso de deshacer.
* **Reporte antes de importar un mapa de CS: Source:** dice cuántas texturas que faltan llevan una parecida de CS: Source, si está su cielo, y que lo que falta seguramente es de Half-Life 2 (`hl2_textures_dir.vpk`, `hl2_misc_dir.vpk`). Opciones: dejar afuera las plantas de los modelos; modelos en su nivel de detalle más liviano.

## 188. Tema: claro, oscuro o el del sistema

* Menú nuevo **Theme** en la barra de arriba: **Light**, **Dark** (el de siempre) y **System (as the computer)**, que sigue el modo de apps de Windows (Configuración > Personalización > Colores) y cambia solo si lo cambiás en Windows (lo mira cada 3 segundos). En macOS y Linux también lee el modo del sistema.
* Se guarda en `vtoy_editor.json` (`"theme"`).
* En el tema claro, los textos de color (avisos amarillos, "listo" en verde, advertencias en rojo) se dibujan más oscuros, con el mismo tono, para que se lean sobre fondo blanco. La vista 3D no cambia.

## 189. Alias más a la vista

* El alias (tu propio nombre para un objeto, solo del editor; el nombre del objeto no cambia) ahora también sale en la **lista de módulos** (`[alias] mp_CCar  nombre`) y arriba de la **Selection**, y la **búsqueda de módulos** lo encuentra (varias palabras: todas tienen que estar).
* Se pone en *Selection* > campo *alias*; *View > Find by alias...* lista todos.

## 190. Exportar: las DLL del juego sin cambios no van en el zip

* Las DLL que el mapa usa y que son las del propio juego, sin cambios (`mp_CStartPoint.dll`, `mp_BombZone.dll`, `mp_Flag.dll`, `RenderNFO.dll`, el modo de juego si no se le cambió nada...), ya no van en el zip ni en `serverdll/`: todo Torrente Online las tiene. El `vtoy_manifest.json` las nombra en `from_game`.
* Van solo las que hizo o cambió el editor: la copia del modo de juego con lluvia / nieve / zonas de bomba (`mp_DestroyTheTarget_<mapa>.dll`), los módulos con cambios (`tipo@mapa.dll`), el radar del minimapa, y su copia de servidor.
* La lista de DLL del juego está en `vtoy/assets/game_files.txt` (`dll/...`, sin las copias hechas para un mapa). Para meter todo igual: `export_game_files`.

## 191. Copiar módulos de otro mapa

* **Objects > Copy modules from another map > <escena> > <tipo> (cuántos)**: copia los módulos de ese tipo de otra escena de la carpeta del juego a la abierta, en los mismos lugares (por ejemplo los 27 autos estacionados, `mp_CCar`, de mp_b_garaje a mp_b_cyr, que es una copia de garaje). *All of them*: todos los módulos.
* No copia dos veces uno que ya está (mismo tipo y modelo a menos de 5 cm); si un nombre de objeto se repite, le pone otro. Dice si falta algún modelo en la carpeta. Un solo paso de deshacer.

## 192. Mapas de CS: sin rendijas en el suelo irregular

* El suelo irregular de los mapas de Source (los *displacements*: veredas, pasto, rampas) se simplifica para no traer miles de triángulos, pero cada pedazo se enderezaba por su cuenta y sus bordes dejaban de tocar al pedazo de al lado, a la pared o al cordón: rendijas en cuña de hasta ~18 cm por donde se veía el cielo (blanco) y se podía caer del mapa (de_cache).
* Ahora el borde de cada pedazo queda en su lugar (a menos de 0,6 cm); solo el interior se simplifica. Algunos pedazos quedan con más triángulos.

## 193. Cambiar el módulo de varios objetos abiertos a la vez

* En la lista de módulos, con varios objetos abiertos, el combo *module* de uno se volvía a su tipo apenas se elegía otro (todos compartían la misma elección y el siguiente la pisaba): solo se podía cambiar uno. Ahora cada objeto guarda su elección y *Change* funciona en todos.

## 194. Mapas de CS: Source: texturas con "sky" en el nombre

* Al traer un mapa de CS: Source / CS:GO se dejaban afuera todas las caras con "sky" en el nombre de la textura (la regla de las texturas de herramienta de CS 1.6). En de_cache el suelo de tierra se llama `NC_SKYBOXDIRT` / `NC_SKYBOXDIRT_DETAIL` (1666 caras) y una pared `NC_PANELWALL_SKY`: no estaban, y por esos huecos se veía el cielo blanco (bordes de veredas, debajo de los bloques, detrás de los portones).
* Ahora, en los nombres con carpeta (los de Source), solo se deja afuera lo que está en una carpeta `tools` (`TOOLS/TOOLSCLIP`...); el cielo de verdad ya se quitaba por sus marcas. Los mapas de CS 1.6 siguen igual.

## 195. Exportar: la DLL propia del mapa va siempre en el zip

* La lista de archivos del juego se había hecho con una carpeta del juego que tenía DLL de mapas hechos por otros (por ejemplo `mp_CaptureTheFlag_Cyr.dll`, el modo de mp_b_cyr): al exportar mp_b_cyr_navidad se la tomaba por una DLL del juego y no iba en el zip ni en `serverdll/`.
* Ahora cuentan como del juego solo las del motor, las que usan las escenas del propio juego (su modo y sus módulos), las armas y lo que un modo carga solo.

## 196. Mapas de CS: Source: suelos con dos texturas y haces de luz

* El suelo irregular de Source mezcla dos texturas por la transparencia de cada punto (`$basetexture` → `$basetexture2`: pasto que entra en el hormigón, tierra sobre el asfalto). Se traía solo la primera: en de_cache casi todos los suelos se veían con la textura equivocada o cortada. Ahora cada triángulo toma una de tres: la primera, mitad y mitad, o la segunda (`<textura>_bm`, `<textura>_b2`). Donde la mezcla cambia se dejan más puntos (unos 55.000 triángulos más en de_cache).
* Las superficies que CS suma a la imagen (`$additive`: los haces de luz que entran por las ventanas, `effects/trainsky`) ya no se traen: el juego las dibujaba como rectángulos oscuros.

## 197. Nieve en el servidor dedicado

* La copia con nieve del modo pide al motor la imagen del copo (`vtEngine::GetTexture`). El servidor dedicado usa su propio motor, `vtServer`, que no dibuja nada y no la tiene: no podía cargar la DLL y el mapa se cerraba antes de que corriera nada (por eso no quedaba registro).
* La copia para el servidor (`serverdll/`) ya no pide lo que solo tiene el juego (la imagen del copo, y los sonidos de la tormenta si el modo no los usaba ya): esas importaciones toman el nombre de una que la DLL ya tenía y el código se las saltea. En el juego todo sigue igual.
* Hay que volver a exportar el mapa (o *Save server copies*) para que salga la copia nueva.

## 198. Colisión fina para los modelos colocados

* **Objects > Fine collision for models**: cajas que siguen la forma de cada modelo en vez de una caja alrededor (la de los .nfo comunes): un tiro al lado de un árbol pasa, un jugador lo rodea por entre las ramas. Para *los seleccionados*, *todas las decoraciones* (`nfos/Objetos_vtoy`), *todas las copias del modelo seleccionado* o *todos los modelos quietos* (RenderNFO, mp_Door, mp_Cosa; no los autos, que chocan por su DLL, ni lo que tiene animación). Saca las cajas que ya había dentro de cada uno (la caja simple de cuando se colocó). Un solo Ctrl+Z.
* Colocar una decoración de temporada con *solid* ya le pone la colisión fina, no la caja.

## 199. Borrar un modelo se lleva su colisión

* Borrar con Supr un modelo colocado (RenderNFO, mp_Door, mp_Cosa) borra también las cajas de colisión que están enteras dentro de él (su colisión fina, o la caja que recibió al colocarlo): antes quedaban flotando donde estaba. Ctrl+Z trae las dos cosas.
* La vista de la colisión se vuelve a dibujar al restaurar una versión anterior (mostraba la de antes hasta cerrar y abrir).

## 200. Lluvia / nieve y demás copias: el mapa se cerraba al cargar

* **La causa:** todas las DLL de modo y de módulos del juego piden la misma dirección (0x10000000); Windows mueve todas menos la primera y les suma la diferencia a las direcciones que lista su `.reloc`. Los enganches que el editor escribe sobre el código del juego (la lluvia / nieve en vez de `call [AddShower]`, las zonas de bomba, los grupos de armas, la reaparición...) conservaban esa entrada: Windows "arreglaba" también el salto nuevo y saltaba a cualquier lado - el mapa se cerraba al cargar, sin registro (solo cuando esa DLL no era la primera en cargarse: por eso a veces andaba).
* Ahora cada DLL que escribe el editor (y su copia del servidor, y las que van en el zip, aunque se hayan hecho antes) apaga las entradas de `.reloc` que ya no apuntan a una dirección (y las vuelve a prender si se quita el enganche). Las DLL del juego no cambian.

## 201. Nieve: el mapa ya no se cierra si falta el viento o el copo

* La copia con nieve pide al cargar el mapa el sonido del viento (`wavs/vtoy_nieve_viento.wav`, `vtoy_ventisca.wav`) y la imagen del copo (`texs/vtoy_copo_hd.tex`). Si el archivo no está en la carpeta del juego, el motor corta el juego con un error y sin registro. El viento se hacía solo en la carpeta de exportación: copiando solo la DLL al juego, faltaba.
* Ahora la copia pregunta primero si el archivo está (`GetFileAttributesA`): si falta, sigue sin él (la gota en vez del copo, sin viento) y el registro de prueba anota `m` / `w`.
* El viento de la nieve y las copias más bajas de la tormenta se escriben también en la carpeta `wavs` del juego (con su nombre nuevo; los sonidos del juego no se tocan), además de ir en el zip.

## 202. Nieve: copos que se ven como copos, sin rayos, sin rebote y con el viento sonando

* **Velocidad.** El juego dibuja cada gota como un rectángulo tan ancho como su tamaño y velocidad × 0,004 veces más largo, y la mueve lo mismo cada cuadro: a 170 cm/s caía rápido y salía como un hilo chato (aguanieve). Ahora la nieve cae por defecto a 60 cm/s (el control va de 10 a 900; Nevada ligera 40, Nevada 60, Ventisca 300) y el editor dibuja el copo según esa velocidad (`texs/vtoy_copo_k024.tex` y parecidos: angosto en la imagen, redondo en el juego), con el rectángulo más ancho para que el copo tenga unos 5 cm. Los copos son blancos (las gotas de lluvia se dibujan casi negras).
* **Sin rayos.** El modo de banderas (y los otros) prende los relámpagos en cada cuadro (`ShowerSetIlumRayo(lluvia, 1)`): por eso con la tormenta apagada seguían los rayos. La copia con nieve o lluvia tranquila cambia ese 1 por 0.
* **Sin rebote.** Las gotas que saltan del suelo alrededor del jugador (`gota_salpica.tex`) las tira el modo. Nueva opción en Clima para todos los modos que no son DO: "las gotas / copos rebotan en el suelo". Al elegir nieve se apaga sola.
* **Sonido.** El juego arranca el sonido de la lluvia al mostrarla, antes de que la copia lo cambie por el viento: el viento quedaba cargado pero callado. Ahora la copia lo arranca (en bucle) si la lluvia ya se ve. Esto sirve también para las copias de lluvia más bajas.
* Todo se deshace al volver a la lluvia normal: la DLL queda igual a la del juego. Rearmar la DLL por armas o zonas de bomba conserva la velocidad y el copo.
* Mapa: `mp_b_marb_navidad-1.8.zip` (nieve a 60 cm/s con viento suave, sin rebote, viento sonando).

## 203. Exportar mapas sin abrirlos, varios a la vez

* Archivo > **Exportar mapas como .zip (sin abrirlos)...**: una ventana con todos los mapas (buscar, Todos, Ninguno, El mapa abierto). Cada mapa marcado sale en su propio `<mapa>.zip` en la carpeta elegida (vacía: la carpeta de exportación), igual que Exportar mapa: escena, .opt, .hm, modelos, texturas, sonidos, DLL propias con su copia del servidor, hoja de información.
* El mapa abierto no cambia. Se exporta lo guardado en disco. Si un mapa falla, los demás siguen; al final se ve la lista con lo que salió, lo que falta y los errores. Se puede parar después del mapa actual.

## 204. Nieve: el viento no sonaba y el copo no se veía (se buscaban fuera de demo.vpk)

* **Nombre del sonido.** El motor (`LoadSound` de vtKernel) nunca abre `wavs/x.wav`: cambia las tres últimas letras por `ogg` y antepone `hq` o `lq` según la calidad de sonido de las opciones, o sea `hqwavs/x.ogg` / `lqwavs/x.ogg`. El editor hacía solo el `.wav`. Ahora el viento va como `.ogg` en las dos carpetas (`vtoy/assets/sounds`, hechos con `tools/make_wind_sounds.py`), y el instalador de zips las copia.
* **Dónde se buscaba.** El juego lee de `demo.vpk`. La copia con nieve preguntaba por el copo y el viento sueltos en el disco (§201), no los encontraba nunca y seguía con la gota de lluvia y sin sonido. Ahora le pregunta al paquete del juego (`vtEngine::GetWorkPack` y su tabla de nombres); con los datos desempaquetados, al disco.
* **El viento se oye.** El de antes tenía el 84 % por debajo de 300 Hz: en parlantes chicos, silencio. Ahora es el mismo viento con los graves recortados y el resto más fuerte (casi todo entre 300 y 4000 Hz).
* **Nieve pareja.** La fuerza de la lluvia del juego arranca en -0,1 (callada, sin gotas) y va variando; con nieve queda fija en 1.
* **Truenos y lluvia más bajos.** Las copias a menor volumen tenían el mismo problema. Ahora se hacen desde los `.ogg` del juego sin recodificar (se escalan los valores de los codebooks de residuo del encabezado Vorbis) y van en `hqwavs` y `lqwavs`.
* Mapa: `mp_b_marb_navidad-2.0.zip`.

## 205. Nieve: copos de verdad, hasta el piso

* **Por qué solo se veían en el cielo.** `vtShower` (vtKernel) hace nacer cada gota 7 m por encima de la cámara, a razón de 80 por cuadro, y tiene lugar para 3000: a los 37 cuadros la borra para reusarla. La lluvia (1500 cm/s) en ese tiempo ya llegó al piso; un copo a 150 cm/s había bajado 2 m.
* **Por qué parecían gotas de lluvia.** El motor registra el material de la lluvia (con su imagen) al crearla y dibuja con esa copia. La DLL cambiaba la imagen después, así que ningún copo del editor se vio nunca: siempre era `gota_lluvia.tex`. Ahora registra el material de nuevo.
* **Ahora los copos los hace la copia** (`tools/snow/flakes.c`, `vtoy/assets/flakes.bin`): 8000 al 100 % en una caja de 20 × 20 × 11 m alrededor de la cámara; el que sale por un lado entra por el otro. Se mueven por reloj (igual a 30 que a 300 cuadros por segundo), cada uno a su velocidad, con un vaivén leve. Miran a la cámara, giran despacio, miden entre 5 y 11 cm y llegan a los costados de una pantalla ancha (la lluvia del juego se corta antes). Se desvanecen en los bordes de la caja y pegados a la cámara. Bajo techo y bajo el piso no hay. Por cuadro se dibujan 1300 como mucho: el motor los copia de una vez a un buffer de 262144 bytes y 8192 índices (1365 copos), y con más se cierra.
* **La imagen:** `texs/vtoy_copos_nieve.tex`, cuatro cristales de seis puntas de 256 × 256 (`tools/snow/make_flakes.py`). Va en el zip y tiene que estar en demo.vpk; si falta, se ven gotas. Reemplaza a `vtoy_copo_k*.tex`, que ya no se usan.
* **Velocidades.** Los cm/s del panel ahora son reales: ligera 80, nevada 120, moderada 300, ventisca 600. Una copia de antes se lee con el doble, que es más o menos como se movía.
* Comprobado corriendo el código de `vtKernel` con la DLL del mapa: registra la imagen nueva y hay copos desde el piso.

## 206. Nieve moderada y nieve que para de a ratos

* Botón **Nieve moderada**: entre la ligera y la ventisca.
* Opción **para de a ratos**: segundos con nieve y segundos sin. Va y viene en 4 segundos, el viento también. Cada PC lo hace con su propio reloj.

### El sonido de la nieve

* **Ocho sonidos** para elegir: nevada silenciosa, brisa muy suave, viento suave, viento entre los árboles, ráfagas, viento que silba, ventisca y temporal. Los nuevos los hace `audio.wind_wave` (14 s que se repiten sin corte) y van en `vtoy/assets/sounds`.
* **Volumen** de 5 a 100 %. La copia más baja se hace sin recodificar y lleva el volumen en el nombre (`hqwavs/vtoy_nieve_viento_50.ogg`); se guarda en la DLL del mapa y el panel lo vuelve a mostrar.
* **Escucharlo** en el editor, repetido y al volumen elegido; al cambiar de sonido o de volumen se oye al momento. No hace falta instalar nada en Windows.

## 207. El clima sigue al mapa cuando cambia de archivo

* Una DLL con lluvia o nieve compara el nombre del archivo `.opt`. Si se hacía el clima y después *Guardar mapa* le daba al mapa su propio archivo (la escena usaba el de otra), la DLL seguía comparando el nombre viejo: no llovía ni nevaba. Ahora se corrige al guardar y al exportar.

## 208. Los archivos de demo.vpk se buscan en MAYÚSCULAS (copo, viento, hielo)

* `CPacker` (vtKernel) pasa a mayúsculas el nombre con carpeta de cada archivo al abrir `demo.vpk`, y también el que se le pide. El control de las DLL del editor (§204) preguntaba en minúsculas: nunca encontraba nada, y seguía con la gota de lluvia y sin viento. Ahora pregunta en mayúsculas.
* Comprobado con la tabla de nombres de `vtKernel`: la DLL anterior da "no está" para el copo y el viento; la nueva los encuentra, y sigue dando "no está" para un archivo que falta.
* Hay que rehacer (o volver a exportar desde Clima > Aplicar) los mapas con nieve hechos antes. Mapas: `mp_b_marb_navidad-autoshd-1.3.zip` y `-1.3-con-pausas` (sonido al 50 %).

## 209. Congelados (Freeze Tag, CONT)

* Modo nuevo, por equipos: los mapas se llaman `mp_cont_...` y en la lista del juego salen como `CONT_...` (línea `DMTEAM`). CONT está en el filtro de mapas y en el selector de modo del editor. La DLL, `mp_Congelados_<mapa>.dll`, es una copia de `mp_deathMatchTeam.dll` con reglas propias (`tools/freeze/freeze.c`, `vtoy/freezetag.py`). Las copias de las primeras versiones (`mp_FreezeTag_...`, `mp_ft_...`) se reconocen y pasan al nombre nuevo al rehacerlas.
* **Nadie muere.** El servidor manda a todos la vida que deja cada tiro (`Servidor::SendHit`): si es menor que 1, el modo la deja en 1 y el jugador queda encerrado en el hielo, parado, quieto, sin moverse ni disparar; los tiros ya no le hacen nada. Un compañero que se queda al lado (5 s, hasta 2 m) lo rescata: el hielo se rompe y vuelve ahí mismo con 100 de vida. Solo, a los 60 s (10 s si no hay rivales). La baja cuenta para el que lo congeló. Se puede desactivar en el panel. Las caídas al vacío siguen siendo muertes: también quedan congelados.
* **Hielo sólido.** El bloque frena a los jugadores (caja de 1 x 1 m, `ActorSetHull`). El que ya está pegado no queda atrapado: se vuelve sólido cuando se aparta. Las balas lo atraviesan.
* **Colores.** Rojo para el equipo rojo y amarillo para el amarillo (también azul). El juego numera 0 al rojo y 1 al amarillo: en las primeras versiones estaban al revés. Colores más vivos.
* **Fin de ronda.** Cuando un equipo está todo congelado: "Gana el equipo ROJO: amarillos congelados" (o al revés), con la voz del juego, y a los 5 s empieza otra. El aviso existía, pero el "mataste a..." del juego lo borraba en el acto: ahora espera casi un segundo y vuelve a salir si lo tapan. Entre medio se ve la cuenta: "Congelados: rojos 0 de 2, amarillos 1 de 2".
* **Sonidos** propios, desde el lugar del jugador: uno helado al congelarse y uno de hielo que se rompe al rescatarlo (`audio.ice_wave`, `hqwavs` / `lqwavs`).
* El bloque es semitransparente y se agrieta desde la mitad del rescate (`nfos/Objetos_vtoy/hielo_*.NFO`, `texs/vtoy_hielo_*.tex`). Se carga con `AddActor`, como las armas de los jugadores (`LoadNFO` carga un mapa entero: con él, el juego se cerraba al matar); si falta el modelo o su textura, no se dibuja.
* **Las reapariciones del juego quedan frenadas** con la marca que usa Destruir objetivo entre rondas (`Servidor +0x91c`). El que recién entra sí aparece enseguida. Al terminar el mapa, el servidor queda como estaba.
* **Herramientas de mapa > Gameplay > Congelados (Freeze Tag)**: segundos, distancia, puntos, sin morir, color del hielo, y guardar el mapa con su nombre `mp_cont_`. Las armas y el clima del mapa se conservan.
* Las reglas se probaron en partidas simuladas con el código compilado (`tools/freeze/harness.c`), y que el juego tenga cada función que pide la DLL. Lo más incierto en el juego: la cámara del congelado, su pose y el choque contra el bloque.
* Mapas: `mp_cont_garaje-2.0.zip` y `-2.0-plan-b` (muriendo como antes).


## 210. Congelados: rondas, rescate y hielo a prueba de balas

* **Rondas para ganar el mapa.** El marcador del equipo cuenta rondas ganadas, no muertes. En una partida creada desde el menú del juego vale el número de puntos elegido ahí (3 = tres rondas); en un servidor dedicado, el del mapa (3; se cambia en el panel; 0 = `MAX_POINTS`).
* **En el menú, con los mapas de Destruir objetivo** (`DESTROY CONT_GARAJE MP_CONT_GARAJE` en `scenes.txt`): `Main.dll` pone solo 30 minutos y, según el modo, 20 puntos (DM), 3 (banderas y destruir objetivo) o 99 (DM por equipos). Al instalar un mapa que ya estaba listado como `DMTEAM`, su línea se corrige; con la línea vieja, el 99 del menú se toma como 3 rondas.
* **Los jugadores no suman puntos**: ni por congelar, ni por rescatar, ni por la ronda (antes 1, 1 y 3). El punto es del equipo. La columna de muertes cuenta las veces que cada uno quedó congelado. Al llegar, la partida termina con el cierre del juego (el de fin de tiempo): su pantalla, su voz y el mapa siguiente. El límite de tiempo sigue valiendo: gana el que tiene más rondas.
* Después de cada ronda sale "Rondas ganadas: rojo 2, amarillo 1" en todas las PC. El servidor manda el marcador (`SendMatchInfoMsg`), así que también lo tiene bien el que entró tarde.
* **En la tabla de puntos**, el total de cada equipo son sus rondas, y el nombre del congelado queda en rojo oscuro (`0xFF880000`, el color que usa Destruir objetivo para los muertos) hasta que lo rescatan.
* **Del hielo solo se sale con un compañero.** El tiempo para salir solo viene en 0. Excepciones: si no hay ningún rival en la partida, sale a los 10 s (no habría ronda que terminar); y el que cae fuera del mapa, donde nadie puede llegar, vuelve a los 10 s en un punto de inicio.
* **El hielo frena las balas**, como una pared: el bloque se carga sin dueño, y las armas lo tratan como parte del mapa. Los tiros dejan de atravesarlo desde cualquier altura.
* Las copias anteriores se reconocen; al rehacerlas toman las reglas nuevas.
* Mapas: `mp_cont_garaje-2.2.zip` y `-2.2-plan-b`.

## 211. Congelados: `mp_FreezeTag.dll` y el modo en todos los selectores

* **La DLL estándar del modo es `mp_FreezeTag.dll`**, la misma para todos los mapas con las reglas de siempre. Un mapa con reglas, armas o clima propios lleva la suya, `mp_FreezeTag_<mapa>.dll`. El editor la hace sola a partir de `mp_deathMatchTeam.dll` del juego. *Standard DLL of this mode* ahora pone esta (antes ponía la de DM por equipos y el mapa dejaba de ser Congelados).
* Los mapas hechos con `mp_Congelados_<mapa>.dll` siguen andando; al volver a elegir el modo pasan al nombre nuevo.
* **Al instalar un zip**, si el juego ya tiene una `mp_FreezeTag.dll`, queda la más nueva de las dos (lleva un número de versión adentro), en el juego y en el servidor. Desinstalar un mapa no la borra, ni el hielo ni sus sonidos: los usan los demás mapas.
* **Congelados (Freeze Tag) se puede elegir también** al crear un mapa desde cero, al crear uno desde un mapa de Counter-Strike, al importar un `.bsp`, en el acomodo simétrico y en el clima.
* **Guardar y restaurar las DLL de modo estándar** (*Game mode / sky / spawns / music > Standard mode DLLs: save / restore*): *Save copies* guarda las del juego, y las del servidor si está elegido, en `vtoy_dlls/`. El panel marca en rojo la que fue reemplazada y la devuelve a su lugar, de a una o todas; lo que había queda en `vtoy_dlls/replaced`. No guarda como buena una copia hecha para un mapa, ni la del servidor en el juego, ni una con las armas cambiadas. `mp_FreezeTag.dll` se restaura sin haberla guardado: la hace el editor.
* Mapa: `mp_cont_garaje-2.3.zip` (las mismas reglas que el 2.2).

## 212. Tema negro y letra Segoe UI

* **Tema > Negro**: los colores de DLC Tool v2.0 (fondo casi negro, líneas grises alrededor de cajas y botones, esquinas redondeadas y rojo para lo elegido). Los temas Claro, Oscuro y Sistema quedan como estaban.
* **Letra Segoe UI** (la de Windows, la misma familia de DLC Tool) en todos los temas. En *Tema* se puede volver a la clásica; el cambio se ve al instante. Si el archivo de la letra no está, se usa la clásica.
* **Tamaño de las letras del editor** (Configuración): con las versiones nuevas de la librería de la interfaz (imgui 1.92 en adelante) no hacía nada; ahora sí.

## 213. Tutorial al abrir y lista de funciones

* **Tutorial** en nueve pasos cortos: idioma y tema, moverse, seleccionar y cambiar cosas, crear un mapa, construir, colisión, texturas y luz, modo de juego, y revisar / jugar / compartir. Aparece al abrir el editor hasta que se marca **No volver a mostrar** (`show_tutorial` en `vtoy_editor.json`); queda en *Ayuda > Tutorial y lista de funciones*.
* **Todas las funciones**: la lista completa por grupos, con una línea que dice qué hace cada una, un buscador y un botón **Abrir** que la abre y resalta su título unos segundos. Si el mapa abierto no la tiene (por ejemplo, la luz de CS), lo dice.
* Las teclas que muestra son las que estén configuradas en Atajos.
* Traducidos los textos que faltaban en *Modo de juego*: botiquines y reproducir / detener música.

## 214. Buscador general

* **Buscar** (en la barra de menús, o `Ctrl+F`): una sola caja que busca en las funciones, las opciones y textos de adentro de cada una, los menús y teclas, los objetos del mapa abierto, los modelos, las texturas, los mapas, los sonidos y las animaciones (y los modelos de *Torrente, el juego*, si esa carpeta está elegida).
* No importan las mayúsculas ni los acentos, y con varias palabras tienen que estar todas. También encuentra por el nombre en inglés.
* Un clic en el resultado abre la función y la resalta, selecciona el objeto y lleva la cámara hasta él, muestra el modelo, elige la textura (con el mouse encima se ve), abre el mapa (si hay cambios sin guardar, pregunta) o reproduce el sonido. `Enter` abre el primero.
* Los objetos se encuentran por su nombre, alias, modelo, sonido o textura, y por lo que son: botiquín, puerta, bandera, vidrio, auto...
* Traducidos otros 25 textos de los paneles que seguían en inglés (botiquines, animaciones, clima, líneas de visión, texturas).
* Las opciones salen de `vtoy/assets/search_index.json`, que arma `tools/make_search_index.py` leyendo el código.

## 215. Congelados 2.4: reloj de ronda, todo editable

**En el juego** (la 2.3 sí se probó; esto es nuevo):

* **Reloj por ronda**, el mismo de Destruir el objetivo (`mp_ContadorTiempo.dll`): 5 minutos. A las 00:00 gana la ronda el equipo con más jugadores sin congelar; si tienen los mismos, nadie suma. Decide el servidor, y el reloj del juego manda solo su hora a los demás cada pocos segundos, así que el que entra a mitad de ronda también la ve bien. Se frena si no hay rivales. (Ese reloj, al llegar a cero, avisa a la escena con una palabra que la del deathmatch por equipos no conoce, y el juego se cerraría: se lo frena justo antes.)
* **Cuenta regresiva** del rescate (al congelado y al que lo libera), **dos compañeros** lo liberan en la mitad del tiempo, **"Juan rescató a Pedro"** a todos.
* **"¡Sos el último!"** al último de pie, y a los demás qué equipo se quedó con uno solo.
* El hielo de un compañero **cruje cada 8 segundos**: se lo encuentra de oído (sonido nuevo, `vtoy_hielo_cruje`).
* El que **se va congelado y vuelve** en la misma ronda sigue congelado (se lo reconoce por el nombre).
* El marcador (TAB) dice **CONGELADOS** en vez de *DEATH MATCH EQUIPOS*.
* Ya no sale *Rondas ganadas: rojo..., amarillo...*: está en el marcador (se puede volver a poner).

**En el editor** (*Map tools > Gameplay > Congelados*): cuatro partes, *Reglas*, *Mensajes*, *Marcador* y *Hielo y sonidos*. Se cambia cada texto (vacío = no se muestra), con colores (`{rojo}`, `{amarillo}`...) y con lo que completa el juego (`{1}`, `{2}`); avisa si es largo o tiene letras que la fuente del juego no trae. También el tamaño de las letras, el color del nombre de los congelados y los sonidos. *Como viene* vuelve a lo normal; *Guardar como mío* / *Usar el mío* lo lleva a otros mapas.

Un mapa con todo como viene usa `mp_FreezeTag.dll` (versión 6 del modo); con algo cambiado, su propia `mp_FreezeTag_<mapa>.dll`.

## 216. Carrera Armada: armas por nivel y título del marcador

* *Map tools > Gameplay > Carrera Armada*: los **12 niveles** con su arma, cuántas muertes pide cada uno y con cuántas balas. Se cambian, se suben de lugar o se saltean (0 muertes); abajo dice cuántas muertes hacen falta para ganar.
* **Cómo funciona el modo** (leído en `mp_CArmas.dll`): el nivel sale de los puntos del jugador, y el límite de puntos del servidor es siempre la suma de las muertes de todos los niveles (50). Matar con el cuchillo no da punto y le baja un nivel al otro, salvo en el último nivel: por eso el cuchillo solo se puede poner ahí. El juego cuenta hasta 127.
* **Título del marcador**: *CARRERA ARMADA* en vez de *DEATH MATCH* (o el que se escriba).
* *Aplicar* hace las dos DLL del mapa, `mp_CarreraArmada_<mapa>.dll` y `mp_CArmas_<mapa>.dll` (cada una lleva el nombre de la otra), que van en su zip con las copias del servidor. Las del modo no se tocan. Conservan la lluvia o la nieve, y se renombran con el mapa.

## 217. Congelados 2.5: línea DMTEAM y 5 rondas

* La línea de `scenes.txt` vuelve a ser de Deathmatch por equipos: `DMTEAM CONT_GARAJE MP_CONT_GARAJE`. Las que quedaron como `DESTROY` se corrigen solas al instalar un mapa o al agregarlo a la lista.
* **5 rondas** por defecto. El menú pone solo 99 puntos en esos mapas (ese número no sale de la DLL: el juego lo pone antes de cargar el mapa), y el modo toma esos 99 como sus propias rondas. Si se elige otro número, se respeta.
* *Reglas* → **siempre esas rondas, sin importar el número que diga el menú**: igual que Carrera Armada con sus muertes. Viene apagado. Al terminar, el límite del servidor vuelve a ser el que era.
* Versión 7 del modo.

## 218. Convertir mapas de Deathmatch por equipos a Congelados

* *Archivo > Mapas de Deathmatch por equipos a Congelados...* (también desde el panel de Congelados): se marcan los mapas y cada uno recibe el suyo al lado, `mp_dmt_x` → `mp_cont_x`, sin abrirlos.
* **Usan el mismo `.opt` y `.hm`** que el original: solo se crea la escena y su foto del menú. El mapa original no se toca. Si después se abre el de Congelados y se guarda el mapa, ahí recibe sus propios archivos.
* Con `mp_FreezeTag.dll`; si el mapa tenía armas o clima propios, los conserva en `mp_FreezeTag_<mapa>.dll`. Si usaba una DLL especial (por ejemplo, `mp_deathMatchChalet.dll`), avisa que lo que hacía esa DLL no está.
* Opciones: su línea `DMTEAM CONT_...` en `scenes.txt`, la DLL en la carpeta del juego (y del servidor, si está elegido), el zip de cada mapa, y usar las reglas guardadas con *Guardar como mío*. Un `mp_cont_` que ya existe no se pisa.
* Desinstalar un mapa ya no borra su `.opt` / `.hm` (ni sus texturas y modelos) si otro mapa los está usando.

## 219. Dos descargas: portable y código para GitHub

* **Portable** (`VToyEditorPlus_portable-<versión>.zip`): trae su propio Python 3.13 en `runtime/`, con todo lo que usa el editor (también los diálogos de abrir y guardar, y la música `.ogg`). Se descomprime y se abre con `VToyEditor Plus.bat`. `Abrir mostrando errores.bat` es lo mismo con los mensajes a la vista. Lleva `LEEME.txt`.
* **GitHub** (`VToyEditorPlus_GitHub-<versión>.zip`): el código, como va en el repositorio. Se abre con `run_editor.bat`, que busca un Python 3.10 a 3.13 de 64 bits e instala lo que falta la primera vez.
* `python tools/make_packages.py` hace los dos en `packages/`. Nunca entran las opciones, los registros, los mapas exportados ni archivos del juego; `.gitignore` evita subirlos al repositorio.
* **Actualizar**: cada versión baja la suya (el `.exe`, la portable o el código) y no las mezcla. La portable conserva su Python y las opciones.
* Sin consola, un error al abrir ahora se ve en un cartel y queda en `vtoy_editor_error.txt`.
* README en los tres idiomas con capturas nuevas, las dos descargas y las funciones de las últimas versiones.

## 220. Congelados 2.6: cámara del congelado y puntos por jugador

* **Cámara**: el congelado mira su bloque de hielo desde atrás, a 6 metros, y la gira con el mouse (de 10 grados por debajo a 75 por encima). Se acerca si hay una pared en el medio, no se inclina, y no se mueve con el menú abierto. Los sonidos se oyen según hacia dónde mira. Se apaga en *Reglas*.
* **Arreglado**: el juego no se enteraba de dónde quedaba el congelado (eso lo avisa solo cuando alguien muere), así que su cámara podía girar alrededor de otro lugar del mapa. Vale también con la cámara nueva apagada.
* **Puntos de cada jugador**, apagados (0): por congelar a un rival (a un compañero: se restan) y para cada uno del equipo que gana la ronda. No cambian el límite del mapa, que sigue siendo de rondas.
* Las armas y sus balas quedan como en el juego.
* Todo va en `mp_FreezeTag.dll` (versión 8 del modo), sin otra DLL y sin tocar las del juego. La idea de la cámara y de los puntos por ronda viene de `mp_CGelos.dll`; no hace falta y no conviene usar las dos juntas.

## 221. Congelados sobre un mapa con DLL propia

* Al convertir un mapa DMT cuya DLL no es la del juego (lluvia, nieve, un arma para todos o cualquier otro cambio, también si no lo hizo el editor), Congelados se agrega **sobre esa misma DLL**: el mapa nuevo recibe su `mp_FreezeTag_<mapa>.dll` con todo lo que hacía. La original no se toca, y el resultado dice qué DLL conserva.
* Se reconoce por lo que tiene adentro y no por el nombre: `mp_deathMatchChalet.dll` (mp_dmt_chalet y mp_dmt_jardin) también vale. Si la DLL no se encuentra o es de otro modo, se usa la del juego y se avisa.
* Lo propio se conserva también después, al cambiar las reglas, las armas o el clima en el editor, o al volver a Deathmatch por equipos.
* Si el mapa convertido recibe su propio `.opt`, la lluvia de una DLL ajena lo sigue (el juego la busca por ese nombre).
* El panel de Congelados hace lo mismo con el mapa abierto.

## 222. Caminos para los bots (TOL Revival)

* **Archivo > Caminos para los bots (TOL Revival)...** genera `data/dev/maps/<mapa>.txt`, el archivo con el que `BOTS.DLL` sabe por dónde caminar y dónde están los inicios, las banderas y las zonas de bomba. Es el método de AutoNav (proyecto TOL Revival, de uso libre), escrito de nuevo: da los mismos puntos y tarda unas cinco veces menos.
* Se elige el mapa abierto, un modo, **los que no tienen archivo** o los que se marquen. DM, DMT y CA comparten archivo; los de Congelados tienen el suyo (`CONT_...`).
* Muestra también los que son una copia del archivo de otro mapa (les faltan sus propios inicios y banderas) y los corrige sin cambiar los caminos.
* Salen en `export/bots/maps`, con una imagen de cada uno en `vistas`. Si se pide, van directo al juego (el anterior queda como `.bak`) y al zip del mapa.
* Suma las rutas grabadas jugando (`gravacoes`). Esquiva además los autos y otros objetos sólidos de la escena. Lo que los bots aprenden (`aprendizado`, `exploracao`) no se toca.
* Avisa lo que no se alcanza caminando y los mapas donde se sale del inicio por un salto o una caída: esos necesitan una ruta grabada.
* Los caminos del mapa abierto se ven dibujados en la vista. Código: `vtoy/botnav.py`, `vtoy/app/state_bots.py`.

## 223. Reempaquetar a tiempo, Congelados en un paso y paquete más chico

* **Aviso en la barra de menú**: cuántos archivos cambiados todavía no están en `demo.vpk`, que es lo único que lee el juego. Al pasar el mouse se ven cuáles son; un clic reempaqueta. Se apaga en Configuración.
* **Reempaquetar** deja afuera las copias de seguridad (`.bak`, `.vtoybak`, `.old`, `.tmp`), que el juego no usa; en la carpeta quedan. El `demo.vpk` se reemplaza recién cuando el nuevo está completo: si algo falla, sigue el anterior.
* **Mapas DMT a Congelados**: también hace los caminos para los bots (los del mapa DMT, si los tiene) y, si se pide, reempaqueta al terminar. La imagen del menú se encuentra aunque esté en otra carpeta de `texs` o en `.dds`; si no hay, se dibuja una y se avisa.
* **Paquete de GitHub**: las decoraciones van en un solo `vtoy/assets/xmas.7z`, que el editor abre la primera vez. Son 278 archivos en vez de 779, y pesa 3 MB menos.
* **Bots**: menos avisos falsos (zonas de bomba grandes, mapas con mucho terreno alrededor).

## 224. Congelados 2.7: puntos por rescatar

* **Quien descongela a un compañero suma 1 punto** en la tabla. Se cambia en las reglas de Congelados (0 = no da).
* Lo cobra el que figura en "X rescató a Y": si ayudan dos, el primero que llegó.
* No da puntos rescatar a alguien que congeló un compañero (si no, se podrían sumar sin fin), ni cuando sale solo o porque empezó otra ronda.
* El marcador de los equipos sigue siendo las rondas ganadas.

## 225. Congelados 2.8: rescate que no vuelve a cero y muerte súbita

* **Si el compañero se aleja, el avance se pierde de a poco** (entero, en 5 segundos) en vez de volver a cero. Se cambia en las reglas; con 0 queda como antes.
* **Muerte súbita**, apagada de fábrica: en los últimos segundos de la ronda no se puede rescatar a nadie, y aparece un aviso (el texto se cambia). Necesita el reloj; el editor avisa si dura tanto como la ronda.
* Los puntos por rescatar de la 2.7 se probaron en el juego y funcionan.

## 226. Congelados 2.9: Vértigo

* En Vértigo el juego mata a quien se sale de las azoteas. En Congelados quedaba en el hielo, junto al borde, donde casi nadie llega: ahora **vuelve en un punto de inicio a los 10 segundos** (o cuando lo rescata un compañero que llega).
* Chalet y Jardín usan el mapa de Vértigo pero con una DLL sin esa regla: al convertirlos la conservan (`mp_FreezeTag_<mapa>.dll`). Con la estándar morirían todos al empezar.

## 227. Bots: rutas compartidas y salidas de los inicios

* **Las rutas grabadas sirven para todos los mapas con el mismo piso** (.hm): las de `B_ANDERGUATER` unen también DM, DO y Congelados. Al generar de nuevo un archivo, las rutas que tenía adentro se conservan.
* **Salir de donde se nace**: si un inicio está sobre una plataforma, una cornisa o detrás de un muro bajo, se une al resto con un salto o una caída (hasta 6 m, solo hacia abajo), siempre que no haya pared en el medio.
* Los mapas enormes quedan en 60.000 puntos, los más cercanos a donde se juega (el archivo más grande que se sabe que anda tiene 51.000).
* Avisa cuántos inicios siguen sin salida: esos necesitan una ruta grabada.

## 228. Bots: las rejas fijas son paredes

* **Rejas, vallas y portones que nunca se abren** (`mp_Door` sin animación) cuentan como pared al generar los caminos: antes los bots se iban contra ellas. Las puertas que sí se abren se siguen cruzando.
* Si por ellas se perdiera un inicio o un objetivo, se genera sin ellas y lo avisa. Los inicios que quedan encerrados se avisan: necesitan una ruta grabada.
* **`mp_dm_sala`**: el editor no leía sus 14 puntos de inicio (los guarda con un byte menos). Ahora los muestra y los deja mover; si no se tocan, se guardan igual que estaban.

## 229. Congelados 3.0: los bots saben quién está congelado

* **`BOTS.DLL` (TOL Revival) ya reconoce el modo.** Solo leía la versión interna 7 de `mp_FreezeTag.dll` (Congelados 2.5): con las siguientes escribía "Congelados: ... de outra versao; bots sem leitura do gelo" y los bots no iban a rescatar. La DLL guarda ahora lo que ellos leen (quién está en el hielo, dónde y cuánto le falta) en el mismo lugar que aquella versión, y no cambia aunque cambie el modo.
* **Mapas con reglas propias** (`mp_FreezeTag_<mapa>.dll`): los bots buscan solo `mp_FreezeTag.dll`, así que esas copias la cargan al lado y le pasan los datos. Las dos tienen que estar en la carpeta de las DLL.
* No cambian las reglas ni los textos. Las copias hechas con versiones anteriores hay que hacerlas de nuevo.
* Caminos de los bots: el tope real de `BOTS.DLL` es de 65.000 puntos por mapa; el editor sigue cortando en 60.000, porque ella suma los grabados.

## 230. Congelados 3.1: con bots, los congelados morían de verdad

* **El marcador se reiniciaba, o ganaba un equipo sin que el otro estuviera todo congelado.** `BOTS.DLL` pone su propia función `SendDead` en el servidor, y el modo, al no encontrar la del juego, no enganchaba las suyas. Cada congelado era una muerte de verdad: sumaba al marcador del equipo y podía llegar al límite de rondas y terminar la partida. Ahora se engancha encima de la de los bots, que sigue funcionando.
* **El bloque de hielo ya no se mueve.** Seguía al cuerpo cada décima de segundo, y como es sólido podía meterse en el que estaba descongelando y trabarlo. Ahora lo acompaña hasta que queda quieto (3 décimas; 1,5 segundos como mucho si no cae) y ahí se fija, él y el cuerpo. Recién entonces es sólido.
* Si alguien igual queda metido en un bloque, el bloque lo deja salir.
* Quien cae por una explosión se ve dentro del hielo: antes el bloque quedaba vacío.

## 231. Congelados 3.2: con la protección no se rescata

* **El que recién vuelve no puede descongelar a nadie hasta que se le va la protección** (los 4 segundos con la pistola tachada). Vale para jugadores y bots.
* Se puede volver a permitir en las reglas del modo.

## 232. Congelados 3.3: puntos por congelar

* **Congelar a un rival suma 1 punto** al jugador en la tabla; congelar a un compañero resta 1. Se cambia en las reglas del modo (0 = no da).
* Venía en 0. Hasta la 3.0, con bots, los puntos aparecían igual por el error que se corrigió en la 3.1.
* El marcador de los equipos sigue siendo las rondas ganadas.

## 233. Congelados 3.4: rescatar solo da 2 puntos; entre varios, 1 a cada uno

* **Rescatar a un compañero suma 2 puntos** (antes 1).
* **Si lo rescatan entre dos o más, 1 punto para cada uno.** Cuentan los que están al lado cuando se rompe el hielo; el que todavía tiene la protección, no.
* **El mensaje nombra a dos**: "Pelayo y Marshall rescataron a Ricardito". Si fueron más, igual salen dos; si los nombres no entran en la pantalla, sale el de siempre, con uno. El texto se cambia en las reglas del modo.
* Congelar a un rival sigue en 1. Se cambia en las reglas del modo.

## 234. Congelados 3.5: trabados en el nacimiento, e invisible al explotar

* **Dos jugadores en el mismo nacimiento ya no se traban.** El juego reparte los inicios por turno, sin mirar si hay alguien parado ahí, y dos cuerpos encimados se frenan entre sí. Ahora se atraviesan hasta separarse, y después vuelven a ser sólidos. A los disparos no les cambia nada.
* **Ya no se queda invisible quien explota con la ronda terminada** (F11 también). El juego escondía el cuerpo, pero en ese momento el modo no congela a nadie: seguía jugando sin verse. Ahora se lo ve de nuevo enseguida.

## 235. Congelados 3.6: los botiquines no curan a los congelados

* **Caer al lado de un botiquín ya no evita el hielo.** El juego cura a cualquiera que tenga vida, sin mirar si está congelado. Con 1 de vida al lado de un botiquín, el jugador pasaba a 26 antes de congelarse: seguía jugando, y si había explotado (F11), invisible. Se ve en `mp_cont_dust2`, con botiquines pegados a los nacimientos rojos.
* Quien está en el hielo tampoco levanta botiquines, armas ni balas. Antes podía curarse ahí hasta salir solo.
* Un disparo que llega justo cuando empieza la ronda siguiente ya no deja al jugador a medio congelar.

## 236. Congelados 3.7: rescatar al que se cae, y empujón al formarse el hielo

* **Se puede rescatar a quien muere por la caída** (visto en `mp_cont_aztec`, al tirarse del puente). El modo guardaba el último lugar en el que estuvo vivo, en plena caída: el hielo quedaba en el piso, pero para el rescate estaba casi 2 metros más arriba. Ahora cuenta el lugar donde quedó el hielo. Lo mismo para quien recibe un disparo en el aire.
* Quien se congela sobre la cabeza de otro baja al piso, y al que queda sobre una caja se lo puede rescatar desde abajo (hasta 2,6 m).
* **El hielo empuja al que está a menos de un metro** cuando se forma, hacia afuera y solo si ahí hay piso y nada en el medio. Si no hay lugar, puede salir caminando.
* A los bots no se los puede empujar (los mueve `BOTS.DLL`): el bloque no es sólido mientras haya uno adentro. Antes eso valía solo para el jugador de esa PC.
* Probado en el juego: el empujón, los nacimientos (3.5), los botiquines (3.6) y el rescate después de una caída.

## 237. Congelados 3.8: el menú de opciones estando congelado

* **La configuración del jugador muestra otra vez el personaje y las armas** si se abre estando en el hielo: en esos cuadros se veía el mapa. El menú tiene su propia cámara, y la del congelado volvía a ponerse como la activa. Ahora espera a que el menú se cierre, también si congelan al jugador con el menú ya abierto.

## 238. Actualizar todas las copias de Congelados, revisar antes de jugar y reglas avanzadas (v1.0.85)

* **Archivo > Actualizar todas las copias de Congelados (juego y servidor)**: busca en las dos carpetas de DLL todas las que juegan Congelados, con cualquier nombre, y pone al día las viejas. Cada una conserva sus reglas y lo que tenía la DLL de la que se hizo (chalet, jardin, rifle_india…). La que estaba queda en `vtoy_dlls/replaced`. Las de un editor más nuevo no se tocan. Si no se sabe de qué DLL se hizo una, lo dice.
* **Archivo > Revisar antes de jugar**: por cada mapa, las DLL que no están en la carpeta del juego, el `.opt` o `.hm` que falta, el archivo de los bots (solo si el juego los tiene), la imagen del menú y la línea en `scenes.txt`. También las copias viejas de Congelados, los cambios sin reempaquetar y las copias `.bak` que quedaron adentro de `demo.vpk`. Cada cosa con su botón. "No revisar este" deja afuera los mapas a medio hacer.
* **Reglas de Congelados**: a la vista quedan el reloj, las rondas y los puntos; las otras 11 están en "Avanzadas", que dice cuántas se cambiaron. No se sacó ninguna. "Si se aleja…" y "el que recién vuelve…" tenían el mismo identificador interno.
* Las rutas de los bots se graban con `gravar_proprio=1` en `data/dev/bots_servidor.ini` (la ventana todavía nombraba el ajuste anterior).
* `mp_dm_missmarbella` y `mp_dm_sala`: los botiquines guardados a la altura del piso. Es solo prolijidad: el juego los apoya solo en el piso al cargar el mapa, así que se ven igual que antes.

## 239. Jugar revisa el mapa, y botiquines de Chino y Museo (v1.0.86)

* **Guardar, empaquetar y jugar** revisa antes el mapa abierto. Si falta algo sin lo cual no abre o no se juega (el `.opt`, el `.hm` o una DLL en la carpeta del juego), lo guarda, dice qué falta y no abre el juego. Se puede elegir "Jugar igual". Si no falta nada, no aparece ningún aviso.
* **Un mapa repetido en `scenes.txt` ya no se marca como problema**: sirve para tenerlo primero en el menú del juego.
* `mp_do_chino`: los 19 botiquines estaban en el centro del mapa (0, 0, 0), así viene en el juego. Ahora están donde los tiene `mp_do_madrid`, que usa el mismo piso.
* La altura a la que está guardado un botiquín no importa mientras tenga piso abajo: `mp_salud.dll` y `mp_botikin.dll` buscan el piso al cargar y lo dejan a 0,5 m. Los que en el editor parecen flotar (Madrid, Museo) en el juego están en el suelo.
* `mp_dm_missmarbella`: imagen para el menú del juego.

## 240. Clima: nieve realista, textura a elección, más sonidos y panel separado (v1.0.87)

* **Panel de Clima** (Herramientas del mapa > Jugabilidad): tres casillas, **Lluvia**, **Tormenta** y **Nieve**, de a una. Se ven solo las opciones de la elegida; sin ninguna, *Aplicar* saca el clima. Cada una tiene sus botones de ajuste rápido (Llovizna, Lluvia, Aguacero / Tormenta lejana, Tormenta fuerte / Nevada suave, Nevada, Copos grandes, Nieve moderada, Ventisca). Las pruebas (registro, gota del juego) quedaron en "Si algo falla".
* **Mostrarlo en la vista**: la nieve se ve en la vista 3D con la textura, el tamaño, la cantidad, la velocidad y el viento elegidos, antes de aplicar. La lluvia, con la cantidad.
* **Textura de la nieve**: cuatro realistas de 512 × 512 (`tools/snow/make_real_flakes.py`): copos sueltos, grandes y húmedos, fina como polvo y desenfocada. Son racimos de cristales chicos, rotos e inclinados, que dejan pasar luz, como los copos de verdad. Siguen los cristales dibujados. También una imagen propia (.png, .jpg, .dds, .tex o una textura del juego): un copo, o cuatro en 2 × 2; si no tiene transparencia, se le saca el fondo. Se guarda como `texs/vtoy_copos_mio_<nombre>.tex` y va en el zip.
* **Tamaño de los copos**: de 2 a 30 cm (antes fijo en 8).
* **Sonidos de nieve**, seis más: noche quieta, ramas que crujen, nieve arrastrada, granizo fino, ventana entreabierta y viento de montaña (14 en total).
* **Sonidos de lluvia**, siete: llovizna, pareja, aguacero, sobre chapa, sobre árboles, con viento, goteo y charcos. **Truenos**: tres cercanos y tres lejanos, juntos o por separado. Los del juego siguen siendo los de siempre si no se cambia nada. Todos se escuchan en el editor con su volumen. Son estéreo, hechos por el editor (`vtoy/weather_sounds.py`) y con el mismo nivel que los del juego (los truenos, más fuertes).
* La DLL del mapa conserva la textura, el tamaño y los sonidos cuando se rehace por las armas o las zonas de bomba.
* Mapa: `mp_b_marb_navidad-1.6.zip`, con los copos reales y todo lo demás igual a la 1.5.

## 241. Clima: aviso si falta reempaquetar, y el botón de bots del menú (v1.0.88)

* **Rayitas en vez de copos** (visto en video con la 1.6 de `mp_b_marb_navidad`): la DLL pedía la textura nueva y no estaba en `demo.vpk`, así que el juego usaba la gota de lluvia. El panel de Clima ahora dice qué archivos del clima (textura, sonidos) todavía no están en `demo.vpk`, con el botón para reempaquetar. También lo dice "Revisar antes de jugar", mapa por mapa.
* **Menú del juego (`Main.dll`, entrega aparte):** con los bots apagados entraban igual. `BOTS.DLL` toma la cantidad que escribe el menú sin mirar el botón. Ahora, con el botón apagado, el menú no le pasa la cantidad y no entra ninguno; el número elegido se conserva. `BOTS.DLL` no se modifica.

## 242. Tormenta de arena, lluvia con imagen propia y vista previa del clima (v1.0.89)

* **Tormenta de arena** (cuarta casilla del panel de Clima): tierra o arena que cruza el mapa **de costado**, no desde el cielo. Usa el código de la nieve (`tools/snow/flakes.c`): puñados de granos acostados en el sentido del viento y, entre ellos, nubes de polvo 9 veces más grandes que giran despacio. No se ve bajo techo. Se eligen velocidad, costado del que viene, cantidad, densidad de las nubes, tamaño y pausas. Sin truenos ni relámpagos.
  * Seis imágenes: tierra marrón, arena del desierto, tierra colorada, polvo claro, polvo con pajas y hojas secas, ceniza. También una propia.
  * Ocho sonidos: viento con arena, ráfagas, granos que golpean, tormenta fuerte, aullido entre casas, dunas, cañón y pueblo vacío.
  * Ajustes rápidos: Polvo en el aire, Viento con tierra, Pueblo vacío, Tormenta de arena, Tormenta de arena fuerte.
  * **Bruma**: un botón pone la niebla del mapa con el color de la arena, a la distancia elegida.
* **Lluvia y tormenta con imagen propia**: además de la gota del juego, seis imágenes (real, líneas finas, gruesas, gotas redondas, cortina de agua, granizo) o una propia. Con ellas se eligen ancho, largo, velocidad, viento, costado y pausas. Las gotas se dibujan inclinadas según cómo caen y se ven en toda la pantalla. Los truenos, los relámpagos y el sonido siguen igual. Con "la gota del juego" no cambia nada respecto de antes.
* **Más sonidos de lluvia**: diluvio, contra una ventana, canaleta, oída desde adentro y granizo (12 en total). **Más truenos**: tres secos y tres de retumbo largo, solos o mezclados.
* **Vista previa**: "verlo en la vista 3D" muestra lluvia, tormenta, nieve y arena con la imagen, el tamaño, la velocidad y el viento elegidos, mientras el panel está abierto. Con Ver → "Vista previa del clima" se ve siempre, con el clima que ya tiene la DLL del mapa.
* Nieve: también se elige de qué costado viene el viento.
* Elegir una imagen en el panel ya no la escribe en `texs/`: solo queda la que se aplica.
* **Mapas de CS: escaleras de mano.** La escalera invisible que las reemplaza medía siempre 25 cm por escalón y podía atravesar una pared y tapar un pasillo. Ahora se ajusta al lugar que hay, termina en el piso que rodea la trampilla (y sigue a la azotea si la escalera sigue), y se puede pasar caminando por al lado.
* Mapa: `mp_dmt_westwood-1.0.zip` (de_westwood de CS 1.6, DMT, 16 contra 16).

## 243. La lluvia y la tormenta del juego, con un botón (v1.0.90)

* Panel de Clima: en Lluvia, el botón **La lluvia del juego**; en Tormenta, **La tormenta del juego**. Ponen todo como en la Marbella original: la gota del juego, todas las gotas, las salpicaduras, y la lluvia y los truenos del juego al 100 %. Con cualquiera de los otros botones se cambiaba la imagen y no había uno para volver.
* La gota del juego se ve en el panel y en la vista 3D con su textura (`gota_lluvia.tex`), su tamaño y su velocidad; antes eran rayitas.

## 244. Rayos que caen en el mapa, y la lluvia bien puesta en los mapas lejos del centro (v1.0.91)

* **Rayos que caen** (panel de Clima, en Tormenta; viene sin tildar): cada tanto cae un rayo en el piso, a cielo abierto. Un segundo de chispas en el lugar, con su ruido, después el rayo con ramas, un destello, el trueno (llega más tarde cuanto más lejos se está) y una marca quemada que humea unos segundos y se va borrando.
  * Se eligen cada cuántos segundos (mínimo y máximo), qué parte cae cerca de alguien que está afuera, si quema o solo se ve, hasta cuántos metros mata y hasta cuántos saca algo de vida.
  * El alcanzado muere como con el lanzallamas (el cuerpo quemado del juego). Nadie gana un punto y a él no se le resta. Bajo techo no le pasa nada a nadie: el rayo pega en el techo.
  * **Todos ven el mismo rayo**: el servidor elige el lugar y lo manda a todos con un mensaje del juego que nada usaba (`Servidor::SendBallMsg`). Con esos mismos números cada PC dibuja el mismo rayo.
  * Solo cambia la DLL del modo de ese mapa (y su copia de servidor). Una imagen y dos sonidos nuevos (`vtoy_rayo.tex`, `vtoy_rayo_aviso.ogg`, `vtoy_rayo_cae.ogg`) van en el zip del mapa; si no están en `demo.vpk` no se dibuja nada y el juego sigue. "Revisar antes de jugar" lo avisa.
  * Sirve en DM, DMT, bandera, DO y Carrera Armada. En Congelados todavía no. Se conserva cuando la DLL se rehace por las armas o las zonas de bomba.
  * Código: `tools/bolt/bolt.c` → `vtoy/assets/bolt.bin`, `vtoy/lightning.py`; `tests/test_lightning.py` lo hace correr en un juego simulado de dos PC.
* **Lluvia adentro de las casas en mapas lejos del centro del mundo**: el juego solo sabe dónde están los techos en 300 × 300 m alrededor del punto 0, 0. En un mapa que está afuera de ese cuadrado (Chalets está entre 110 y 350 m) la lluvia atravesaba los techos. Ahora la lluvia y la nieve se ponen encima del mapa, del tamaño que haga falta. En los mapas que ya entraban no cambia nada; en los otros hay que aplicar el clima de nuevo.
* **Copia de servidor con clima y Congelados a la vez**: quedaba pidiendo una función que el servidor dedicado no tiene (`GetWorkPack`), y no podía cargarla. Lo mismo hubiera pasado con clima y rayos. Corregido: hay que exportar de nuevo el mapa.
* "Aspecto de tormenta" ya no marca el mapa (`.opt`) como cambiado: solo toca la escena.
* Mapa: `mp_dmt_chalets_lluvia-1.0.zip`, una escena nueva que usa el `.opt` y el `.hm` de `mp_dmt_chalets` sin tocarlos.

## 245. Rayos en Congelados, "Probar un rayo", y la lluvia sin mirar la cámara inicial (v1.0.92)

* **Rayos en Congelados**: el alcanzado no muere, queda en el bloque de hielo; un compañero lo rescata como siempre. Nadie gana un punto por congelarlo. La DLL conserva los rayos al cambiar las reglas, las armas o el clima, y también con el botón que actualiza las copias de Congelados. El código de los rayos va encima del de Congelados y se saca aparte.
* **"Probar un rayo"** (Clima, en Tormenta): cae uno delante de la cámara de la vista 3D, con el aviso, el destello, el trueno y la marca. Es el mismo dibujo que hace la DLL (`vtoy/boltview.py`; una prueba los compara punto por punto). No cambia nada del mapa.
* **Lejos de los inicios (metros)**: ningún rayo cae más cerca que eso de un punto de aparición; de fábrica, 6 m. 0 = en cualquier lado.
* **Corregido (de la v1.0.91)**: el lugar de la lluvia en los mapas lejos del centro se calculaba contando también la cámara inicial. En `mp_dm_missmarbella`, que la tiene a 3,5 km, la lluvia quedaba en cualquier parte. Ahora cuentan los puntos de inicio y lo que haya cerca de ellos.
* Mapa: `mp_dmt_chalets_lluvia-1.1.zip`, igual a la 1.0 con la DLL nueva.

## 246. Los bots saben quién está congelado también en los mapas con clima (v1.0.93)

* **Corregido, en el código de Congelados (versión interna 21)**: `BOTS.DLL` lee quién está en el hielo en un lugar fijo de `mp_FreezeTag.dll`. Un mapa con lluvia, nieve o arena tiene su propia copia (`mp_FreezeTag_<mapa>.dll`), que carga aquella al lado para escribirle los datos; con el clima adelante los buscaba 12 KB más allá, no reconocía la DLL y no escribía nada. Los bots jugaban sin saber quién estaba congelado y no iban a rescatar. `BOTS.DLL` no se toca.
* **Corregido: "Actualizar todas las copias de Congelados" rompía las copias con clima** (v1.0.85 a v1.0.92). Al rehacer la DLL tomaba la lista de funciones del juego y no la del clima, que quedaba sin 7 de las suyas: ese mapa podía cerrar el juego al cargar. Ahora la toma bien, y al pasar el botón de nuevo arregla también las que quedaron rotas.
* **El zip de esos mapas trae ahora las dos DLL**, `mp_FreezeTag_<mapa>.dll` y `mp_FreezeTag.dll`, también en `serverdll`. Al instalar queda siempre la más nueva.
* *Revisar antes de jugar* avisa cuando a un mapa así le falta `mp_FreezeTag.dll` en la carpeta del juego.
* Las copias que ya están hechas se ponen al día con el botón que actualiza las copias de Congelados: conservan sus reglas, su clima, sus armas y sus rayos.

**No probado en el juego.**

## 247. El rayo se ve aunque falte su imagen en demo.vpk (v1.0.94)

* **Corregido: el rayo pegaba pero no se veía** (código de los rayos, versión interna 3). Si `texs\vtoy_rayo.tex` no estaba en `demo.vpk` no se dibujaba nada: ni las chispas, ni la descarga, ni la marca del piso. Ahora, en ese caso, se dibuja todo con `HUMO-03.tex`, un humo que cargan los jugadores del juego. Con su imagen se sigue viendo como antes. Los sonidos (`vtoy_rayo_aviso.ogg` y `vtoy_rayo_cae.ogg`) solo se oyen si están en `demo.vpk`.
* Un rayo avisado dos veces a la misma PC cuenta como uno solo.
* Para buscar fallas, `lightning.patch(..., notes=True)` hace una copia que anota en `vtoy_rayo.txt` lo que hacen los rayos. Las copias del editor no anotan nada.
* Los mapas con rayos hechos antes se ponen al día aplicando otra vez el clima y exportando.

**Probado en el juego** (el rayo se ve, en `mp_dmt_chalets_lluvia`).

## 248. Más opciones para los rayos (v1.0.95)

* En **Clima**, con **Tormenta** y **Rayos que caen en el mapa**, cuatro opciones que antes eran fijas: **segundos hasta el primero de la partida** (de fábrica 8), **segundos de chispas antes de que caiga** (1), **segundos que dura la marca quemada** (40) y **vida que saca sin matar, como mucho** (60).
* Se ven como mucho 8 marcas a la vez: con una nueva se va la más vieja.
* "Probar un rayo" usa el aviso y la marca elegidos (la marca, hasta 20 segundos). El código de los rayos no cambió.

**No probado en el juego.**

## 249. Rayos sin chispas de aviso (v1.0.96)

* En **Clima > Tormenta > Rayos que caen en el mapa**: **chispas en el lugar donde va a caer** (viene tildado, como hasta ahora). Sin tildar no se ve nada en el piso antes del rayo: solo se oye su ruido, que viene de ese lugar. El ruido necesita `vtoy_rayo_aviso.ogg` en `demo.vpk` (`hqwavs` y `lqwavs`); sin él, el rayo cae sin ningún aviso.
* **segundos de chispas antes de que caiga** se llama ahora **segundos de aviso antes de que caiga**: vale con chispas o sin ellas.
* "Probar un rayo" lo muestra igual. Código de los rayos: versión interna 4.
* Mapa: `mp_dmt_chalets_lluvia-1.4.zip`, sin chispas.

**No probado en el juego.**

## 250. El rayo que da de lleno mata en el acto (v1.0.97)

Visto en un video de `mp_dmt_chalets_lluvia`: un rayo que se veía encima del jugador le bajó la vida de a poco (100, 61, 23, 0) y la muerte contó como suicidio.

* **Mata en el acto hasta 2,5 metros** (antes 1,5) y **saca vida hasta 5** (antes 4). Ese rayo había caído a unos 2,4 metros: se ve encima, pero quedaba fuera del círculo que mata.
* **Corregido: a los de alrededor les sacaba cuatro veces lo elegido.** El juego deja prendido fuego al que recibe daño de fuego (`mp_LLama`) y repite el golpe a los 1, 2 y 3 segundos. Ahora los cuatro golpes juntos suman lo que dice **vida que saca sin matar, como mucho**, y nunca le sacan el último punto: el rayo solo mata al que está dentro del círculo.
* Esas muertes atrasadas contaban como suicidio y le restaban un punto al equipo. Ya no pasan.
* Las DLL hechas antes conservan sus distancias (1,5 y 4 metros si no se cambiaron) hasta que se aplique el clima con otras. Código de los rayos: versión interna 5.
* Mapa: `mp_dmt_chalets_lluvia-1.5.zip`.

**No probado en el juego.**

## 251. Tornados, del F1 al F5 (v1.0.98)

En **Clima**, aparte de los rayos: **Tornado**. Va con cualquier clima o sin ninguno, con rayos o sin ellos, en DM, DMT, banderas, DO, Congelados y Carrera Armada. Al aplicar el clima queda en la DLL propia del mapa; ninguna DLL del juego cambia.

* **Qué hace.** Nace en la zona donde se juega, la recorre un rato y se va. Al que está cerca lo arrastra, lo levanta, lo hace girar y lo tira en otro lado. No agarra a nadie bajo techo, en los primeros 4 segundos después de reaparecer ni en los 3 después de soltarlo. A los bots no les hace nada.
* **Fuerza**, con su ancho, alcance, altura y sonido:

| | Ancho | Arrastra desde | Qué hace |
|---|---|---|---|
| F1 | 3 m | 3 m | Levanta un poco y suelta cerca; la caída no hace daño |
| F2 | 5 m | 5 m | Hasta unos 4 m de alto; la caída casi no hace daño |
| F3 | 8 m | 8 m | Varias vueltas, hasta 8 m de alto, tira lejos; la caída saca unos 40 |
| F4 | 12 m | 12 m | Hasta unos 13 m de alto; la caída saca la mitad de la vida o más |
| F5 | 18 m | 20 m | Cruza el mapa a más de 15 m de alto; la caída casi siempre mata |

* **Al azar.** Con varias fuerzas tildadas, cada vez sale una de ellas; **cualquiera, al azar** tilda las cinco. Lo mismo con las texturas: tierra y polvo, nube, arena, agua, nieve. Todos los jugadores ven el mismo.
* **Cada tanto o siempre**, segundos sin tornado (de fábrica 120 a 180), segundos hasta el primero, segundos que dura (40) y **la caída saca vida, según la altura**.
* **Probar un tornado** muestra uno delante de la cámara en la vista 3D, con su sonido.
* Sus texturas (`vtoy_tornado*.tex`) y sonidos (`vtoy_tornado*.ogg`) van con el zip del mapa, solo los que usa. Hay que reempaquetar `demo.vpk`.
* **Cómo funciona.** El servidor manda el lugar donde nace con el mismo mensaje de los rayos (4 bytes que el juego no usa) y su último bit prendido; de ese lugar sale lo demás (fuerza, textura, camino), igual en cada PC. Cada PC mueve a su propio jugador con la caída del juego (`CTorrente`): su velocidad en el aire y la altura desde donde cae. A los otros se les avisa con el mensaje de caída del juego. Código: `tools/bolt/tornado.c`, versión interna 7.
* Mapa: `mp_dmt_chalets_lluvia-1.8.zip`, con los rayos de antes y las cinco fuerzas al azar.

**Probado en el juego:** el F3 de tierra (`mp_dmt_chalets_lluvia-1.7.zip`): se ve, se oye y lleva al jugador a otro lado. **No probado en el juego:** las otras fuerzas y texturas, el azar y las opciones del editor.

## 252. Un mapa renombrado conserva su clima (v1.0.99)

* **Corregido: al guardar un mapa con otro nombre se perdía su clima.** La escena seguía con la DLL del nombre viejo, que solo llueve en el mapa viejo: con el nombre nuevo no había lluvia, nieve ni tormenta (el editor lo avisaba con "contiene el nombre viejo"). Ahora la DLL propia del mapa se hace también con el nombre nuevo, con su lluvia o nieve, sus rayos y su tornado como estaban, en DM, DMT, banderas, DO, Congelados y Carrera Armada. La del nombre viejo no se toca.
* Mapa: `mp_dmt_chalets_lluvia` pasa a llamarse `mp_dmt_chalets_clima` (`mp_dmt_chalets_clima-1.9.zip`), con todos sus archivos propios con el nombre nuevo y otra vista previa: el mapa desde más arriba, con un rayo y un tornado.

**No probado en el juego.**

## 253. Hasta tres tornados al mismo tiempo (v1.0.100, salió como v1.1.0)

* En **Clima > Tornado > Al mismo tiempo**: **% de las veces que salen dos juntos** y **% de las veces que salen tres juntos**; el resto de las veces sale uno (de fábrica, siempre uno). Se decide al azar cada vez, igual para todos los jugadores.
* Cada uno tiene su fuerza, su textura, su camino y su sonido. Nacen con unos segundos de diferencia y nunca pasan uno por encima de otro. En un mapa muy chico, si no hay lugar, salen menos.
* **Probar un tornado** muestra uno, dos o tres según esas probabilidades.
* Código de los tornados: versión interna 8. Las DLL hechas antes siguen con uno solo hasta que se vuelva a aplicar el clima.
* Mapa: `mp_dmt_chalets_clima-2.0.zip`: uno el 50 % de las veces, dos el 30 % y tres el 20 %.

**No probado en el juego.**

## 254. El tornado gigante (v1.0.101, salió como v1.1.1)

* En **Clima > Tornado**: **% de que sea el gigante (el triple del F5)**. Cada tornado que nace tiene esa probabilidad de ser el gigante en vez de una de las fuerzas tildadas. En un mapa sin tornado el panel propone 10 %; en 0 no sale nunca.
* 54 metros de ancho (el F5, 18), arrastra desde 60 (20), levanta a más de 25 metros y la caída mata. Tiene su propio sonido (`vtoy_tornado_gigante.ogg`: hay que reempaquetar `demo.vpk`).
* **Probar el gigante** lo muestra en la vista 3D.
* El servidor elige primero la fuerza y después le busca lugar: antes los más grandes salían un poco menos, porque encontraban lugar menos veces. En un mapa chico el gigante puede no entrar: entonces sale uno común.
* Lo que queda más lejos de lo que el juego dibuja se borra de a poco, no se corta.
* Código de los tornados: versión interna 9. Las DLL hechas antes siguen como estaban.
* Mapa: `mp_dmt_chalets_clima-2.1.zip`, con 10 % de gigante.

**No probado en el juego.**

## 255. El tornado también agarra a los bots (v1.0.102)

* **Los tornados levantan, hacen girar y tiran a los bots**, con todas las fuerzas y también el gigante. Si la caída los mata, reaparecen como siempre; si no, siguen jugando desde donde cayeron, con la vida que les quedó. Bajo techo no los agarra.
* **Los rayos ya les pegaban**: el servidor mira a todos los jugadores, y los bots son jugadores para él. No hubo que cambiar nada.
* **`BOTS.DLL` no se toca.** Los bots juegan como clientes metidos en el servidor. Mientras uno está en el aire, el servidor repite el mensaje de caída del juego, y así nadie hace caso de la posición que manda el bot; antes de que toque el piso, le manda solo a él el mensaje de aparición del juego, con el lugar donde cae.
* Lo que no hace: no los arrastra caminando (los agarra de golpe, desde un poco más lejos que a un jugador), y en el aire el bot puede seguir disparando desde donde estaba. Al caer vuelve a elegir arma, como cuando aparece.
* Dos tornados al mismo tiempo se controlan cada segundo, no cada dos: muy de vez en cuando se podían cruzar.
* Código de los rayos y tornados: versión interna 10. Las DLL hechas antes siguen como estaban hasta que se vuelva a aplicar el clima.
* La numeración sigue como 1.0.x: la v1.1.0 y la v1.1.1 son la 1.0.100 y la 1.0.101.
* Mapa: `mp_dmt_chalets_clima-2.2.zip`; cambian solamente las dos DLL.

**No probado en el juego.**

## 256. Dos tornados que se chocan hacen uno más fuerte (v1.0.103)

* En **Clima > Tornado > Al mismo tiempo**: **% de las veces que dos que salen juntos se chocan y se hace uno más fuerte**. En 0 nunca se cruzan, como antes. En un mapa sin tornado el panel propone 50 %; hace falta que salgan dos o tres juntos.
* **Cómo es.** Los dos van uno hacia el otro. El más fuerte se traga al otro, que le da vueltas y se deshace, y en 3 segundos crece a la fuerza siguiente a la mayor de las dos: F1 + F1 = F2, F3 + F2 = F4, F5 + cualquiera = el gigante. Cambia también su sonido, lo que arrastra, lo que levanta y el daño de la caída.
* El jugador o el bot que venía girando en el más débil sigue en el que queda.
* Cada vez que salen juntos hay un choque como mucho. Si en el mapa no hay lugar para que se encuentren, sale como siempre.
* **Probar un choque** lo muestra en la vista 3D.
* **Cómo funciona.** El servidor busca para el segundo un lugar cuyo camino se encuentre con el del primero y, cuando están cerca, lo avisa a todos con el mismo mensaje de siempre: en todas las PC se unen los mismos dos, a la vez.
* Un bot que cae sin hacerse daño conserva la cuenta de la vida que tenía (antes, él se creía con 100).
* El zip del mapa lleva también el sonido de las fuerzas a las que puede llegar.
* Código de los rayos y tornados: versión interna 11. Las DLL hechas antes siguen como estaban hasta que se vuelva a aplicar el clima.
* Mapa: `mp_dmt_chalets_clima` pasa a llamarse `mp_dmt_chalestorm` (`mp_dmt_chalestorm-2.3.zip`), con 75 % de choques cuando salen juntos.

**No probado en el juego.**

## 257. Panel de clima más corto, sirena, y el que entra tarde ve el tornado (v1.0.104)

* **Corregido: el que entraba a la partida con un tornado en marcha no lo veía** ni lo arrastraba, hasta el siguiente. Ahora el servidor repite cada tanto dónde está cada uno (cada 1,25 s con los 40 s de fábrica), y el que entra lo ve en el mismo lugar que los demás, también si ya creció por un choque.
* **Panel de clima.** Arriba, el clima tildado y tres botones que ponen todo de una vez: **Suave** (liviano, sin rayos ni tornado), **Normal** (la tormenta con sus rayos) y **Extremo** (al máximo, con rayos seguidos en la tormenta y tornados con cualquier clima). Las opciones de la lluvia, los rayos y el tornado, la DLL de modo y las pruebas quedan plegadas abajo.
* **Una sirena antes de que llegue** el tornado (**Clima > Opciones del tornado**), de 3 a 30 segundos antes. Se oye en todo el mapa; si salen varios juntos suena una vez. De fábrica está apagada. Sonido propio: `vtoy_sirena.ogg`, que va en el zip solo si está tildada.
* **El gigante arrastra desde 40 metros**, no desde 60. Su tamaño, la altura y el daño son los mismos.
* **Textos sin traducir: ninguno.** Había 388 en la lista: 283 se tradujeron al español y al portugués, y los otros 105 no son textos para traducir (nombres internos, y la ficha del zip, que va siempre en español). Además, 17 mensajes que ya estaban traducidos salían mitad en inglés.
* Los bots siguen como estaban.
* Código de los rayos y tornados: versión interna 12. Las DLL hechas antes siguen como estaban hasta que se vuelva a aplicar el clima.
* Mapa: `mp_dmt_chalestorm-2.4.zip`, sin sirena; cambian solamente las dos DLL.

**No probado en el juego.**

## 258. Clima en varios mapas de una vez (v1.0.105)

* **Clima > Ponerlo en varios mapas...** (y **Archivo > Clima en varios mapas...**): el clima del panel, con sus rayos y su tornado, en todos los mapas que se tilden, sin abrirlos. Hay botones para tildar todos, ninguno o los de un modo (DM, DMT, B, DO, CONT).
* **En una copia de cada mapa** (de fábrica): `mp_dmt_garaje` queda como está y al lado aparece `mp_dmt_garaje_clima`, con el mismo `.opt` y `.hm`, su imagen del menú y su propia DLL. El agregado del nombre se puede cambiar. Si se repite con otro clima, la copia hecha antes recibe el nuevo; un mapa que ya se llamaba así no se toca.
* **O en los mismos mapas**: solo cambia el `.scn`, que queda como estaba en un `.bak`.
* Además, si se quiere: el cielo de tormenta y la niebla oscura (o la bruma de la arena), la línea en `scenes.txt`, los caminos de los bots, las DLL en la carpeta del juego, el zip de cada mapa y reempaquetar `demo.vpk` al terminar.
* Un mapa que falla no frena a los demás, y la ventana dice por qué: no está la DLL de su modo, es el que está abierto, juega Carrera Armada, o el nombre con el agregado pasa de 23 letras (`mp_dmt_anderguater_clima`: con `_agua`, por ejemplo, entra).
* Controlado con 83 mapas a la vez (DM, DMT, banderas y Destruir el objetivo): los originales quedaron iguales, byte por byte.

**No probado en el juego.**

## 259. Importar las ParedT.nfo de otro mapa (v1.0.106)

* **Objetos > Importar ParedT.nfo (paredes) de otro mapa...**: trae al mapa abierto las paredes invisibles de otro, en el mismo lugar, con su tamaño, su giro y su tipo de módulo (`mp_Cosa`, `mp_Door` o `RenderNFO`). La lista muestra solo los mapas que tienen, con cuántas; también se puede elegir un archivo `.scn` de cualquier carpeta.
* Las que ya están no se repiten. Con la opción tildada, entran en lugar de las que tiene el mapa abierto.
* Si un mapa no tiene ninguna guardada, lo dice. Al importar se prende **Mostrar ParedT.nfo (pared)** para que se vean.
* Antes solo se podían copiar por tipo de módulo (**Copiar módulos de otro mapa**), mezcladas con las otras cosas del mismo tipo.

**No probado en el juego.**
