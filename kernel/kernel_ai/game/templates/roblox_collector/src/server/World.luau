--!nonstrict
-- Constructor del mundo: isla central con la linterna, islas-zona flotantes, puentes, adornos y motas luminosas.
-- Todo son piezas simples (sin recursos subidos): el aspecto sale de la paleta del tema (aprendida por Kernel desde las referencias).
-- callbacks: sell(player), zone(player, zoneId), egg(player, eggId)
local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")
local Build = require(Shared.Build)

local World = {}

local rgb = Build.rgb

local function shade(c, k)
	return {
		math.clamp(math.floor(c[1] * k), 0, 255),
		math.clamp(math.floor(c[2] * k), 0, 255),
		math.clamp(math.floor(c[3] * k), 0, 255),
	}
end

local part = Build.part

-- Piedra: el color del suelo de su zona, apagado un 40 % hacia el gris y del mismo brillo (la luz la oscurece sola de los costados). Con «suelo × 0,7» las piedras de las cuevas, vistas contra un suelo
-- bien iluminado, parecían agujeros negros.
local function stone(c, k)
	local g = (c[1] + c[2] + c[3]) / 3
	return shade({ c[1] * 0.6 + g * 0.4, c[2] * 0.6 + g * 0.4, c[3] * 0.6 + g * 0.4 }, k)
end

-- Color de lo que brilla (cristales, dinteles, barandas): el del tema, con cuerpo. El «acento» es casi blanco porque se usa para texto sobre paneles oscuros.
local function glowColor(pal)
	return pal.crystal or pal.accent
end

local function cylinder(parent, name, x, y, z, radius, height, color, material, extra)
	-- el cilindro de Roblox tiene su eje en X: se gira 90° para dejarlo vertical
	return part(
		parent,
		name,
		Vector3.new(height, radius * 2, radius * 2),
		CFrame.new(x, y, z) * CFrame.Angles(0, 0, math.rad(90)),
		color,
		material,
		Enum.PartType.Cylinder,
		extra
	)
end

-- Isla flotante: tapa + borde + capas que se afinan hacia abajo.
local function island(parent, name, x, z, radius, ground, rim)
	local model = Instance.new("Model")
	model.Name = name
	local top = cylinder(model, "Ground", x, -1, z, radius, 2, ground, Enum.Material.Grass, { CanCollide = true })
	cylinder(model, "Rim", x, -2.2, z, radius + 1.2, 1.6, rim, Enum.Material.SmoothPlastic, { CanCollide = true })
	local r, y = radius * 0.86, -5
	for i = 1, 4 do
		cylinder(model, "Under" .. i, x, y, z, r, 5, shade(rim, 1 - i * 0.1), Enum.Material.Slate)
		r, y = r * 0.72, y - 4.5
	end
	model.PrimaryPart = top
	model.Parent = parent
	return model
end

-- ───────────────────────────────────────────────────────────── adornos
local props = {}

function props.tree(parent, x, z, s, rot, pal)
	local m = Instance.new("Model")
	m.Name = "Tree"
	local at = CFrame.new(x, 0, z) * CFrame.Angles(0, math.rad(rot), 0)
	part(m, "Trunk", Vector3.new(1.4 * s, 6 * s, 1.4 * s), at * CFrame.new(0, 3 * s, 0), pal.trunk, Enum.Material.Wood)
	part(
		m,
		"Crown",
		Vector3.new(7 * s, 6 * s, 7 * s),
		at * CFrame.new(0, 7.5 * s, 0),
		pal.foliage,
		Enum.Material.Grass,
		Enum.PartType.Ball
	)
	part(
		m,
		"Crown2",
		Vector3.new(5 * s, 4.5 * s, 5 * s),
		at * CFrame.new(1.8 * s, 9.5 * s, 0.6 * s),
		shade(pal.foliage, 1.12),
		Enum.Material.Grass,
		Enum.PartType.Ball
	)
	m.Parent = parent
end

function props.pine(parent, x, z, s, rot, pal)
	local m = Instance.new("Model")
	m.Name = "Pine"
	local at = CFrame.new(x, 0, z) * CFrame.Angles(0, math.rad(rot), 0)
	part(m, "Trunk", Vector3.new(1.2 * s, 4 * s, 1.2 * s), at * CFrame.new(0, 2 * s, 0), pal.trunk, Enum.Material.Wood)
	for i = 1, 4 do
		local w = (8.4 - i * 1.7) * s
		part(
			m,
			"Tier" .. i,
			Vector3.new(w, 2.8 * s, w),
			at * CFrame.new(0, (2.6 + i * 2) * s, 0),
			shade(pal.foliage, 1 + 0.06 * i),
			Enum.Material.Grass,
			Enum.PartType.Ball
		)
	end
	m.Parent = parent
end

function props.crystal(parent, x, z, s, rot, pal)
	local m = Instance.new("Model")
	m.Name = "Crystal"
	local at = CFrame.new(x, 0, z) * CFrame.Angles(0, math.rad(rot), 0)
	for i, spec in { { 0, 0, 7, 0 }, { 1.6, 0.8, 4.5, 18 }, { -1.5, -0.6, 3.6, -22 } } do
		part(
			m,
			"Shard" .. i,
			Vector3.new(1.5 * s, spec[3] * s, 1.5 * s),
			at
				* CFrame.new(spec[1] * s, spec[3] * s * 0.5, spec[2] * s)
				* CFrame.Angles(math.rad(spec[4]), 0, math.rad(spec[4] * 0.6)),
			glowColor(pal),
			Enum.Material.Neon,
			nil,
			{ Transparency = 0.15 }
		)
	end
	if s >= 1.4 then -- solo los cristales grandes emiten luz dinámica (las luces cuestan en celulares); los chicos brillan por su material
		local light = Instance.new("PointLight")
		light.Color = rgb(glowColor(pal))
		light.Range = 12
		light.Brightness = 0.8
		light.Parent = m:FindFirstChild("Shard1")
	end
	m.Parent = parent
end

function props.mushroom(parent, x, z, s, rot, pal)
	local m = Instance.new("Model")
	m.Name = "Mushroom"
	local at = CFrame.new(x, 0, z) * CFrame.Angles(0, math.rad(rot), 0)
	cylinder(m, "Stem", x, 2 * s, z, 0.9 * s, 4 * s, { 240, 230, 210 }, Enum.Material.SmoothPlastic)
	part(
		m,
		"Cap",
		Vector3.new(6 * s, 3.4 * s, 6 * s),
		at * CFrame.new(0, 4.2 * s, 0),
		pal.accent,
		Enum.Material.SmoothPlastic,
		Enum.PartType.Ball
	)
	m.Parent = parent
end

function props.rock(parent, x, z, s, rot, pal)
	local m = Instance.new("Model")
	m.Name = "Rock"
	local at = CFrame.new(x, 0, z) * CFrame.Angles(0, math.rad(rot), 0)
	part(
		m,
		"Rock",
		Vector3.new(4.5 * s, 3 * s, 3.8 * s),
		at * CFrame.new(0, 1.1 * s, 0),
		stone(pal.ground, 1.0),
		Enum.Material.Slate,
		Enum.PartType.Ball,
		{ CanCollide = true }
	)
	part(
		m,
		"Rock2",
		Vector3.new(2.4 * s, 1.8 * s, 2.2 * s),
		at * CFrame.new(2.4 * s, 0.6 * s, 1 * s),
		stone(pal.ground, 0.9),
		Enum.Material.Slate,
		Enum.PartType.Ball
	)
	m.Parent = parent
end

function props.flower(parent, x, z, s, rot, pal)
	local m = Instance.new("Model")
	m.Name = "Flower"
	local at = CFrame.new(x, 0, z) * CFrame.Angles(0, math.rad(rot), 0)
	part(
		m,
		"Stem",
		Vector3.new(0.3 * s, 2.4 * s, 0.3 * s),
		at * CFrame.new(0, 1.2 * s, 0),
		pal.foliage,
		Enum.Material.Grass
	)
	part(
		m,
		"Bloom",
		Vector3.new(1.8 * s, 1.2 * s, 1.8 * s),
		at * CFrame.new(0, 2.6 * s, 0),
		pal.accent,
		Enum.Material.SmoothPlastic,
		Enum.PartType.Ball
	)
	m.Parent = parent
end

function props.cloud(parent, x, z, s, rot, _pal)
	local m = Instance.new("Model")
	m.Name = "Cloud"
	local at = CFrame.new(x, 9 * s, z) * CFrame.Angles(0, math.rad(rot), 0)
	for i, spec in { { 0, 0, 6 }, { 3.5, 0.5, 4.5 }, { -3.4, 0.3, 4.2 } } do
		part(
			m,
			"Puff" .. i,
			Vector3.new(spec[3] * s, spec[3] * 0.7 * s, spec[3] * s),
			at * CFrame.new(spec[1] * s, spec[2] * s, 0),
			{ 250, 250, 255 },
			Enum.Material.SmoothPlastic,
			Enum.PartType.Ball,
			{ Transparency = 0.1 }
		)
	end
	m.Parent = parent
end

World.props = props

-- ───────────────────────────────────────────────────────────── motas
local function mote(parent, id, x, z, color)
	local p = part(
		parent,
		id,
		Vector3.new(1.7, 1.7, 1.7),
		CFrame.new(x, 3.2, z),
		color,
		Enum.Material.Neon,
		Enum.PartType.Ball
	)
	p:SetAttribute("MoteId", id)
	-- Sin PointLight por mota: con más de cien motas las luces dinámicas pesan en celulares; el brillo lo da el material Neon con Bloom.
	local sparks = Instance.new("ParticleEmitter")
	sparks.Texture = "rbxasset://textures/particles/sparkles_main.dds"
	sparks.Color = ColorSequence.new(rgb(color))
	sparks.Rate = 4
	sparks.Lifetime = NumberRange.new(0.8, 1.4)
	sparks.Speed = NumberRange.new(0.5, 1.5)
	sparks.Size = NumberSequence.new(0.35)
	sparks.LightEmission = 1
	sparks.Parent = p
	return p
end

local function prompt(parent, action, object, distance, hold, callback)
	local pr = Instance.new("ProximityPrompt")
	pr.ActionText = action
	pr.ObjectText = object
	pr.MaxActivationDistance = distance
	pr.HoldDuration = hold
	pr.RequiresLineOfSight = false
	pr.Parent = parent
	pr.Triggered:Connect(callback)
	return pr
end

local function sign(adornee, text, sub, accent, offsetY)
	local gui = Instance.new("BillboardGui")
	gui.Name = "Sign"
	gui.Adornee = adornee
	gui.Size = UDim2.fromOffset(240, 70)
	gui.StudsOffset = Vector3.new(0, offsetY, 0)
	gui.AlwaysOnTop = false
	gui.MaxDistance = 140
	gui.Parent = adornee
	local title = Instance.new("TextLabel")
	title.BackgroundTransparency = 1
	title.Size = UDim2.new(1, 0, 0.6, 0)
	title.Text = text
	title.TextScaled = true
	title.Font = Enum.Font.GothamBold
	title.TextColor3 = rgb(accent)
	title.TextStrokeTransparency = 0.4
	title.Parent = gui
	local small = Instance.new("TextLabel")
	small.Name = "Sub"
	small.BackgroundTransparency = 1
	small.Position = UDim2.new(0, 0, 0.6, 0)
	small.Size = UDim2.new(1, 0, 0.4, 0)
	small.Text = sub
	small.TextScaled = true
	small.Font = Enum.Font.Gotham
	small.TextColor3 = Color3.fromRGB(255, 255, 255)
	small.TextStrokeTransparency = 0.5
	small.Parent = gui
	return gui
end

-- content, layout, theme, strings (tabla de textos del idioma por defecto), callbacks, parent (Workspace)
function World.build(content, layout, theme, strings, callbacks, parent)
	local root = Instance.new("Folder")
	root.Name = "World"
	local motesFolder = Instance.new("Folder")
	motesFolder.Name = "Motes"
	local out = { root = root, motes = {}, gates = {} }

	-- isla central
	local hub = theme.hub
	island(root, "Hub", layout.hub.x, layout.hub.z, layout.hub.radius, hub.ground, hub.rim)
	local lantern = Instance.new("Model")
	lantern.Name = "Lantern"
	cylinder(lantern, "Base", 0, 2, 0, 5, 4, shade(hub.rim, 1.1), Enum.Material.Slate, { CanCollide = true })
	cylinder(lantern, "Pillar", 0, 10, 0, 1.8, 14, hub.rim, Enum.Material.SmoothPlastic, { CanCollide = true })
	local orb = part(
		lantern,
		"Orb",
		Vector3.new(7, 7, 7),
		CFrame.new(0, 20, 0),
		hub.lantern,
		Enum.Material.Neon,
		Enum.PartType.Ball
	)
	local glow = Instance.new("PointLight")
	glow.Color = rgb(hub.lantern)
	glow.Range = 60
	glow.Brightness = 2
	glow.Parent = orb
	lantern.Parent = root
	local pad = cylinder(
		lantern,
		"SellPad",
		0,
		0.1,
		0,
		9,
		0.4,
		shade(hub.lantern, 0.8),
		Enum.Material.Neon,
		{ Transparency = 0.5 }
	)
	prompt(pad, strings.sellAction, strings.sellObject, 14, 0, callbacks.sell)
	sign(orb, strings.lanternName, strings.lanternHint, hub.lantern, 6)

	-- aparición
	local spawn = Instance.new("SpawnLocation")
	spawn.Name = "Spawn"
	spawn.Anchored = true
	spawn.Neutral = true
	spawn.Size = Vector3.new(10, 1, 10)
	spawn.CFrame = CFrame.new(10, 0.5, 12)
	spawn.Transparency = 1
	spawn.CanCollide = false
	spawn.Duration = 0
	spawn.Parent = root
	out.spawn = { x = 10, y = 3, z = 12 }

	-- pedestales de huevos alrededor del centro
	for i, egg in content.eggs do
		local a = (i - 1) / #content.eggs * math.pi * 2 + 0.5
		local ex, ez = math.cos(a) * 17, math.sin(a) * 17
		local model = Instance.new("Model")
		model.Name = "Egg_" .. egg.id
		cylinder(model, "Pedestal", ex, 1, ez, 3, 2, shade(hub.rim, 1.2), Enum.Material.Marble, { CanCollide = true })
		local shell = part(
			model,
			"Shell",
			Vector3.new(3.2, 4.2, 3.2),
			CFrame.new(ex, 4.4, ez),
			theme.zones[egg.zone].accent,
			Enum.Material.SmoothPlastic,
			Enum.PartType.Ball
		)
		prompt(shell, strings.eggAction, egg.name, 12, 0, function(player)
			callbacks.egg(player, egg.id)
		end)
		sign(shell, egg.name, strings.eggSign, theme.zones[egg.zone].accent, 4)
		model.Parent = root
	end

	-- zonas
	for _, id in layout.order do
		local z = layout.zones[id]
		local zt = theme.zones[id]
		local zoneDef
		for _, d in content.zones do
			if d.id == id then
				zoneDef = d
			end
		end
		local folder = Instance.new("Folder")
		folder.Name = "Zone_" .. id
		island(folder, "Island", z.x, z.z, z.radius, zt.ground, zt.rim)
		for _, pr in z.props do
			local build = props[pr.kind] or props.rock
			build(folder, pr.x, pr.z, pr.scale, pr.rot, zt)
		end
		for _, m in z.motes do
			local p = mote(motesFolder, m.id, m.x, m.z, zt.glow)
			out.motes[m.id] = p
		end
		-- arco de entrada, en el borde de la isla que mira al centro
		local gx, gz = z.x - math.cos(z.angle) * (z.radius - 3), z.z - math.sin(z.angle) * (z.radius - 3)
		local gate = Instance.new("Model")
		gate.Name = "Gate_" .. id
		local lintel = part(
			gate,
			"Lintel",
			Vector3.new(14, 1.6, 2),
			CFrame.new(gx, 12, gz) * CFrame.Angles(0, -z.angle + math.pi / 2, 0),
			glowColor(zt),
			Enum.Material.Neon
		)
		for _, side in { -6, 6 } do
			part(
				gate,
				"Post",
				Vector3.new(1.6, 12, 1.6),
				CFrame.new(gx, 6, gz) * CFrame.Angles(0, -z.angle + math.pi / 2, 0) * CFrame.new(side, 0, 0),
				shade(zt.rim, 1.15),
				Enum.Material.Slate
			)
		end
		local sub = zoneDef.unlock.coins > 0 and string.format(strings.zoneCost, zoneDef.unlock.coins)
			or strings.zoneFree
		sign(lintel, zoneDef.name, sub, zt.accent, 3)
		prompt(lintel, strings.zoneAction, zoneDef.name, 18, 0.4, function(player)
			callbacks.zone(player, id)
		end)
		gate.Parent = folder
		folder.Parent = root
	end

	-- puentes
	for i, b in layout.bridges do
		local from, to = Vector3.new(b.from.x, -0.4, b.from.z), Vector3.new(b.to.x, -0.4, b.to.z)
		local mid, len = (from + to) / 2, (to - from).Magnitude
		local zt = theme.zones[layout.order[i]]
		part(
			root,
			"Bridge" .. i,
			Vector3.new(9, 1.2, len),
			CFrame.lookAt(mid, to),
			shade(zt.rim, 1.25),
			Enum.Material.WoodPlanks,
			nil,
			{ CanCollide = true }
		)
		for _, side in { -4.4, 4.4 } do
			part(
				root,
				"Rail" .. i,
				Vector3.new(0.5, 0.5, len),
				CFrame.lookAt(mid, to) * CFrame.new(side, 0.9, 0),
				glowColor(zt),
				Enum.Material.Neon
			)
		end
	end

	motesFolder.Parent = root
	root.Parent = parent
	out.hub = layout.hub

	-- mostrar u ocultar una mota (el servidor decide cuándo está disponible)
	function out.setMote(id, available)
		local p = out.motes[id]
		if not p then
			return
		end
		p.Transparency = available and 0 or 1
		for _, child in p:GetChildren() do
			if child.ClassName == "ParticleEmitter" then
				child.Enabled = available
			end
		end
	end
	return out
end

return World
