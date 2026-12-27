# Plantilla Roblox (Rojo + Lune)

Proyecto mínimo que el motor construye y prueba sin Roblox Studio:

- `default.project.json` — árbol del lugar (Rojo): `src/shared` → ReplicatedStorage.Shared, `src/server` → ServerScriptService.Server, `src/client` → StarterPlayerScripts.Client.
- `src/shared/Economy.luau` — lógica pura (sin servicios de Roblox) probada con Lune.
- `src/server/Main.server.luau`, `src/client/Hud.client.luau` — scripts que usan servicios; el de servidor se prueba contra una **simulación** del runtime (`tests/mocks/Roblox.luau`).
- `tests/` — marco de pruebas (`lib/test.luau`), `run.luau` (todas), `inspect_place.luau` (vuelca el árbol de un `.rbxl`).
- `stylua.toml`, `selene.toml` + `roblox_min.yml` — formato y lint.

Comandos (desde esta carpeta; `engine roblox verify` los ejecuta todos y devuelve un informe):

```
rojo build default.project.json -o game.rbxl     # binario;  -o game.rbxlx para XML
lune run tests/run                               # pruebas Luau
lune run tests/inspect_place game.rbxl           # árbol del lugar en JSON
stylua --check . && selene .
```

Límite: la simulación no es Roblox. La prueba final dentro de Studio (física, replicación real, UI) la hace una persona.
