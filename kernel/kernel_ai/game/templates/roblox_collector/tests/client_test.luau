--!nocheck
-- Cliente (Hud, Panels, Hatch, Ambience) conectado al servidor REAL del juego dentro del runtime simulado: se pulsan botones, se leen textos y se
-- comprueba lo que el servidor guardó. Detecta errores de ejecución, textos sin formatear, propiedades/atributos que Roblox rechazaría y flujos rotos.
-- No mide cómo se ve (distribución, tipografía, colores): eso solo se juzga mirando el juego en Studio.
local serde = require("@lune/serde")
local Test = require("./lib/test")
local Boot = require("./lib/boot")

-- ───────────────────────────────────────────────────────────── ayudas
local function seed(b, userId, mutate)
	local profile = b.L.shared("Profile").default(b.Content, b.world.now())
	mutate(profile, b.L.shared("Collection"), b.Content)
	b.world.store(b.storeName).data["u_" .. userId] = serde.encode("json", { data = profile, savedAt = b.world.now() })
end

-- Servidor + jugador + cliente (Hud y Ambience). `mutate(profile, Collection, Content)` prepara una partida guardada antes de entrar.
local function boot(userId, mutate)
	local b = Boot.new({})
	if mutate then
		seed(b, userId, mutate)
	end
	local player = b.world.addPlayer(userId, "Cli" .. userId)
	b.world.advance(1)
	b.L:load("client", "Hud.client")
	b.L:load("client", "Ambience.client")
	b.world.advance(1)
	b.player = player
	b.gui = player.PlayerGui:FindFirstChild("GameUI")
	b.root = b.gui:FindFirstChild("Root")
	return b
end

local function first(root, pred)
	for _, d in root:GetDescendants() do
		if pred(d) then
			return d
		end
	end
	return nil
end

local function all(root, pred)
	local out = {}
	for _, d in root:GetDescendants() do
		if pred(d) then
			table.insert(out, d)
		end
	end
	return out
end

local function buttonText(root, text)
	return first(root, function(d)
		return d.ClassName == "TextButton" and string.find(d.Text, text, 1, true) ~= nil
	end)
end

local function click(b, btn)
	btn.MouseButton1Click:Fire()
	b.world.advance(0.3)
end

local function window(b, title)
	return b.root:FindFirstChild("Window_" .. title)
end

local function open(b, name)
	click(b, b.root.Menu:FindFirstChild(name))
end

local function toasts(b)
	local out = {}
	for _, frame in b.root.Toasts:GetChildren() do
		local label = frame:FindFirstChildOfClass("TextLabel")
		if label then
			table.insert(out, label.Text)
		end
	end
	return out
end

local function hasToast(b, text)
	for _, t in toasts(b) do
		if t == text then
			return true
		end
	end
	return false
end

-- Textos que delatan un formato sin resolver o un valor roto.
local function textProblems(root)
	local bad = {}
	for _, d in root:GetDescendants() do
		if d.ClassName == "TextLabel" or d.ClassName == "TextButton" or d.ClassName == "TextBox" then
			local t = d.Text
			if
				string.find(t, "%%[%d%.]*[sdfi]")
				or string.find(t, "nil", 1, true)
				or string.find(t, "NaN", 1, true)
				or string.find(t, "inf", 1, true)
				or string.find(t, "{", 1, true)
			then
				table.insert(bad, d:GetFullName() .. " → «" .. t .. "»")
			end
		end
	end
	return bad
end

local PANELS = { "upgrades", "hatchery", "wisps", "quests", "rebirth", "codes", "board" }

-- ───────────────────────────────────────────────────────────── casos
Test.case("Cliente: la interfaz se arma, muestra el estado inicial y abre cada ventana sin textos rotos", function()
	local b = boot(2001)
	b.world.assertNoErrors("arranque del cliente")
	Test.truthy(b.gui and b.root, "ScreenGui GameUI con Root")
	Test.eq(b.root.Coins.Value.Text, "0", "monedas")
	Test.eq(b.root.Gems.Value.Text, "0", "gemas")
	local snap = b.lastFull(b.player)
	Test.eq(
		b.root.Bag:FindFirstChildOfClass("TextLabel").Text,
		string.format(b.strings.bag, 0, snap.bag.capacity, "0"),
		"texto de la bolsa"
	)
	Test.eq(#b.root.Menu:GetChildren() - 1, #PANELS, "un botón por ventana (más el UIListLayout)")
	for _, name in PANELS do
		open(b, name)
		local titleKey = "panel" .. string.upper(string.sub(name, 1, 1)) .. string.sub(name, 2)
		local win = window(b, b.strings[titleKey])
		Test.truthy(win and win.Visible, "ventana " .. name .. " visible")
		for _, other in PANELS do
			if other ~= name then
				local key = "panel" .. string.upper(string.sub(other, 1, 1)) .. string.sub(other, 2)
				Test.eq(window(b, b.strings[key]).Visible, false, other .. " oculta mientras se ve " .. name)
			end
		end
		local bad = textProblems(win)
		Test.eq(#bad, 0, "textos rotos en " .. name .. ": " .. table.concat(bad, " | "))
		Test.truthy(#all(win, function(d)
			return d.ClassName == "TextLabel" and #d.Text > 0
		end) > 0, "la ventana " .. name .. " tiene contenido")
	end
	-- la última abierta fue «board»: tocar su botón otra vez la cierra, y otra vez la abre
	Test.eq(window(b, b.strings.panelBoard).Visible, true)
	open(b, "board")
	Test.eq(window(b, b.strings.panelBoard).Visible, false, "tocar de nuevo cierra")
	open(b, "board")
	Test.eq(window(b, b.strings.panelBoard).Visible, true, "y otra vez abre")
	b.world.assertNoErrors("ventanas")
end)

Test.case(
	"Cliente: comprar una mejora descuenta monedas en el servidor y sin plata el botón está apagado y no hace nada",
	function()
		local rich = boot(2002, function(p)
			p.coins = 1000
		end)
		open(rich, "upgrades")
		local cost = rich.Content.upgrades[1].base
		local btn = buttonText(window(rich, rich.strings.panelUpgrades), "🪙 " .. cost)
		Test.truthy(btn, "botón de la primera mejora con su precio")
		Test.eq(btn:GetAttribute("Enabled"), true, "encendido con plata")
		click(rich, btn)
		local snap = rich.lastFull(rich.player)
		Test.eq(snap.upgrades[rich.Content.upgrades[1].id].level, 1, "subió de nivel")
		Test.eq(snap.coins, 1000 - cost, "descontó el costo exacto")
		rich.world.assertNoErrors("compra")

		local poor = boot(2003)
		open(poor, "upgrades")
		local pbtn = buttonText(window(poor, poor.strings.panelUpgrades), "🪙 " .. poor.Content.upgrades[1].base)
		Test.eq(pbtn:GetAttribute("Enabled"), false, "apagado sin plata")
		click(poor, pbtn)
		Test.eq(poor.lastFull(poor.player).upgrades[poor.Content.upgrades[1].id].level, 0, "no compró")
		poor.world.assertNoErrors("sin plata")
	end
)

Test.case(
	"Cliente: abrir huevos muestra la animación, entrega el compañero, cobra y se cierra al tocar; el huevo de gemas cobra gemas",
	function()
		local b = boot(2004, function(p)
			p.coins = 100000
			p.gems = 100
		end)
		open(b, "hatchery")
		local win = window(b, b.strings.panelHatchery)
		local one = buttonText(win, "x1  🪙 " .. b.Content.eggs[1].cost.coins)
		Test.truthy(one, "botón x1 del primer huevo")
		click(b, one)
		Test.truthy(b.gui:FindFirstChild("HatchOverlay"), "aparece la animación")
		b.world.advance(3)
		local overlay = b.gui:FindFirstChild("HatchOverlay")
		Test.truthy(overlay, "sigue la animación esperando el toque")
		Test.truthy(#all(overlay, function(d)
			return d.ClassName == "ViewportFrame"
		end) == 1, "una tarjeta con su modelo 3D")
		local def
		for _, w in b.Content.wisps do
			if first(overlay, function(d)
				return d.ClassName == "TextLabel" and d.Text == w.name
			end) then
				def = w
			end
		end
		Test.truthy(def, "la tarjeta dice el nombre del compañero obtenido")
		local snap = b.lastFull(b.player)
		Test.eq(snap.coins, 100000, "el primer huevo es gratis: gasta el boleto de bienvenida y no cobra monedas")
		Test.eq(snap.tickets, 0, "gastó el boleto")
		local owned = 0
		for _, w in snap.wisps do
			owned += 1
			Test.eq(w.kind, def.id, "el compañero guardado es el que se mostró")
		end
		Test.eq(owned, 1, "un compañero en el inventario")
		overlay.MouseButton1Click:Fire()
		b.world.advance(1)
		Test.eq(b.gui:FindFirstChild("HatchOverlay"), nil, "tocar cierra la animación")

		-- sin boleto, el huevo se paga con monedas
		click(b, buttonText(window(b, b.strings.panelHatchery), "x1  🪙 " .. b.Content.eggs[1].cost.coins))
		b.world.advance(3)
		Test.eq(b.lastFull(b.player).coins, 100000 - b.Content.eggs[1].cost.coins, "cobró el huevo")
		b.gui:FindFirstChild("HatchOverlay").MouseButton1Click:Fire()
		b.world.advance(1)

		-- tanda de 10 con varias tarjetas
		click(b, buttonText(window(b, b.strings.panelHatchery), "x10"))
		b.world.advance(4)
		local multi = b.gui:FindFirstChild("HatchOverlay")
		Test.truthy(multi and #all(multi, function(d)
			return d.ClassName == "ViewportFrame"
		end) == 10, "diez tarjetas")
		multi.MouseButton1Click:Fire()
		b.world.advance(1)

		-- huevo de gemas
		local gemBtn =
			buttonText(window(b, b.strings.panelHatchery), "x1  💎 " .. b.Content.eggs[#b.Content.eggs].cost.gems)
		Test.truthy(gemBtn, "el huevo de gemas muestra su precio en gemas")
		Test.eq(gemBtn:GetAttribute("Enabled"), true)
		click(b, gemBtn)
		b.world.advance(3)
		Test.eq(b.lastFull(b.player).gems, 100 - b.Content.eggs[#b.Content.eggs].cost.gems, "cobró gemas")
		local lastOverlay = b.gui:FindFirstChild("HatchOverlay")
		if lastOverlay then
			lastOverlay.MouseButton1Click:Fire()
		end
		b.world.advance(1)
		b.world.assertNoErrors("huevos")
	end
)

Test.case(
	"Cliente: compañeros — mejores, quitar, equipar y fusionar todo (con frenos de frecuencia del servidor)",
	function()
		local b = boot(2005, function(p, Collection, C)
			for _ = 1, 9 do
				Collection.add(C, p, C.wisps[1].id, 1)
			end
			Collection.add(C, p, C.wisps[3].id, 1)
		end)
		open(b, "wisps")
		local win = window(b, b.strings.panelWisps)
		local snap = b.lastFull(b.player)
		Test.eq(#snap.equipped, 0, "empieza sin equipar")
		click(b, buttonText(win, b.strings.autoEquip))
		snap = b.lastFull(b.player)
		Test.eq(#snap.equipped, snap.slots, "«Mejores» llena todas las casillas")
		Test.truthy(snap.mult.wisps > 1, "el multiplicador de compañeros sube")
		Test.eq(b.player:GetAttribute("Loadout") ~= "", true, "se publica qué compañeros van equipados")
		local unequip = buttonText(window(b, b.strings.panelWisps), b.strings.unequip)
		Test.truthy(unequip, "hay un grupo equipado con su botón «Quitar»")
		click(b, unequip)
		Test.eq(#b.lastFull(b.player).equipped, snap.slots - 1, "quitó uno")
		local equip = buttonText(window(b, b.strings.panelWisps), b.strings.equip)
		Test.truthy(equip, "y queda uno para equipar")
		click(b, equip)
		Test.eq(#b.lastFull(b.player).equipped, snap.slots, "volvió a equipar")
		-- 9 copias iguales de nivel 1 → 3 de nivel 2 → 1 de nivel 3 (la fusión en cadena necesita las dos pasadas)
		click(b, buttonText(window(b, b.strings.panelWisps), b.strings.fuseAll))
		b.world.advance(1)
		local fused = b.lastFull(b.player)
		local tiers = {}
		for _, w in fused.wisps do
			tiers[w.kind .. ":" .. w.tier] = (tiers[w.kind .. ":" .. w.tier] or 0) + 1
		end
		Test.eq(tiers[b.Content.wisps[1].id .. ":3"], 1, "9 copias → una de nivel 3")
		Test.eq(tiers[b.Content.wisps[1].id .. ":1"], nil, "sin sobras de nivel 1")
		Test.truthy(hasToast(b, string.format(b.strings.fused, 4)), "avisó cuántas fusiones hizo (4 = 3 + 1)")
		click(b, buttonText(window(b, b.strings.panelWisps), b.strings.fuseAll))
		Test.truthy(hasToast(b, b.strings.nothingToFuse), "sin nada que fusionar lo dice")
		Test.eq(#textProblems(window(b, b.strings.panelWisps)), 0, "sin textos rotos")
		b.world.assertNoErrors("compañeros")
	end
)

Test.case("Cliente: misiones y premio diario", function()
	local b = boot(2006)
	open(b, "quests")
	local win = window(b, b.strings.panelQuests)
	local claim = buttonText(win, b.strings.claim)
	Test.truthy(claim, "botón de reclamar el premio diario")
	Test.eq(claim:GetAttribute("Enabled"), true)
	local before = b.lastFull(b.player)
	local reward = b.Content.daily.rewards[1]
	click(b, claim)
	local after = b.lastFull(b.player)
	Test.eq(after.coins - before.coins, reward.coins or 0, "monedas del primer día")
	Test.truthy(hasToast(b, b.strings.dailyClaimed), "aviso de premio reclamado")
	local again = buttonText(window(b, b.strings.panelQuests), b.strings.claim)
	Test.eq(again, nil, "ya reclamado: el botón muestra la cuenta regresiva en lugar de «Reclamar»")
	Test.eq(#textProblems(window(b, b.strings.panelQuests)), 0, "sin textos rotos")
	b.world.assertNoErrors("misiones")
end)

Test.case("Cliente: códigos — canje válido, repetido e inválido", function()
	local b = boot(2007)
	open(b, "codes")
	local win = window(b, b.strings.panelCodes)
	local box = first(win, function(d)
		return d.ClassName == "TextBox"
	end)
	Test.truthy(box, "caja de texto")
	box.Text = string.lower(b.Content.codes[2].code) -- el canje no distingue mayúsculas
	click(b, buttonText(win, b.strings.redeem))
	Test.eq(b.lastFull(b.player).gems, b.Content.codes[2].reward.gems, "recompensa del código")
	Test.truthy(hasToast(b, b.strings.codeOk), "aviso de éxito")
	Test.eq(box.Text, "", "la caja se limpia")
	box.Text = b.Content.codes[2].code
	click(b, buttonText(win, b.strings.redeem))
	Test.truthy(hasToast(b, b.strings.err.already_redeemed), "segundo canje rechazado con su mensaje")
	box.Text = "NOEXISTE"
	click(b, buttonText(win, b.strings.redeem))
	Test.truthy(hasToast(b, b.strings.err.invalid_code), "código inválido con su mensaje")
	b.world.assertNoErrors("códigos")
end)

Test.case("Cliente: amanecer y zonas — comprar una zona y renacer desde la ventana", function()
	local b = boot(2008, function(p)
		p.coins = 5000
		p.run.earned = 10_000_000
	end)
	open(b, "rebirth")
	local win = window(b, b.strings.panelRebirth)
	local zone2 = b.Content.zones[2]
	local buy = buttonText(win, "🪙 " .. b.L.shared("Format").number(zone2.unlock.coins))
	Test.truthy(buy, "botón de la zona 2")
	Test.eq(buy:GetAttribute("Enabled"), true)
	click(b, buy)
	Test.eq(b.lastFull(b.player).zones[zone2.id].owned, true, "zona comprada")
	local btn = buttonText(window(b, b.strings.panelRebirth), b.strings.rebirthButton)
	Test.eq(btn:GetAttribute("Enabled"), true, "puede renacer")
	click(b, btn)
	local snap = b.lastFull(b.player)
	Test.eq(snap.rebirth.count, 1, "renació")
	Test.eq(snap.zones[zone2.id].owned, false, "renacer reinicia las zonas")
	Test.truthy(#b.notices(b.player, "rebirth") == 1, "el servidor avisó")
	local texts = toasts(b)
	local expected = string.format(b.strings.rebirthDone, 1, snap.gems)
	local found = false
	for _, t in texts do
		found = found or t == expected
	end
	Test.truthy(found, "aviso de renacimiento con las gemas: «" .. expected .. "» en " .. table.concat(texts, " | "))
	Test.eq(#textProblems(window(b, b.strings.panelRebirth)), 0, "sin textos rotos")
	b.world.assertNoErrors("renacer")
end)

Test.case(
	"Cliente: zonas — el botón de compra está apagado sin plata y sin renacimientos, y pulsarlo no compra nada",
	function()
		-- Sin plata: la zona 2 tiene que verse apagada aunque cumpla los renacimientos.
		local poor = boot(2020, function(p)
			p.coins = 0
		end)
		open(poor, "rebirth")
		local z2 = poor.Content.zones[2]
		local fmt = poor.L.shared("Format")
		local pbtn = buttonText(window(poor, poor.strings.panelRebirth), "🪙 " .. fmt.number(z2.unlock.coins))
		Test.truthy(pbtn, "botón de la zona 2")
		Test.eq(pbtn:GetAttribute("Enabled"), false, "apagado sin plata")
		click(poor, pbtn)
		Test.eq(poor.lastFull(poor.player).zones[z2.id].owned, false, "no se compró")
		poor.world.assertNoErrors("zona sin plata")

		-- Con plata de sobra pero sin renacer: la zona que pide renacimientos tiene que verse apagada.
		local locked
		for _, z in poor.Content.zones do
			if z.unlock.rebirths > 0 then
				locked = z
				break
			end
		end
		Test.truthy(locked, "hay una zona que pide renacer")
		local rich = boot(2021, function(p)
			p.coins = 1e12
		end)
		open(rich, "rebirth")
		local lbtn = buttonText(window(rich, rich.strings.panelRebirth), "🪙 " .. fmt.number(locked.unlock.coins))
		Test.truthy(lbtn, "botón de la zona bloqueada")
		Test.eq(lbtn:GetAttribute("Enabled"), false, "apagado sin los renacimientos pedidos")
		click(rich, lbtn)
		Test.eq(rich.lastFull(rich.player).zones[locked.id].owned, false, "no se compró")
		Test.eq(rich.lastFull(rich.player).coins, 1e12, "no gastó nada")
		rich.world.assertNoErrors("zona bloqueada")
	end
)

Test.case(
	"Cliente: las actualizaciones livianas de cada segundo no pisan el estado (renacer conserva contador, requisito y multiplicador)",
	function()
		local b = boot(2011, function(p)
			p.run.earned = 1234
		end)
		b.world.advance(4) -- llegan varias actualizaciones "tick" antes de abrir nada
		local tick = b.lastState(b.player, "tick")
		Test.truthy(tick, "el servidor mandó actualizaciones livianas")
		for _, key in { "count", "need", "earned", "mult", "ready" } do
			Test.truthy(tick.rebirth[key] ~= nil, "el servidor nunca manda el renacimiento a medias: falta " .. key)
		end
		open(b, "rebirth")
		local win = window(b, b.strings.panelRebirth)
		Test.truthy(win and win.Visible, "ventana de renacer abierta")
		local Format = b.L.shared("Format")
		local need = b.lastFull(b.player).rebirth.need
		Test.truthy(
			first(win, function(d)
				return d.ClassName == "TextLabel" and d.Text == string.format(b.strings.rebirthTitle, 0)
			end),
			"contador de renacimientos"
		)
		Test.truthy(
			first(win, function(d)
				return d.ClassName == "TextLabel" and d.Text == Format.number(1234) .. " / " .. Format.number(need)
			end),
			"progreso hacia el siguiente renacimiento"
		)
		-- Defensa del cliente: aunque llegara un aviso parcial, se mezcla dentro de la subtabla en lugar de reemplazarla.
		local State = b.remotes:FindFirstChild("State")
		State:FireClient(b.player, "tick", { rebirth = { earned = 99 } })
		b.world.advance(0.3)
		open(b, "rebirth") -- cierra
		open(b, "rebirth") -- vuelve a abrir (se redibuja con el estado actual)
		win = window(b, b.strings.panelRebirth)
		Test.eq(win.Visible, true, "ventana abierta de nuevo")
		Test.truthy(
			first(win, function(d)
				return d.ClassName == "TextLabel" and d.Text == string.format(b.strings.rebirthTitle, 0)
			end),
			"el contador sobrevive a un aviso parcial"
		)
		Test.eq(#textProblems(win), 0, "sin textos rotos")
		b.world.assertNoErrors("actualizaciones livianas")
	end
)

Test.case("Cliente: avisos del servidor — ganancias sin conexión, bolsa llena, zona bloqueada y venta", function()
	local b = boot(2009, function(p, Collection, C)
		p.lastSeen = p.lastSeen - 7200
		local _, _, id = Collection.add(C, p, C.wisps[3].id, 1)
		Collection.equip(C, p, id)
	end)
	local offline = b.notices(b.player, "offline")
	Test.eq(#offline, 1, "el servidor avisó de lo ganado sin conexión")
	Test.truthy(offline[1].coins > 0 and offline[1].seconds == 7200, "con monedas y el tiempo ausente")
	-- el cliente se conectó después del aviso inicial, así que ese toast ya pasó; se reenvía uno igual para probar el formato
	b.world.remoteFire(b.remotes.Notify, b.player, "offline", offline[1])
	b.world.advance(0.1)
	Test.truthy(#toasts(b) >= 1, "toast de ganancias")
	local mote = b.layout.zones[b.layout.order[1]].motes[1]
	-- zona bloqueada: pararse sobre una mota de la segunda zona
	local locked = b.layout.zones[b.layout.order[2]].motes[1]
	b.moveTo(b.player, locked.x, locked.z)
	b.world.advance(0.6)
	Test.truthy(hasToast(b, b.strings.zoneLockedToast), "aviso de zona bloqueada")
	-- bolsa llena: recorrer motas de la primera zona hasta llenar y mirar el aviso enseguida (los avisos desaparecen solos a los pocos segundos)
	local zone = b.layout.zones[b.layout.order[1]]
	local snap
	for _, m in zone.motes do
		b.moveTo(b.player, m.x, m.z)
		b.world.advance(0.3)
		snap = b.lastFull(b.player)
		if snap.bag.count >= snap.bag.capacity then
			break
		end
	end
	Test.eq(
		snap.bag.count,
		snap.bag.capacity,
		"la bolsa se llena (" .. snap.bag.count .. "/" .. snap.bag.capacity .. ")"
	)
	Test.truthy(hasToast(b, b.strings.bagFullToast), "aviso de bolsa llena")
	Test.truthy(
		string.find(b.root.Bag:FindFirstChildOfClass("TextLabel").Text, snap.bag.count, 1, true),
		"la barra de la bolsa lo refleja"
	)
	-- vender volviendo al farol
	b.moveTo(b.player, 8, 10)
	b.remotes.Action:InvokeServer("sell", {})
	b.world.advance(0.2)
	local sold = b.lastFull(b.player)
	Test.eq(sold.bag.count, 0)
	Test.truthy(sold.coins > snap.coins, "se cobró")
	local found = false
	for _, t in toasts(b) do
		found = found or string.find(t, tostring(snap.bag.count), 1, true) ~= nil
	end
	Test.truthy(found, "toast de venta con la cantidad de motas")
	_ = mote
	b.world.assertNoErrors("avisos")
end)

Test.case(
	"Ambience: las motas flotan y los compañeros equipados siguen al dueño (y desaparecen al quitarlos)",
	function()
		local b = boot(2010, function(p, Collection, C)
			for i = 1, 2 do
				local _, _, id = Collection.add(C, p, C.wisps[i].id, 1)
				Collection.equip(C, p, id)
			end
		end)
		Test.truthy(b.player:GetAttribute("Loadout") ~= "", "el servidor publicó los equipados")
		local container = b.world.workspace:FindFirstChild("Followers")
		Test.truthy(container, "carpeta de seguidores")
		Test.eq(#container:GetChildren(), 2, "un modelo por compañero equipado")
		b.moveTo(b.player, 30, 40)
		local motePart = b.world.workspace.World.Motes:GetChildren()[1]
		local y0 = motePart.Position.Y
		local seen = {}
		for i = 1, 90 do
			b.world.runService.RenderStepped:Fire(1 / 60)
			b.world.advance(1 / 60)
			seen[string.format("%.3f", motePart.Position.Y)] = true
			_ = i
		end
		local distinct = 0
		for _ in seen do
			distinct += 1
		end
		Test.truthy(distinct > 20, "la mota flota (" .. distinct .. " alturas distintas; base " .. y0 .. ")")
		local root = b.player.Character:FindFirstChild("HumanoidRootPart")
		for _, model in container:GetChildren() do
			local d = (model:GetPivot().Position - root.Position).Magnitude
			Test.truthy(d < 12, "el compañero sigue de cerca al dueño (" .. string.format("%.1f", d) .. " studs)")
		end
		-- quitar uno
		b.remotes.Action:InvokeServer("unequip", { id = "1" })
		b.world.advance(0.1)
		Test.eq(#container:GetChildren(), 1, "al quitarlo desaparece su modelo")
		b.world.assertNoErrors("ambientación")
	end
)

Test.case(
	"Cliente: sesión al azar (400 pulsaciones sobre lo que haya en pantalla) sin errores, con la misma semilla siempre",
	function()
		local b = boot(2011, function(p, Collection, C)
			p.coins = 5_000_000
			p.gems = 500
			p.tickets = 3
			p.run.earned = 1e9
			for i = 1, 14 do
				Collection.add(C, p, C.wisps[1 + (i % 6)].id, 1)
			end
		end)
		local rng = b.L.shared("Util").rng(12345)
		local clicks, enabled = 0, 0
		for step = 1, 400 do
			local name = PANELS[1 + math.floor(rng() * #PANELS)]
			if rng() < 0.25 then
				open(b, name)
			end
			local current = nil
			for _, nm in PANELS do
				local key = "panel" .. string.upper(string.sub(nm, 1, 1)) .. string.sub(nm, 2)
				if window(b, b.strings[key]).Visible then
					current = window(b, b.strings[key])
				end
			end
			local candidates = current
					and all(current, function(d)
						return d.ClassName == "TextButton" and d.Name ~= "Close"
					end)
				or {}
			if #candidates > 0 then
				local btn = candidates[1 + math.floor(rng() * #candidates)]
				clicks += 1
				if btn:GetAttribute("Enabled") ~= false then
					enabled += 1
				end
				btn.MouseButton1Click:Fire()
			end
			-- a veces cerrar la animación de huevos
			local overlay = b.gui:FindFirstChild("HatchOverlay")
			if overlay and rng() < 0.5 then
				overlay.MouseButton1Click:Fire()
			end
			b.world.advance(0.2 + rng() * 0.5)
			if step % 50 == 0 then
				Test.eq(
					#textProblems(b.root),
					0,
					"textos rotos tras " .. step .. " pasos: " .. table.concat(textProblems(b.root), " | ")
				)
			end
		end
		b.world.advance(10)
		b.world.assertNoErrors("sesión al azar")
		Test.truthy(
			clicks > 150 and enabled > 40,
			"la sesión realmente tocó botones (" .. clicks .. " pulsaciones, " .. enabled .. " con el botón activo)"
		)
		print(`  (sesión al azar: {clicks} pulsaciones, {enabled} activas)`)
	end
)
