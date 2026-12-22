--!nonstrict
-- Modelos 3D de los compañeros, armados con piezas simples a partir de su «genoma» (forma + colores). Sirven para el visor de la
-- interfaz, los seguidores en el mundo y la animación de eclosión: no hay recursos subidos, todo sale de datos.
local WispModel = {}

local Build = require(script.Parent.Build)
local rgb = Build.rgb

-- La cara y los accesorios están medidos para un cuerpo de tamaño 0,9 (el de un compañero común). En uno más grande se agrandan en la misma proporción: si no, los ojos y las orejas
-- quedarían adentro del cuerpo y los compañeros raros se verían como bolas lisas.
local REFERENCE_SIZE = 0.9
local ORIGIN = CFrame.new()
local K = 1

local function piece(parent, name, size, cframe, color, material, shape, extra)
	if K ~= 1 then
		local rel = ORIGIN:Inverse() * cframe
		cframe = ORIGIN * (CFrame.new(rel.Position * K) * (rel - rel.Position))
		size = size * K
	end
	return Build.part(parent, name, size, cframe, color, material, shape, extra)
end

local BALL = Enum.PartType.Ball

local shapes = {}

function shapes.round(m, at, g)
	piece(m, "FootL", Vector3.new(0.5, 0.35, 0.6), at * CFrame.new(-0.35, -0.55, 0.1), g.accent)
	piece(m, "FootR", Vector3.new(0.5, 0.35, 0.6), at * CFrame.new(0.35, -0.55, 0.1), g.accent)
end

function shapes.fox(m, at, g)
	for i, side in { -1, 1 } do
		piece(
			m,
			"Ear" .. i,
			Vector3.new(0.38, 0.8, 0.22),
			at * CFrame.new(side * 0.42, 0.78, 0) * CFrame.Angles(0, 0, math.rad(-side * 14)),
			g.body
		)
		piece(
			m,
			"EarIn" .. i,
			Vector3.new(0.2, 0.5, 0.1),
			at * CFrame.new(side * 0.42, 0.78, 0.1) * CFrame.Angles(0, 0, math.rad(-side * 14)),
			g.accent
		)
	end
	piece(m, "Tail1", Vector3.new(0.55, 0.55, 0.55), at * CFrame.new(0, -0.1, -0.78), g.body, nil, BALL)
	piece(m, "Tail2", Vector3.new(0.5, 0.5, 0.5), at * CFrame.new(0, 0.2, -1.12), g.accent, nil, BALL)
end

function shapes.bunny(m, at, g)
	for i, side in { -1, 1 } do
		piece(
			m,
			"Ear" .. i,
			Vector3.new(0.32, 1.2, 0.2),
			at * CFrame.new(side * 0.3, 1.05, 0) * CFrame.Angles(0, 0, math.rad(side * 8)),
			g.body
		)
		piece(
			m,
			"EarIn" .. i,
			Vector3.new(0.16, 0.85, 0.08),
			at * CFrame.new(side * 0.3, 1.05, 0.08) * CFrame.Angles(0, 0, math.rad(side * 8)),
			g.accent
		)
	end
	piece(m, "Tail", Vector3.new(0.5, 0.5, 0.5), at * CFrame.new(0, -0.2, -0.75), { 255, 255, 255 }, nil, BALL)
end

function shapes.cat(m, at, g)
	for i, side in { -1, 1 } do
		piece(
			m,
			"Ear" .. i,
			Vector3.new(0.45, 0.45, 0.2),
			at * CFrame.new(side * 0.45, 0.72, 0) * CFrame.Angles(0, 0, math.rad(45)),
			g.body
		)
	end
	for i = 1, 3 do
		piece(
			m,
			"Tail" .. i,
			Vector3.new(0.34, 0.34, 0.34),
			at * CFrame.new(0, -0.25 + i * 0.22, -0.7 - i * 0.14),
			i == 3 and g.accent or g.body,
			nil,
			BALL
		)
	end
end

function shapes.bird(m, at, g)
	for i, side in { -1, 1 } do
		piece(
			m,
			"Wing" .. i,
			Vector3.new(0.18, 0.7, 0.9),
			at * CFrame.new(side * 0.82, 0, 0) * CFrame.Angles(0, 0, math.rad(side * 20)),
			g.accent,
			nil,
			BALL
		)
	end
	piece(m, "Beak", Vector3.new(0.26, 0.2, 0.32), at * CFrame.new(0, -0.05, 0.78), { 255, 190, 70 })
	piece(
		m,
		"Tuft",
		Vector3.new(0.18, 0.5, 0.18),
		at * CFrame.new(0, 0.85, 0) * CFrame.Angles(math.rad(-10), 0, 0),
		g.accent
	)
end

function shapes.jelly(m, at, g)
	for i = 1, 4 do
		local a = i / 4 * math.pi * 2
		piece(
			m,
			"Tentacle" .. i,
			Vector3.new(0.14, 0.9, 0.14),
			at * CFrame.new(math.cos(a) * 0.35, -0.85, math.sin(a) * 0.35),
			g.accent,
			Enum.Material.Neon,
			nil,
			{ Transparency = 0.15 }
		)
	end
end

function shapes.dragon(m, at, g)
	for i, side in { -1, 1 } do
		piece(
			m,
			"Horn" .. i,
			Vector3.new(0.14, 0.5, 0.14),
			at * CFrame.new(side * 0.32, 0.8, 0.05) * CFrame.Angles(math.rad(-15), 0, math.rad(-side * 18)),
			{ 250, 235, 200 }
		)
		piece(
			m,
			"Wing" .. i,
			Vector3.new(0.12, 0.9, 1.1),
			at * CFrame.new(side * 0.78, 0.3, -0.2) * CFrame.Angles(0, math.rad(side * 25), math.rad(side * 35)),
			g.accent
		)
	end
	piece(m, "Tail1", Vector3.new(0.45, 0.45, 0.8), at * CFrame.new(0, -0.3, -0.85), g.body, nil, BALL)
	piece(m, "Tail2", Vector3.new(0.3, 0.3, 0.6), at * CFrame.new(0, -0.15, -1.35), g.accent, nil, BALL)
end

function shapes.star(m, at, g)
	for i = 0, 2 do
		piece(
			m,
			"Ray" .. i,
			Vector3.new(0.18, 1.9, 0.18),
			at * CFrame.Angles(0, 0, math.rad(60 * i)),
			g.accent,
			Enum.Material.Neon
		)
	end
end

local function face(m, at, g)
	for i, side in { -1, 1 } do
		piece(
			m,
			"Eye" .. i,
			Vector3.new(0.26, 0.34, 0.2),
			at * CFrame.new(side * 0.26, 0.12, 0.62),
			{ 25, 20, 35 },
			nil,
			BALL
		)
		piece(
			m,
			"Glint" .. i,
			Vector3.new(0.09, 0.09, 0.09),
			at * CFrame.new(side * 0.26 + 0.05, 0.2, 0.7),
			{ 255, 255, 255 },
			Enum.Material.Neon,
			BALL
		)
		piece(
			m,
			"Cheek" .. i,
			Vector3.new(0.22, 0.14, 0.1),
			at * CFrame.new(side * 0.44, -0.12, 0.54),
			g.blush or { 255, 150, 160 },
			nil,
			BALL,
			{ Transparency = 0.25 }
		)
	end
end

-- def: definición del compañero del contenido (genome incluido); tier 1..3; origin: CFrame; parent: dónde colgar el modelo.
function WispModel.build(def, tier: number, origin, parent)
	local g = def.genome
	local m = Instance.new("Model")
	m.Name = def.id
	local size = (g.size or 1) * 1.6
	local at = origin
	local body = Build.part(
		m,
		"Body",
		Vector3.new(size, size * 0.92, size),
		at,
		g.body,
		tier >= 3 and Enum.Material.Foil or Enum.Material.SmoothPlastic,
		BALL
	)
	ORIGIN, K = origin, (g.size or 1) / REFERENCE_SIZE
	local build = shapes[g.shape] or shapes.round
	local scaled = at * CFrame.new(0, 0, 0)
	build(m, scaled, g)
	face(m, scaled, g)
	m.PrimaryPart = body
	if tier >= 2 then
		piece(
			m,
			"Halo",
			Vector3.new(0.1, 1.5, 1.5),
			at * CFrame.new(0, 1.15, 0) * CFrame.Angles(0, 0, math.rad(90)),
			{ 255, 230, 140 },
			Enum.Material.Neon,
			Enum.PartType.Cylinder,
			{ Transparency = 0.2 }
		)
	end
	if tier >= 3 then
		piece(
			m,
			"Halo2",
			Vector3.new(0.08, 2.1, 2.1),
			at * CFrame.new(0, 1.15, 0) * CFrame.Angles(0, 0, math.rad(90)),
			{ 255, 140, 220 },
			Enum.Material.Neon,
			Enum.PartType.Cylinder,
			{ Transparency = 0.45 }
		)
	end
	ORIGIN, K = CFrame.new(), 1
	local glow = Instance.new("PointLight")
	glow.Color = rgb(g.accent)
	glow.Range = 7 + tier * 2
	glow.Brightness = 0.4 + 0.2 * tier
	glow.Parent = body
	m.Parent = parent
	return m
end

return WispModel
