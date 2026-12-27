--!nocheck
-- Main.server + World + Look corriendo dentro del runtime SIMULADO (tests/mocks): remotos, mundo, iluminación, jugadores, guardado y reloj.
-- Prueba que el cableado de servicios reales funciona; no sustituye jugar en Studio.
local serde = require("@lune/serde")
local Test = require("./lib/test")
local Boot = require("./lib/boot")

local function isFinite(n)
	return n == n and n ~= math.huge and n ~= -math.huge
end

Test.case("Main.server: arranca sin errores, crea los remotos y aplica la iluminación del tema", function()
	local b = Boot.new({})
	b.world.assertNoErrors("arranque")
	local remotes = b.world.replicated:FindFirstChild("Remotes")
	Test.truthy(remotes, "carpeta Remotes en ReplicatedStorage")
	Test.eq(remotes:FindFirstChild("Action").ClassName, "RemoteFunction", "Action")
	Test.eq(remotes:FindFirstChild("State").ClassName, "RemoteEvent", "State")
	Test.eq(remotes:FindFirstChild("Notify").ClassName, "RemoteEvent", "Notify")
	local l, t = b.world.lighting, b.Theme.lighting
	Test.eq(l.Brightness, t.Brightness, "Brightness")
	Test.eq(l.ClockTime, t.ClockTime, "ClockTime")
	Test.near(l.Ambient.R * 255, t.Ambient[1], 0.01, "Ambient.R")
	Test.near(l.OutdoorAmbient.B * 255, t.OutdoorAmbient[3], 0.01, "OutdoorAmbient.B")
	for _, class in { "Atmosphere", "BloomEffect", "ColorCorrectionEffect", "SunRaysEffect" } do
		Test.truthy(l:FindFirstChildOfClass(class), "efecto " .. class)
	end
	Test.near(l:FindFirstChildOfClass("BloomEffect").Intensity, t.Bloom.Intensity, 1e-9, "Bloom.Intensity")
	Test.near(l:FindFirstChildOfClass("Atmosphere").Color.G * 255, t.Atmosphere.Color[2], 0.01, "Atmosphere.Color")
	Test.eq(#b.world.warnings, 0, "sin advertencias fuera de Studio")
end)

Test.case("World: estructura, avisos y presupuesto de partes (isla central, huevos, zonas, puentes, motas)", function()
	local b = Boot.new({})
	local world = b.world.workspace:FindFirstChild("World")
	Test.truthy(world, "Workspace.World")
	for _, name in { "Hub", "Lantern", "Spawn", "Motes" } do
		Test.truthy(world:FindFirstChild(name), name)
	end
	local expectedMotes = 0
	for _, id in b.layout.order do
		expectedMotes += #b.layout.zones[id].motes
		Test.truthy(world:FindFirstChild("Zone_" .. id), "zona " .. id)
		Test.truthy(world["Zone_" .. id]:FindFirstChild("Gate_" .. id), "arco " .. id)
	end
	Test.eq(#world.Motes:GetChildren(), expectedMotes, "una Part por mota del layout")
	for _, egg in b.Content.eggs do
		Test.truthy(world:FindFirstChild("Egg_" .. egg.id), "pedestal de " .. egg.id)
	end
	-- cada prompt tiene texto y alcance; cada cartel está pegado a su parte
	local all = world:GetDescendants()
	local prompts = 0
	for _, inst in all do
		if inst.ClassName == "ProximityPrompt" then
			prompts += 1
			Test.truthy(#inst.ActionText > 0 and #inst.ObjectText > 0, "texto del prompt en " .. inst:GetFullName())
			Test.truthy(inst.MaxActivationDistance >= 10, "alcance del prompt")
		elseif inst.ClassName == "BillboardGui" then
			Test.truthy(inst.Adornee and inst.Parent == inst.Adornee, "cartel con Adornee en " .. inst:GetFullName())
			Test.truthy(inst:FindFirstChildOfClass("TextLabel") ~= nil, "cartel con texto")
		end
	end
	Test.eq(prompts, 1 + #b.Content.eggs + #b.Content.zones, "prompts: vender + huevos + zonas")
	-- geometría sana y presupuesto
	local parts = 0
	for _, inst in all do
		if inst:IsA("BasePart") then
			parts += 1
			local p = inst.Position
			Test.truthy(isFinite(p.X) and isFinite(p.Y) and isFinite(p.Z), "posición finita en " .. inst:GetFullName())
			Test.truthy(p.Y > -50 and p.Y < 200, "altura razonable en " .. inst:GetFullName())
		end
	end
	Test.truthy(parts > 300, "el mundo no está vacío (" .. parts .. " partes)")
	Test.truthy(parts < 3500, "presupuesto de partes (" .. parts .. ")")
	print(`  (mundo: {parts} partes, {prompts} prompts, {expectedMotes} motas)`)
end)

-- Color 0–255 de una pieza (Build.rgb lo guarda como Color3.fromRGB).
local function bytes(inst)
	local c = inst.Color
	return { math.floor(c.R * 255 + 0.5), math.floor(c.G * 255 + 0.5), math.floor(c.B * 255 + 0.5) }
end

local function sameColor(a, b, label)
	Test.truthy(
		a[1] == b[1] and a[2] == b[2] and a[3] == b[3],
		`{label}: {a[1]},{a[2]},{a[3]} no es {b[1]},{b[2]},{b[3]}`
	)
end

Test.case(
	"World: lo que brilla usa el color de cristal de su zona y los pinos son pisos redondeados que se afinan",
	function()
		local b = Boot.new({})
		local world = b.world.workspace.World
		for i, id in b.layout.order do
			local zt = b.Theme.zones[id]
			Test.truthy(
				zt.crystal[1] ~= zt.accent[1] or zt.crystal[2] ~= zt.accent[2] or zt.crystal[3] ~= zt.accent[3],
				"el color de cristal no es el de texto (control: si fueran iguales la prueba no distinguiría nada) en "
					.. id
			)
			local lintel = world["Zone_" .. id]["Gate_" .. id]:FindFirstChild("Lintel")
			sameColor(bytes(lintel), zt.crystal, "dintel de " .. id)
			local shards = 0
			for _, inst in world["Zone_" .. id]:GetDescendants() do
				if inst.Name:match("^Shard%d$") then
					shards += 1
					sameColor(bytes(inst), zt.crystal, "cristal de " .. id)
				end
			end
			Test.truthy(shards > 0 or id == "meadow", "hay cristales en " .. id)
			local rail = world:FindFirstChild("Rail" .. i)
			sameColor(bytes(rail), b.Theme.zones[b.layout.order[i]].crystal, "baranda " .. i)
		end
		local pines = 0
		for _, inst in world:GetDescendants() do
			if inst.ClassName == "Model" and inst.Name == "Pine" then
				pines += 1
				local lastWidth, lastY = math.huge, -math.huge
				for tier = 1, 4 do
					local p = inst:FindFirstChild("Tier" .. tier)
					Test.truthy(p ~= nil, "piso " .. tier)
					Test.truthy(p.Size.X < lastWidth, "cada piso es más angosto que el de abajo")
					Test.truthy(p.Position.Y > lastY, "cada piso está más arriba")
					local mesh = p:FindFirstChildOfClass("SpecialMesh") -- un elipsoide es un bloque con malla esférica (ver Build.part)
					Test.truthy(mesh ~= nil and mesh.MeshType.Name == "Sphere", "los pisos son redondeados")
					lastWidth, lastY = p.Size.X, p.Position.Y
				end
				Test.eq(inst:FindFirstChild("Tier5"), nil, "son cuatro pisos")
			end
		end
		Test.truthy(pines > 0, "el mundo tiene pinos (control: si no hubiera, el bucle de arriba no comprobaría nada)")
	end
)

Test.case(
	"World: las piedras son del color de su suelo, del mismo brillo o un poco menos (no agujeros negros)",
	function()
		local b = Boot.new({})
		local world = b.world.workspace.World
		local seen = 0
		for _, id in b.layout.order do
			local g = b.Theme.zones[id].ground
			local gl = (g[1] + g[2] + g[3]) / 3
			for _, inst in world["Zone_" .. id]:GetDescendants() do
				if inst.ClassName == "Part" and (inst.Name == "Rock" or inst.Name == "Rock2") then
					seen += 1
					local c = bytes(inst)
					local ratio = ((c[1] + c[2] + c[3]) / 3) / gl
					Test.truthy(
						ratio >= 0.85 and ratio <= 1.03,
						string.format("la piedra de %s mide %.2f del brillo del suelo", id, ratio)
					)
					Test.truthy(
						c[1] ~= g[1] or c[2] ~= g[2] or c[3] ~= g[3],
						"la piedra no es igual al suelo (control)"
					)
				end
			end
		end
		Test.truthy(seen > 0, "el mundo tiene piedras (control: si no hubiera, no se comprobó nada)")
	end
)

Test.case(
	"Main.server: un jugador entra, recibe su estado y el remoto responde a pedidos válidos e inválidos",
	function()
		local b = Boot.new({})
		local player = b.world.addPlayer(1001, "Ana")
		b.world.advance(1)
		b.world.assertNoErrors("entrada")
		local stats = player:FindFirstChild("leaderstats")
		Test.truthy(stats, "leaderstats")
		Test.eq(stats:FindFirstChild(b.strings.leaderboardName).ClassName, "IntValue", "valor de la tabla de líderes")
		local full = b.lastFull(player)
		Test.truthy(full, "estado completo recibido")
		Test.eq(full.coins, 0, "empieza sin monedas")
		Test.eq(player:GetAttribute("Loadout"), "", "atributo de compañeros equipados")
		local action = b.remotes.Action
		Test.eq(action:InvokeServer("state", {}).ok, true, "state")
		Test.eq(action:InvokeServer("nadie", {}).err, "unknown_action", "acción desconocida")
		Test.eq(action:InvokeServer(5, {}).err, "bad_action", "acción no es texto")
		Test.eq(action:InvokeServer("buy", { id = {} }).err, "bad_args", "argumentos con tipo equivocado")
		Test.eq(
			action:InvokeServer("buy", { id = "bag", extra = "x" }).ok,
			false,
			"con campos de más sigue validando (no alcanza el costo)"
		)
		Test.eq(action:InvokeServer("hatch", { egg = "nope", count = 1 }).err, "unknown_egg", "huevo inexistente")
		local ok, why = pcall(function()
			action:InvokeServer("buy", { id = function() end })
		end)
		Test.truthy(
			not ok and string.find(tostring(why), "function", 1, true),
			"Roblox tampoco deja mandar funciones por un remoto"
		)
		b.world.assertNoErrors("pedidos")
	end
)

Test.case(
	"Main.server: si el DataStore está caído reintenta y expulsa con el mensaje, sin tocar nada guardado",
	function()
		local b = Boot.new({})
		local store = b.world.store(b.storeName)
		store.failAlways = true
		b.world.addPlayer(1002, "Beto")
		b.world.advance(120)
		Test.eq(#b.world.kicked, 1, "un expulsado")
		Test.eq(b.world.kicked[1].message, b.strings.kickLoad, "mensaje de error de carga")
		Test.eq(store.writes, 0, "no escribió nada")
		Test.truthy(store.calls >= 4, "reintentó (" .. store.calls .. " llamadas)")
		b.world.assertNoErrors("caída del almacén")
	end
)

Test.case("Main.server: si otro servidor tiene el perfil, espera y reintenta; si sigue ocupado, expulsa", function()
	local b = Boot.new({})
	local store = b.world.store(b.storeName)
	store.data["u_1004"] = serde.encode("json", { lock = { job = "otro-servidor", t = b.world.now() }, data = nil })
	b.world.addPlayer(1004, "Dani")
	b.world.advance(200)
	Test.eq(#b.world.kicked, 1, "expulsado tras los reintentos de bloqueo")
	Test.eq(b.world.kicked[1].message, b.strings.kickLoad)
	-- el bloqueo ajeno sigue intacto: no se pisó el perfil del otro servidor
	local record = serde.decode("json", store.data["u_1004"])
	Test.eq(record.lock.job, "otro-servidor", "no se pisó el bloqueo de otro servidor")
end)

Test.case("Main.server: al salir guarda y libera el bloqueo; BindToClose guarda a todos los que quedan", function()
	local b = Boot.new({})
	local store = b.world.store(b.storeName)
	local ana = b.world.addPlayer(1005, "Ana")
	local beto = b.world.addPlayer(1006, "Beto", { local_ = false })
	b.world.advance(2)
	local rec = serde.decode("json", store.data["u_1005"])
	Test.truthy(rec.lock and rec.lock.job == "job-sim", "al entrar queda bloqueado por este servidor")
	b.world.removePlayer(ana)
	b.world.advance(2)
	rec = serde.decode("json", store.data["u_1005"])
	Test.truthy(rec.lock == nil and rec.data ~= nil, "al salir se guarda el perfil y se libera el bloqueo")
	Test.eq(rec.data.v, 1, "versión de esquema guardada")
	local other = serde.decode("json", store.data["u_1006"])
	Test.truthy(other.lock ~= nil, "el que sigue conectado conserva su bloqueo")
	b.world.closeGame()
	b.world.advance(2)
	other = serde.decode("json", store.data["u_1006"])
	Test.truthy(other.lock == nil and other.data ~= nil, "BindToClose guarda y libera")
	_ = beto
	b.world.assertNoErrors("salida y cierre")
end)

Test.case(
	"Main.server: la recolección la decide el servidor por posición (cerca recoge, lejos no) y la mota reaparece",
	function()
		local b = Boot.new({})
		local first = b.layout.order[1]
		local mote = b.layout.zones[first].motes[1]
		local near = b.world.addPlayer(1007, "Cerca")
		local far = b.world.addPlayer(1008, "Lejos", { local_ = false })
		b.world.advance(1)
		b.moveTo(near, mote.x, mote.z)
		b.moveTo(far, 400, 400)
		b.world.advance(0.6)
		local snap = b.lastFull(near)
		Test.truthy(snap.bag.count >= 1, "el jugador cercano recogió (" .. snap.bag.count .. ")")
		Test.eq(b.lastFull(far).bag.count, 0, "el jugador lejano no recogió")
		local part = b.world.workspace.World.Motes:FindFirstChild(mote.id)
		Test.eq(part.Transparency, 1, "la mota recogida se oculta")
		b.moveTo(near, 400, 400) -- si se quedara parado encima, la mota se volvería a recoger en el mismo instante en que reaparece
		b.world.advance(b.Content.motes.respawn + 1)
		Test.eq(part.Transparency, 0, "y vuelve a aparecer")
		b.world.assertNoErrors("recolección")
	end
)

Test.case("Main.server: el prompt del farol vende cerca del centro, avisa y vacía la bolsa", function()
	local b = Boot.new({})
	local player = b.world.addPlayer(1009, "Vende")
	b.world.advance(1)
	local mote = b.layout.zones[b.layout.order[1]].motes[1]
	b.moveTo(player, mote.x, mote.z)
	b.world.advance(0.6)
	local before = b.lastFull(player)
	Test.truthy(before.bag.count > 0, "hay algo para vender")
	local pad = b.world.workspace.World.Lantern:FindFirstChild("SellPad")
	local prompt = pad:FindFirstChildOfClass("ProximityPrompt")
	prompt.Triggered:Fire(player)
	b.world.advance(0.1)
	Test.eq(b.lastFull(player).coins, 0, "lejos del farol no vende")
	b.moveTo(player, 8, 10)
	prompt.Triggered:Fire(player)
	b.world.advance(0.1)
	local after = b.lastFull(player)
	Test.eq(after.bag.count, 0, "bolsa vacía")
	Test.truthy(after.coins > 0, "monedas ganadas (" .. after.coins .. ")")
	local sold = b.notices(player, "sold")
	Test.eq(#sold, 1, "un solo aviso de venta (la venta lejana no cuenta)")
	Test.eq(sold[1].motes, before.bag.count, "el aviso dice cuántas motas se vendieron")
	Test.eq(sold[1].coins, after.coins, "y cuántas monedas entraron")
	b.world.assertNoErrors("venta")
end)

Test.case("Main.server: los prompts de huevo y zona abren el panel o compran, y no rompen sin plata", function()
	local b = Boot.new({})
	local player = b.world.addPlayer(1010, "Compra")
	b.world.advance(1)
	local world = b.world.workspace.World
	local eggId = b.Content.eggs[1].id
	local shell = world["Egg_" .. eggId]:FindFirstChild("Shell")
	shell:FindFirstChildOfClass("ProximityPrompt").Triggered:Fire(player)
	b.world.advance(0.1)
	local opened = b.notices(player, "open")
	Test.eq(#opened, 1, "el prompt del huevo abre el panel en el cliente")
	Test.eq(opened[1].panel, "hatchery")
	Test.eq(opened[1].egg, eggId)
	local zoneId = b.Content.zones[2].id
	local lintel = world["Zone_" .. zoneId]["Gate_" .. zoneId]:FindFirstChild("Lintel")
	lintel:FindFirstChildOfClass("ProximityPrompt").Triggered:Fire(player)
	b.world.advance(0.1)
	Test.eq(b.lastFull(player).zones[zoneId].owned, false, "sin monedas no compra la zona")
	b.world.assertNoErrors("prompts")
end)

Test.case(
	"Main.server: reloj del servidor — guardado automático a los 60 s, puntaje en la tabla de líderes y Top 10 a los clientes",
	function()
		local b = Boot.new({})
		b.world.names = { [1011] = "Eva", [1012] = "Fede" }
		local store, score = b.world.store(b.storeName), b.world.store(b.scoreName)
		local eva = b.world.addPlayer(1011, "Eva")
		local fede = b.world.addPlayer(1012, "Fede", { local_ = false })
		b.world.advance(1)
		local mote = b.layout.zones[b.layout.order[1]].motes[1]
		b.moveTo(eva, mote.x, mote.z)
		b.world.advance(1)
		local writes = store.writes
		b.world.advance(75)
		Test.truthy(store.writes > writes, "autoguardado (" .. (store.writes - writes) .. " escrituras)")
		local rec = serde.decode("json", store.data["u_1011"])
		Test.truthy(rec.lock ~= nil, "el autoguardado mantiene el bloqueo")
		local shown = eva:FindFirstChild("leaderstats"):FindFirstChild(b.strings.leaderboardName).Value
		Test.truthy(shown >= 1, "tabla de líderes del juego con las motas (" .. shown .. ")")
		Test.truthy(score.data["1011"] ~= nil and score.data["1012"] ~= nil, "se publicó el puntaje de cada jugador")
		local boards = b.notices(eva, "board")
		Test.truthy(#boards >= 1, "los clientes reciben el Top")
		local rows = boards[#boards]
		Test.eq(rows[1].rank, 1, "rank")
		Test.eq(rows[1].name, "Eva", "el que más recogió va primero y con su nombre")
		Test.eq(rows[2].name, "Fede", "segundo")
		_ = fede
		b.world.assertNoErrors("reloj")
	end
)

Test.case("Main.server: en Studio avisa, usa memoria y no toca los DataStores", function()
	local b = Boot.new({ isStudio = true })
	local found = false
	for _, w in b.world.warnings do
		if string.find(w, "Studio", 1, true) then
			found = true
		end
	end
	Test.truthy(found, "advertencia de Studio")
	local player = b.world.addPlayer(1013, "Gus")
	b.world.advance(3)
	Test.truthy(b.lastFull(player), "igual recibe su estado")
	Test.eq(next(b.world.stores), nil, "no se pidió ningún DataStore")
	b.world.assertNoErrors("Studio")
end)

Test.case("Main.server: un jugador que se va a mitad de la carga no deja sesión ni errores", function()
	local b = Boot.new({})
	local store = b.world.store(b.storeName)
	store.failures = 2 -- las dos primeras llamadas fallan: la carga tarda (espera 1 s + 2 s)
	local player = b.world.addPlayer(1014, "Hugo")
	b.world.advance(1.5)
	b.world.removePlayer(player)
	b.world.advance(30)
	Test.eq(#b.world.kicked, 0, "no se expulsa a quien ya se fue")
	b.world.assertNoErrors("salida durante la carga")
end)
