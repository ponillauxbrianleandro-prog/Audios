# materials — materiales
- Material Maker (CLI, requiere Vulkan por software): `core/kengine/matmaker.py` + parche local `patches/material-maker/0001-wait-rendering-device.patch`. Instalación **opcional** en `bootstrap.sh`.
- Ucupaint (add-on de Blender, GPL-3.0+, proceso aparte): `blender/lib/kucu.py`; hornea solo con Blender con interfaz (xvfb).
- Control: `engine verify --only material-maker ucupaint`.
