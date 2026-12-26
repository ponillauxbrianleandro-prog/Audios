# godot-mcp-server (vendorizado, ya compilado)
- Origen: https://github.com/Fulviuus/godot-mcp — commit `8f9760c` (2026-07-11), versión 2.0.2. Compilado con `npm ci && npm run build`.
- Licencia: MIT (`LICENSE`) + `NOTICE` (código vendorizado por el propio proyecto de tugcantopaloglu/godot-mcp y Coding-Solo/godot-mcp, ambos MIT).
- `dist/` SÍ se versiona (98 archivos, 1,4 MB): la regla global `dist/` de `.gitignore` tiene una excepción para esta carpeta. Sin ella un clon limpio no traía el servidor y el paso `godot-mcp` de `bootstrap.sh` fallaba con `cp: cannot stat .../dist` (lo mostró el primer arranque en frío real, 2026-12-22).
- `node_modules` NO se versiona: `engine/bootstrap.sh` ejecuta `npm ci --omit=dev` desde `package-lock.json`.
- Uso recomendado: `GODOT_MCP_ADVANCED=0` (28 herramientas nativas, menos contexto). Probado con Godot 4.8-stable.
- Descartados por licencia: OREBRON/godot-mcp (sin LICENSE). Alternativas MIT comparadas por README: Sods2/godot-mcp, slangwald/godot-mcp.
