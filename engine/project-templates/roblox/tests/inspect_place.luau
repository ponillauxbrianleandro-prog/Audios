--!nocheck
-- Lee un .rbxl/.rbxlx construido por Rojo y vuelca un JSON con su árbol (clase, ruta, fuente de los scripts, propiedades clave).
local fs = require("@lune/fs")
local process = require("@lune/process")
local roblox = require("@lune/roblox")
local serde = require("@lune/serde")

local path = process.args[1]
local game = roblox.deserializePlace(fs.readFile(path))

local rows = {}
for _, inst in game:GetDescendants() do
	local row = { class = inst.ClassName, path = inst:GetFullName() }
	if inst.ClassName == "ModuleScript" or inst.ClassName == "Script" or inst.ClassName == "LocalScript" then
		row.source = inst.Source
	end
	if inst.Name == "Baseplate" then
		row.size = { inst.Size.X, inst.Size.Y, inst.Size.Z }
		row.anchored = inst.Anchored
	end
	table.insert(rows, row)
end
print(serde.encode("json", { descendants = rows }))
