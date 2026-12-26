--!nocheck
-- Vuelca a una tabla serializable todas las piezas que el juego construye al arrancar (más una galería con un modelo de cada compañero), la iluminación
-- del tema y las luces puntuales. Sirve para dibujar una VISTA PREVIA fuera de Roblox (con Godot, Blender, lo que sea) a partir de los datos reales del
-- proyecto: no es una captura de Roblox (no hay Studio en Linux), pero cada posición, tamaño y color sale del mismo código que corre en el juego.
local Dump = {}

local function r3(n)
	return math.floor(n * 1000 + 0.5) / 1000
end

local function name(item, default)
	return item and item.Name or default
end

local function relative(inst)
	return (inst:GetFullName():gsub("^Game%.Workspace%.", ""))
end

local function partRow(inst)
	local cf = inst.CFrame
	local rot = {}
	for i = 1, 9 do
		rot[i] = r3(cf._r[i])
	end
	local shape = name(inst.Shape, "Block")
	local mesh = inst:FindFirstChildOfClass("SpecialMesh")
	if mesh and name(mesh.MeshType, "") == "Sphere" then
		shape = "Ball" -- una malla esférica sobre un bloque es un elipsoide que llena la caja de la pieza
	end
	local c = inst.Color
	return {
		p = relative(inst),
		s = shape,
		m = name(inst.Material, "Plastic"),
		z = { r3(inst.Size.X), r3(inst.Size.Y), r3(inst.Size.Z) },
		t = { r3(cf._x), r3(cf._y), r3(cf._z) },
		r = rot,
		c = { math.floor(c.R * 255 + 0.5), math.floor(c.G * 255 + 0.5), math.floor(c.B * 255 + 0.5) },
		a = r3(inst.Transparency or 0),
	}
end

local function lightRow(inst)
	local at = inst.Parent and inst.Parent.CFrame
	local c = inst.Color
	return {
		p = relative(inst),
		t = at and { r3(at._x), r3(at._y), r3(at._z) } or { 0, 0, 0 },
		c = { math.floor(c.R * 255 + 0.5), math.floor(c.G * 255 + 0.5), math.floor(c.B * 255 + 0.5) },
		range = inst.Range,
		brightness = inst.Brightness,
	}
end

-- Galería: un modelo por compañero del contenido (nivel 1), en cuadrícula lejos del mundo, más una fila con los niveles 1–3 del primero.
-- Devuelve el nombre de la carpeta, que cuelga de Workspace.
function Dump.gallery(ctx)
	local world = ctx.world
	local CFrame = world.globals.CFrame
	local WispModel = ctx.L.shared("WispModel")
	local folder = world.globals.Instance.new("Folder")
	folder.Name = "Gallery"
	folder.Parent = world.workspace
	local perRow = 8
	for i, def in ctx.Content.wisps do
		local col, row = (i - 1) % perRow, (i - 1) // perRow
		WispModel.build(def, 1, CFrame.new(-700 + col * 6, 3, -700 + row * 7), folder)
	end
	local tiers = world.globals.Instance.new("Folder")
	tiers.Name = "GalleryTiers"
	tiers.Parent = world.workspace
	for tier = 1, 3 do
		WispModel.build(ctx.Content.wisps[#ctx.Content.wisps], tier, CFrame.new(-700 + (tier - 1) * 6, 3, -760), tiers)
	end
end

function Dump.world(ctx)
	local parts, lights = {}, {}
	for _, inst in ctx.world.workspace:GetDescendants() do
		if inst.ClassName == "Part" or inst.ClassName == "SpawnLocation" then
			table.insert(parts, partRow(inst))
		elseif inst.ClassName == "PointLight" then
			table.insert(lights, lightRow(inst))
		end
	end
	local wisps = {}
	for _, def in ctx.Content.wisps do
		table.insert(
			wisps,
			{ id = def.id, name = def.name, rarity = def.rarity, zone = def.zone, shape = def.genome.shape }
		)
	end
	return {
		format = "kernel-world-dump/1",
		game = ctx.Content.title,
		wisps = wisps,
		lighting = ctx.Theme.lighting,
		zones = ctx.layout and ctx.layout.zones or nil,
		parts = parts,
		lights = lights,
	}
end

return Dump
