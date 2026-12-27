--!nocheck
-- Uso: lune run tests/dump_world <salida.json>
-- Arranca el juego en el runtime simulado y escribe un JSON con todas sus piezas (ver tests/lib/dump.luau).
local fs = require("@lune/fs")
local process = require("@lune/process")
local serde = require("@lune/serde")
local Boot = require("./lib/boot")
local Dump = require("./lib/dump")

local out = process.args[1]
if not out then
	print("uso: lune run tests/dump_world <salida.json>")
	process.exit(2)
end
local ctx = Boot.new({})
Dump.gallery(ctx)
fs.writeFile(out, serde.encode("json", Dump.world(ctx)))
print("piezas volcadas en " .. out)
