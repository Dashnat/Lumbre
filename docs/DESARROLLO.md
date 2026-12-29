# Trabajar con el código

Esto solo interesa para modificar Lumbre. Para usarla en Windows basta con el ZIP del
[README](../README.md).

## Requisitos

- Python 3.11 o posterior.
- La biblioteca **libmpv** instalada en el sistema (la única dependencia que `pip` no instala).

## Instalación

### Linux (comprobado en Ubuntu 24.04)

```bash
sudo apt install libmpv2 libxcb-cursor0 libxkbcommon-x11-0 libegl1 libgl1
python3 -m venv .venv
. .venv/bin/activate
pip install -e .
```

### Windows (desde el código)

1. Instala [Python 3.11 o posterior](https://www.python.org/downloads/windows/) de 64 bits y marca
   *Add python.exe to PATH*.
2. Descarga este repositorio (*Code → Download ZIP*, o `git clone`).
3. Abre el **Símbolo del sistema** (cmd) en la carpeta del proyecto:

   ```bat
   py -m venv .venv
   .venv\Scripts\activate
   pip install -e .
   ```

4. Descarga libmpv desde
   <https://sourceforge.net/projects/mpv-player-windows/files/libmpv/> (el `.7z` más reciente
   que empiece por `mpv-dev-x86_64` y no lleve `v3`), ábrelo con 7-Zip y copia `libmpv-2.dll`
   en `.venv\Scripts`.
5. Ejecuta `lumbre`.

Las siguientes veces basta con `.venv\Scripts\activate` y `lumbre`.

Si dice que no encuentra `mpv-2.dll` o `libmpv-2.dll`, comprueba que el archivo está en
`.venv\Scripts` y que has activado el entorno.

### macOS (sin comprobar)

`brew install mpv python`, y después los mismos pasos de `venv` y `pip` que en Linux. Si no
encuentra la biblioteca, define `DYLD_LIBRARY_PATH=$(brew --prefix)/lib`.

## Ejecución

```bash
lumbre                      # abre la aplicación
lumbre vídeo.mkv            # abre un archivo (o varios)
lumbre ~/Fotos              # añade una carpeta a la biblioteca
lumbre --debug              # registro detallado
```

## Pruebas

```bash
sudo apt install xvfb ffmpeg libgl1-mesa-dri   # pantalla virtual y medios de prueba
pip install -e '.[dev]'
xvfb-run -a -s "-screen 0 1600x1000x24" python -m pytest
```

Sin pantalla (ni `xvfb-run`) las pruebas de interfaz se omiten. Detalles en
[docs/PRUEBAS.md](PRUEBAS.md).

## ZIP para Windows

`.github/workflows/windows.yml` ejecuta las pruebas en Windows, crea el ZIP portátil y lo publica
en *Releases* cuando cambian `src`, `tests`, `packaging` o `pyproject.toml`. El ZIP lleva solo
`Lumbre.exe`, `_internal`, `LEEME.txt`, `LICENSE` y `LICENCIAS.md`; el flujo falla si aparece algo
más.

### Actualizaciones

Lumbre va por **versiones** (1.0, 1.1, 1.2…). Para publicar una nueva se sube el número en
`src/lumbre/__init__.py` y en `pyproject.toml`; una prueba comprueba que coinciden. El flujo publica
una sola vez cada versión, con la etiqueta `v1.0`: un cambio subido sin número nuevo se prueba y se
empaqueta, pero no sale como descarga.

Cada publicación lleva el ZIP y `actualizacion.json` (versión, tamaño, SHA-256 y compilación), que
es lo que lee el programa (`services/updater.py`). Solo avisa si la versión publicada es mayor que la
suya. El número de compilación es interno: al empaquetar se escribe en `ui/assets/compilacion.txt`,
y así el programa sabe que se puede reemplazar; desde el código no existe y no se busca nada.

Antes de publicar, el flujo actualiza de verdad una copia descomprimida del programa y comprueba
que la nueva arranca y que un archivo ajeno a su lado sigue ahí. Para probarlo a mano,
`LUMBRE_UPDATE_URL` permite usar un servidor en `http://127.0.0.1:` en lugar de GitHub.

## Página de descarga

`pagina/` es una página estática sin dependencias. `.github/workflows/pagina.yml` la publica con
GitHub Pages cuando el repositorio es público (en *Settings → Pages*, origen **GitHub Actions**).
