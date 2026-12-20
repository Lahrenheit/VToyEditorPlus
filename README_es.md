# <img src="https://raw.githubusercontent.com/Lahrenheit/VToyEditorPlus/refs/heads/master/vtoy.png" width="50" height="50"/> VToyEditor Plus+

![Stars](https://img.shields.io/github/stars/Lahrenheit/vtoyeditorplus?style=flat&label=Stars&color=ff69b4) ![Forks](https://img.shields.io/github/forks/Lahrenheit/vtoyeditorplus?style=flat&label=Forks&color=orange) ![Watchers](https://img.shields.io/github/watchers/Lahrenheit/vtoyeditorplus?style=flat&label=Watchers&color=blue)
![Tamaño del repo](https://img.shields.io/github/repo-size/Lahrenheit/vtoyeditorplus?style=flat) ![Última versión](https://img.shields.io/github/v/release/Lahrenheit/vtoyeditorplus?style=flat&color=success)
![Descargas totales](https://img.shields.io/github/downloads/Lahrenheit/vtoyeditorplus/total?style=flat&color=blue) [![Donate](https://tinyurl.com/2fjj49ru)](http://tinyurl.com/lahrenheit)

[English](README_en.md) · **Español** · [Português](README_pt.md)

Editor de mapas y escenas para **Torrente Online** (motor de Virtual Toys). Está basado en el VToyEditor de Patoke y lo hace **Lahrenheit**.

- 📘 **Manual (PDF):** [docs/Manual_VToyEditorPlus_es.pdf](docs/Manual_VToyEditorPlus_es.pdf). Tiene un índice con enlaces y cubre todas las funciones, con la creación de un mapa paso a paso. También está en el editor: *Ayuda → Manual (PDF)*.
- 🗒️ **Historial técnico de cada cambio:** [docs/CHANGELOG.md](docs/CHANGELOG.md)
- ⬇️ **Descargas y versiones nuevas:** https://github.com/Lahrenheit/VToyEditorPlus/releases

---

## Qué hace

### Archivos del juego
- **Abre y guarda todos los archivos del juego**, byte a byte:
  - `demo.vpk`;
  - escenas `.scn` y mapas `.opt`;
  - colisión del piso `.hm`;
  - modelos `.nfo`, animaciones `.key` y texturas `.tex`.
- **Muestra el mapa en 3D** y deja editar todo lo que tiene:
  - módulos (puntos de inicio, botiquines, banderas, bombas, autos, puertas…);
  - props, mallas, luces, decals, niebla, cielo y música.
- **Todo cambio se deshace** con Ctrl+Z.
  - Deshacer no toca la niebla, el cielo ni los planos de cámara: esos cambios son pasos propios.

### Mapas nuevos
Se crean de tres formas:
- **desde cero**: suelo y paredes, en cualquier modo de juego;
- **desde Counter-Strike 1.6**: `.bsp` / `.rmf`, con sus texturas (`.wad`), colisión, puntos de inicio, sitios de bomba y la luz de CS;
- **desde Torrente, el juego**: modelos, mapas y escenas enteras, convertidos a Online.

### Modos de juego
Trae los 5 modos:
- Deathmatch (DM) y Deathmatch por equipos (DMT);
- Capturar la bandera (B);
- Destruir el objetivo (DO, con sitios A y B);
- Carrera Armada (CA, `mp_CarreraArmada.dll`).

Por mapa se puede elegir:
- las armas;
- el tiempo de reaparición de los botiquines;
- el clima: lluvia (con su cantidad) o tormenta, y **nieve** (sin el sonido de la lluvia).

### Herramientas para construir
- Formas y sólidos con colisión, recorridos, pincel de objetos y medir.
- Editar colisión, pintar caras, importar OBJ y piezas reutilizables.
- **Mallas del mapa colocadas** (escaleras, rampas…): se pueden mover, girar y escalar después, y la colisión `.hm` las sigue.
- **Alias** para mallas, luces, decals y módulos, y un buscador por alias.
- **Ocultar todo / mostrar todo**, igual que bloquear todo / desbloquear todo.

### Texturas (menú *Texturas*)
- Reemplazar una textura de la escena por un PNG, o exportarla como PNG.
- Exportar todas las texturas del mapa como PNG a una carpeta.
- Importar una carpeta de PNG que reemplazan las texturas del mismo nombre (texturas HD).
- Conversor de imágenes: tex / dds / png / jpg / bmp / tga.
- Repetición de una textura (cada 32, 64, 128, 256… cm).
- Poner una imagen (.png / .tex / .dds) sobre una pared: grafitis, carteles, cuadros.
- **Luz automática (lightmaps):**
  - sombras del sol y la luz de las lámparas del mapa, con sus sombras;
  - se agrega sobre la luz que el juego ya le da al mapa;
  - se saca con un botón o con Ctrl+Z.

### Objetos (menú *Objetos*)
- **Decoraciones de temporada**, cada una con su modelo `.nfo` y sus texturas:
  - Halloween: calabazas y calabazas talladas;
  - Navidad: árbol, campanas, guirnaldas, regalos (rojo con lunares celestes y moño verde; amarillo con lunares blancos y moño celeste) y muñeco de nieve.
- **Modelos de Half-Life / CS 1.6** (`.mdl`) convertidos a `.nfo`, eligiendo el tipo de módulo.
- **Una malla del mapa convertida en modelo** `.nfo`:
  - conserva su colisión;
  - aparece en el visor de NFO;
  - se coloca eligiendo el tipo de módulo (rendernfo, animatedrendernfo, mp_cosa, mp_door, mp_ccar…).
- **Armas en el piso** (experimental): `mp_Cetme`, rifle, uzi, escopeta, pistola, metralleta, bazoka, lanzagranadas, lanzallamas y pistola de bengalas.
  - Se juntan pasando por encima.
  - La munición se elige por arma.
  - Ningún mapa del juego las usa: probalas en el juego antes de publicar.

### Revisiones y compartir
- **Revisiones antes de jugar:**
  - revisar mapa y prueba de recorrido con la colisión real;
  - buscador de caídas y trampas;
  - balance de equipos, simulación de partida y mapa de carga.
- **Autotest** (*Ayuda → Autotest*):
  - revisa la carpeta del juego, las DLL y cada escena;
  - escribe y vuelve a leer copias del mapa, del `.hm` y de las texturas;
  - prueba el parche de clima y la exportación del `.zip`;
  - prueba los atajos de teclado.
  - Nunca escribe en la carpeta del juego.
- **Exportar un mapa** en `.zip`, con una barra de progreso en %.
  - El `.zip` lleva la línea de `scenes.txt` y las DLL del modo.
- **Instalar un `.zip`**, sin pisar nunca archivos del juego:
  - agrega el mapa a `scenes.txt` según su modo de juego;
  - pide la carpeta del servidor y pone sus DLL en `comun/bin/release` del servidor;
  - las DLL del cliente van en `comun/bin/release` del juego.
- **Escenas:**
  - la lista se filtra por modo (DO, DM, DMT, B, CA) y muestra el total y los filtrados;
  - cada escena puede elegir su `.opt` y su `.hm`;
  - se pueden encontrar los `.opt` / `.hm` que ninguna escena usa.

### Atajos e interfaz
- **Menú *Atajos*:** lista todos los atajos y deja cambiarlos.
- **Calidad de imagen:**
  - antialiasing (MSAA x2–x8) y filtro anisotrópico (hasta x16);
  - captura en alta calidad (Shift+F12).
- **Idiomas de la interfaz:** inglés, español y portugués.
- El editor puede **buscar versiones nuevas en GitHub** y actualizarse solo.

---

## Instalar y abrir
1. Bajá el último release y descomprimí la **carpeta entera**, por ejemplo en `E:\Juegos\Torrente On-Line\tools\VToyEditor`.
2. Abrí `VToyEditor.exe`.
3. La primera vez, elegí el `demo.vpk` del juego (o una carpeta ya desempaquetada). Se desempaqueta una sola vez en `<nombre>_unpacked`.
4. Elegí el idioma en **Idioma**.
5. Tus opciones quedan en `vtoy_editor.json`, al lado del `.exe`.

Desde el código (Python 3.10–3.13):
- `pip install -r requirements.txt`, después `python run_editor.py`;
- para armar el `.exe`: `build_exe.bat`.

## Primeros pasos
| Quiero… | Dónde |
|---|---|
| Abrir un mapa | *DEBUG → Lista de escenas* → **Cargar escena** |
| Volar / mirar | **Alt** = vuelo libre (WASD, mouse); en modo edición, **mantener clic derecho** para mirar |
| Seleccionar / mover / girar | herramientas **1–4**, o **G** / **R** / **T** + mouse |
| Un mapa nuevo desde cero | *Herramientas del mapa → Construir → Mapa nuevo desde cero* |
| Un mapa nuevo desde CS 1.6 | *Archivo → Mapa nuevo desde CS 1.6 (.bsp / .rmf)…* |
| Usar Torrente, el juego | *Archivo → Carpeta de Torrente, el juego…*, después *DEBUG → Library* |
| Darle luz y sombras | *Texturas → Luz automática…* |
| Revisar el mapa | *Herramientas del mapa → Revisar → Revisar mapa* (también se hace sola en cada guardado) |
| Revisar el editor | *Ayuda → Autotest…* |
| Probarlo en el juego | *Archivo → Guardar, empaquetar y probar en el juego* |
| Compartirlo | *Archivo → Exportar este mapa como .zip* / *Instalar mapa desde zip…* |

## Atajos principales
Todos se pueden cambiar en el menú **Atajos**.

| Tecla | Acción |
|---|---|
| Alt | vuelo libre sí / no (Esc vuelve al modo edición) |
| W A S D, Shift | moverse, más rápido |
| Espacio / E, Ctrl / C | subir, bajar (vuelo libre) |
| 1 … 9, 0 | herramientas: Seleccionar, Mover, Rotar, Escalar, Pluma, Relleno, Medir, Colisión, Pintar caras, Disparo de prueba |
| G / R / T + mouse | mover / girar / escalar lo seleccionado |
| Q | copiar lo seleccionado (la copia sigue al mouse) |
| Supr | borrar lo seleccionado |
| H / Shift+H / Ctrl+Shift+H | ocultar lo seleccionado / mostrar todo / ocultar todo |
| Ctrl+← / Ctrl+→ | girar el punto de inicio (u objeto) seleccionado |
| Ctrl+Z / Ctrl+Y | deshacer / rehacer |
| Ctrl+S | guardar |
| Ctrl+Shift+L | copiar niebla / cielo / cámara del mapa anterior |
| Ctrl+P | buscador de comandos |
| F1 | ayuda en pantalla sí / no |
| F5 … F8 | vista en perspectiva / arriba / frente / costado |
| F11 / F12 / Shift+F12 | pantalla completa / captura / captura en alta calidad |

## Para tener en cuenta
- **Nunca se pisa nada del juego.**
  - Lo importado que choca de nombre entra con otro nombre.
  - Instalar un mapa saltea los archivos que el juego ya tiene.
- **Copiá también las DLL del modo.**
  - Los mapas DO, CA, o con armas / clima propios, usan su DLL del modo.
  - Viene en el `.zip` del mapa y va en la carpeta del juego del servidor **y** de cada jugador.
- **¿Pocos FPS?** Hacé que el editor use la placa de video dedicada (Windows → Configuración de gráficos).
- **¿Problemas?** Corré *Ayuda → Autotest* y mirá `vtoy_editor.log`, al lado del `.exe`.

---

*VToyEditor Plus+ · Lahrenheit · https://github.com/Lahrenheit/VToyEditorPlus · Basado en el VToyEditor de Patoke*
