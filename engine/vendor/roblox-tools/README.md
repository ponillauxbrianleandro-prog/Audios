# Herramientas de Roblox ya compiladas (Rojo, Lune, StyLua, selene)

Cuatro programas de línea de comandos para Linux x86_64, **compilados una vez** y guardados acá para que ningún chat nuevo tenga que compilarlos
(compilar las cuatro tarda entre ≈ 8 y 17 minutos). `engine/bootstrap.sh` (paso `roblox`) verifica el SHA-256 de este archivo, lo extrae y comprueba que cada programa
arranca; si algo no cuadra, cae a compilar con `cargo` como antes (paso diferido `cargo`).

| herramienta | versión | para qué la usa Kernel | licencia |
|---|---|---|---|
| Rojo | 7.8.1 | arma el lugar de Roblox (`.rbxl`) desde el proyecto generado | MPL-2.0 |
| Lune | 0.11.2 | corre las pruebas de Luau (lógica, servidor, cliente) sobre un runtime simulado | MPL-2.0 |
| StyLua | 2.7.0 (`--features luau`) | formato del código | MPL-2.0 |
| selene | 0.33.0 | análisis estático (lint) | MPL-2.0 |

## Qué hay en esta carpeta

| archivo | qué es |
|---|---|
| `roblox-tools-linux-x86_64.tar.xz` | los cuatro binarios (`bin/`) + `share/doc/roblox-tools/` con los tres documentos de licencia. ≈ 12,4 MiB. Reproducible: `pack.py` dos veces da los mismos bytes |
| `SHA256SUMS` | huellas del archivo y de los documentos (`sha256sum -c SHA256SUMS`) |
| `PROVENANCE.json` | de dónde salió cada binario: versión, SHA-256 del paquete de crates.io que se compiló, SHA-256 del binario, glibc mínima, compilador y comando exacto |
| `NOTICE` | aviso de redistribución (MPL-2.0): dónde está el código fuente de cada herramienta |
| `LICENSE-MPL-2.0.txt` | texto de la MPL-2.0 (el archivo `LICENSE.txt` que trae el paquete de Rojo) |
| `LICENSE-EVIDENCE.json` | prueba de la licencia de cada herramienta: se leyó el TEXTO (del paquete de crates.io o, si el paquete no lo trae —Lune y selene—, del repositorio oficial en la etiqueta de esa versión) y se anotó su SHA-256 |
| `THIRD-PARTY-LICENSES.txt` | las 692 crates de Rust que quedan compiladas adentro, con su licencia y el texto de cada archivo de licencia de su paquete |
| `pack.py` | arma el `.tar.xz`, `SHA256SUMS` y `PROVENANCE.json` a partir de los binarios compilados |
| `make_licenses.py` | arma `THIRD-PARTY-LICENSES.txt` (la receta exacta de los árboles de dependencias está en su docstring) |

## Requisitos y límites

* Solo **Linux x86_64** con **glibc ≥ 2.39** (Ubuntu 24.04 o más nuevo; Rojo y Lune piden 2.39, StyLua y selene 2.34). En otra máquina `bootstrap.sh` lo dice en el log y compila con `cargo`.
* Se dejan **sin `strip`** (los binarios sin símbolos ahorran solo ≈ 1,2 MB comprimidos y hacen ilegibles los errores internos).
* **Nada de esto se modificó**: son los paquetes publicados en crates.io, compilados con `cargo install --locked`. No hay parches propios.
* Los binarios pesan 72 MB descomprimidos; en git entra el `.tar.xz` (12,4 MiB, bajo el límite de 25 MB de este repositorio). **Cada versión nueva suma otros ≈ 13 MB al historial**: actualizar poco.
* Esta es la **única carpeta** del repositorio donde se permiten binarios (decisión del usuario, para que el motor quede completo en la rama). Godot, Blender, PyTorch y el modelo de voz siguen
  bajándose con SHA-256 fijado (`engine/versions.lock.json`) porque pesan ≈ 1,5 GB y GitHub rechaza archivos de más de 100 MB.

## Cómo se usa

```
engine/bootstrap.sh --only roblox,finalize    # extrae en $KERNEL_ENGINE_HOME/cargo/bin (rojo, lune, stylua, selene)
engine/bin/engine verify --only roblox-vendor # huella del archivo, que corran, y control negativo con un archivo adulterado
```

El SHA-256 que se exige está en `engine/versions.lock.json` (sección `roblox_tools`), no en esta carpeta: cambiar el archivo sin cambiar el lock hace que el paso se niegue a usarlo.

## Cómo actualizar (solo si hace falta una versión nueva)

1. Subir las versiones en `engine/versions.lock.json` → `cargo`.
2. Borrar los binarios viejos de `$KERNEL_ENGINE_HOME/cargo/bin` y compilar: `engine/bootstrap.sh --only cargo` (≈ 8–17 min).
3. Regenerar `THIRD-PARTY-LICENSES.txt` con `make_licenses.py` (ver su docstring) y revisar que ninguna crate nueva tenga una licencia no permisiva.
4. `python3 engine/vendor/roblox-tools/pack.py` → nuevo `.tar.xz`, `SHA256SUMS` y `PROVENANCE.json`.
5. Poner el SHA-256 nuevo y las versiones en `engine/versions.lock.json` → `roblox_tools`.
6. `engine verify --only roblox-vendor,rojo-lune` y commit.

## Código fuente (MPL-2.0)

Cada herramienta es software libre bajo la MPL-2.0. El código fuente exacto que se compiló está en crates.io: `https://crates.io/crates/<nombre>/<versión>`
(`PROVENANCE.json` anota el SHA-256 del paquete) y en los repositorios de cada proyecto (ver `NOTICE`).
