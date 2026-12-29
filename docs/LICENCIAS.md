# Dependencias y licencias

Versiones con las que se ha probado. No es asesoramiento legal.

| Componente | Versión | Licencia | Notas |
|---|---|---|---|
| PySide6 / Qt | 6.12.1 | LGPL-3.0, GPL-2.0 o GPL-3.0 | interfaz |
| python-mpv (`mpv`) | 1.0.8 | GPLv2+ o LGPLv2.1+ | enlace con libmpv |
| libmpv (Ubuntu) | 0.37.0 | la compilación de Ubuntu se distribuye como **GPL-3+** | del sistema |
| Pillow | 13.0.0 | MIT-CMU | |
| mutagen | 1.47 | GPL-2.0 o posterior | etiquetas y carátulas de las canciones |
| pillow-heif | 1.9.0 | BSD-3-Clause | el paquete incluye libheif y libde265 (LGPLv3) y **x265 (GPLv2)** |
| rawpy | 0.28.0 | MIT | incluye LibRaw (LGPL-2.1 o CDDL-1.0) |
| NumPy | 2.5.5 | BSD-3-Clause y otras permisivas | |
| pytest | 9.2.0 | MIT | solo para pruebas |
| Iconos Lucide | 1.96.0 | ISC | `ui/assets/icons/LICENSE-lucide.txt` |
| Figtree, Bricolage Grotesque | — | SIL OFL 1.1 | `ui/assets/fonts/*-OFL.txt`; se generaron instancias estáticas |

## Qué implica

- **Uso personal:** ninguna obligación adicional.
- **Si la distribuyes** junto con libmpv de Ubuntu o el paquete de pillow-heif, el conjunto queda
  sujeto a la **GPL**: hay que ofrecer el código fuente. Para evitarlo harían falta una libmpv
  compilada como LGPL y una libheif sin x265.
- **El ZIP de Windows** incluye libmpv (compilación de
  [shinchiro](https://github.com/shinchiro/mpv-winbuild-cmake), GPL) y pillow-heif con x265: si se
  lo pasas a otras personas, es el caso anterior.
- H.264, HEVC y AAC tienen patentes; distribuir decodificadores puede exigir licencias según el
  país.

**Lumbre** es software libre, bajo la **GPL-3.0 o posterior** (archivo [`LICENSE`](../LICENSE)).
El código que acompaña a cada descarga está en
[GitHub](https://github.com/Dashnat/Lumbre), con la etiqueta de su versión.

## Avisos de seguridad conocidos

Revisado con `pip-audit` el 27/12/2026 sobre las dependencias de ejecución (no cubre libmpv ni
las bibliotecas incluidas dentro de los paquetes):

- **Pillow 13.0.0**, GHSA-rr9w-vmjp-9cg9 (CVE-2026-137940): caída al dividir con `ImageMath`.
  Lumbre no usa `ImageMath`, así que no le afecta. No había versión corregida publicada.

Conviene actualizar las dependencias de vez en cuando: la aplicación abre archivos que pueden
venir de cualquier parte.
