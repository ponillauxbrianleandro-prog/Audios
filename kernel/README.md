# Kernel

IA local y autónoma para aprender estilos de arte a partir de referencias y recrearlos **con pinceladas, pinceles de píxel y 3D**.
No usa modelos generativos de imagen (difusión/GAN): cada píxel sale de trazos explícitos que se pueden inspeccionar, editar y exportar.

* `kernel_ai/` — biblioteca (núcleo solo con NumPy + Pillow + SciPy)
* `ui/` — interfaz web (PC y Android)
* `tests/` — pruebas (`python -m pytest`)
* `docs/` — diseño, benchmark B0 y límites

Datos del usuario: `~/.kernel/` (se puede cambiar con `KERNEL_HOME`). Las actualizaciones nunca borran esa carpeta.
