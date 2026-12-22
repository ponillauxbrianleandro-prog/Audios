--!nocheck
-- Integridad del contenido GENERADO (Content, Theme, Strings) y de su cruce con el código: referencias, rangos, paridad es/en, contraste de la interfaz,
-- cobertura de textos y trazado del mundo. Pensado para correr dentro de un proyecto exportado (usa los módulos generados).
local fs = require("@lune/fs")
local serde = require("@lune/serde")
local Test = require("./lib/test")
local Boot = require("./lib/boot")

local b = Boot.new({ server = false })
local Content, Theme, Strings, L = b.Content, b.Theme, b.Strings, b.L
local Economy, Util = L.shared("Economy"), L.shared("Util")

local function isFinite(n)
	return type(n) == "number" and n == n and n ~= math.huge and n ~= -math.huge
end

local function isColor(c)
	if type(c) ~= "table" or #c ~= 3 then
		return false
	end
	for i = 1, 3 do
		if not isFinite(c[i]) or c[i] < 0 or c[i] > 255 or c[i] ~= math.floor(c[i]) then
			return false
		end
	end
	return true
end

local function sortedKeys(t)
	local keys = {}
	for k in t do
		table.insert(keys, k)
	end
	table.sort(keys)
	return keys
end

local function readSource(path)
	return fs.readFile(path)
end

-- Todo número que llegue al juego tiene que ser finito y todo valor tiene que poder viajar como JSON (sin funciones, ciclos ni NaN).
local function assertPlain(value, path, seen)
	local t = type(value)
	if t == "number" then
		Test.truthy(isFinite(value), path .. " no es un número finito")
	elseif t == "table" then
		Test.truthy(not seen[value], path .. " tiene un ciclo")
		seen[value] = true
		for k, v in value do
			Test.truthy(type(k) == "string" or type(k) == "number", path .. " tiene una clave rara")
			assertPlain(v, path .. "." .. tostring(k), seen)
		end
		seen[value] = nil
	elseif t ~= "string" and t ~= "boolean" then
		error(path .. " tiene un valor de tipo " .. t)
	end
end

-- Luminancia relativa y contraste WCAG: lo que hace legible el texto sobre cada fondo.
local function lum(c)
	local function f(v)
		v = v / 255
		return v <= 0.03928 and v / 12.92 or ((v + 0.055) / 1.055) ^ 2.4
	end
	return 0.2126 * f(c[1]) + 0.7152 * f(c[2]) + 0.0722 * f(c[3])
end

local function contrast(a, c)
	local x, y = lum(a), lum(c)
	if x < y then
		x, y = y, x
	end
	return (x + 0.05) / (y + 0.05)
end

-- ───────────────────────────────────────────────────────────── identidad y reglas generales
Test.case("Contenido: identidad, jugador, motas, evento, renacer, fusión y ganancias sin conexión", function()
	Test.truthy(
		type(Content.schema) == "number" and Content.schema == math.floor(Content.schema) and Content.schema >= 1,
		"schema"
	)
	Test.truthy(
		string.match(Content.id, "^[a-z0-9_]+$") ~= nil and #Content.id <= 40,
		"id apto para nombres de DataStore: " .. tostring(Content.id)
	)
	Test.truthy(type(Content.title) == "string" and #Content.title > 0 and #Content.title <= 40, "título")
	Test.truthy(Content.lang == "es" or Content.lang == "en", "idioma")
	Test.truthy(Strings[Content.lang] ~= nil, "hay textos para el idioma del contenido")
	Test.truthy(isFinite(Content.seed) and Content.seed == math.floor(Content.seed), "semilla del trazado")
	local p, m = Content.player, Content.motes
	Test.truthy(
		p.bagBase >= 10 and p.walkSpeed >= 12 and p.walkSpeed <= 40 and p.magnetBase >= 4,
		"valores iniciales del jugador"
	)
	Test.truthy(p.slotsBase >= 1 and p.slotsBase <= p.slotsMax and p.slotsMax <= 8, "casillas de compañeros")
	Test.truthy(p.inventoryMax >= 48 and p.inventoryMax <= 400, "inventario")
	Test.truthy(p.startTickets >= 0 and p.startTickets <= 5, "boletos iniciales")
	Test.truthy(
		m.value > 0
			and m.respawn >= 1
			and m.respawn <= 30
			and m.collectRadius >= 4
			and m.perZone >= 12
			and m.perZone <= 80
			and m.propsPerZone >= 0,
		"motas"
	)
	local e = Content.events
	Test.truthy(e.cycle > e.duration and e.duration > 0 and e.cycle >= 300, "ciclo del evento")
	Test.truthy(
		e.valueMult > 1
			and e.spawnMult >= 1
			and e.beaconGoalPerPlayer > 0
			and e.beaconBuff.luck > 0
			and e.beaconBuff.seconds > 0,
		"evento y baliza"
	)
	local r = Content.rebirth
	Test.truthy(r.baseCoins > 0 and r.multPer > 0 and r.gemsBase >= 0, "renacer")
	local steps = type(r.growth) == "number" and { r.growth } or r.growth
	Test.truthy(#steps >= 1, "razones de crecimiento del requisito")
	for i, g in steps do
		Test.truthy(isFinite(g) and g > 1, "el requisito de renacer tiene que crecer en cada paso (paso " .. i .. ")")
	end
	local Rebirth = L.shared("Rebirth")
	for n = 0, 12 do
		Test.truthy(
			Rebirth.requirement(Content, n + 1) > Rebirth.requirement(Content, n),
			"el requisito sube en el renacimiento " .. n
		)
	end
	local f = Content.fusion
	Test.eq(f.need, 3, "fusión de a tres")
	Test.eq(#f.tierMult, f.maxTier, "un multiplicador por escalón de fusión")
	for i = 1, #f.tierMult do
		Test.truthy(f.tierMult[i] > (f.tierMult[i - 1] or 0), "los escalones de fusión suben")
	end
	Test.truthy(
		Content.offline.capSeconds >= 3600 and Content.offline.efficiency > 0 and Content.offline.efficiency <= 1,
		"ganancias sin conexión"
	)
	Test.truthy(Content.gacha.maxBatch >= 1 and Content.gacha.maxBatch <= 10, "tanda máxima de huevos")
end)

Test.case(
	"Contenido: todo es serializable (sin NaN, infinitos, funciones ni ciclos) y Content/Theme/Strings viajan como JSON",
	function()
		for name, value in { Content = Content, Theme = Theme, Strings = Strings } do
			assertPlain(value, name, {})
			local text = serde.encode("json", value)
			Test.truthy(#text > 100, name .. " se codifica")
			local back = serde.decode("json", text)
			Test.eq(#serde.encode("json", back) > 0, true, name .. " vuelve a codificarse")
		end
	end
)

-- ───────────────────────────────────────────────────────────── zonas, mejoras, rarezas
Test.case("Contenido: zonas, mejoras y rarezas — ids únicos, orden, referencias y costos finitos", function()
	local seen = {}
	local last
	for i, z in Content.zones do
		Test.truthy(string.match(z.id, "^[a-z0-9_]+$") and not seen[z.id], "id de zona único: " .. tostring(z.id))
		seen[z.id] = true
		Test.truthy(#z.name > 0 and #z.props >= 1, "zona con nombre y adornos: " .. z.id)
		Test.truthy(z.valueMult > 0, "valor de zona")
		if last then
			Test.truthy(z.valueMult > last.valueMult, "el valor de las zonas sube: " .. z.id)
			Test.truthy(z.unlock.coins > last.unlock.coins, "el costo de las zonas sube: " .. z.id)
			Test.truthy(z.unlock.rebirths >= last.unlock.rebirths, "los renacimientos pedidos no bajan: " .. z.id)
		else
			Test.eq(z.unlock.coins, 0, "la primera zona es gratis")
			Test.eq(z.unlock.rebirths, 0, "la primera zona no pide renacer")
			Test.eq(z.valueMult, 1, "la primera zona vale ×1")
		end
		last = z
		Test.eq(i, Util.indexOf(Content.zones, "id", z.id), "índice")
	end
	Test.truthy(#Content.zones >= 3 and #Content.zones <= 6, "cantidad de zonas")
	-- tipos de adorno que el constructor del mundo sabe dibujar
	local known = {}
	for name in string.gmatch(readSource("src/server/World.luau"), "function props%.(%w+)%(") do
		known[name] = true
	end
	Test.truthy(known.tree and known.rock, "se leyeron los adornos de World.luau")
	for _, z in Content.zones do
		for _, kind in z.props do
			Test.truthy(known[kind], "adorno desconocido «" .. kind .. "» en " .. z.id)
		end
	end
	-- mejoras
	local need = { bag = true, speed = true, magnet = true, value = true, luck = true }
	local ids = {}
	for _, u in Content.upgrades do
		Test.truthy(not ids[u.id], "mejora repetida " .. u.id)
		ids[u.id] = true
		need[u.id] = nil
		Test.truthy(#u.name > 0 and #u.desc > 0, "textos de la mejora " .. u.id)
		Test.truthy(
			u.base > 0 and u.growth > 1 and u.growth <= 3 and u.max >= 5 and u.max <= 200 and u.perLevel > 0,
			"parámetros de " .. u.id
		)
		local prev = 0
		for level = 0, u.max - 1 do
			local cost = Economy.upgradeCost(u, level)
			Test.truthy(isFinite(cost) and cost > prev, `costo de {u.id} nivel {level} no crece ({cost} vs {prev})`)
			prev = cost
		end
		Test.truthy(prev < 1e15, `el último nivel de {u.id} cuesta demasiado ({prev})`)
	end
	Test.eq(next(need), nil, "faltan mejoras que la economía necesita")
	-- rarezas
	local rar = {}
	for i, r in Content.rarities do
		Test.truthy(not rar[r.id] and #r.name > 0 and isColor(r.color), "rareza " .. tostring(r.id))
		rar[r.id] = i
	end
	Test.eq(#Content.rarities, 6, "seis rarezas")
	Test.truthy(
		rar[Content.gacha.pityRarity] ~= nil and rar[Content.gacha.pityRarity] >= 3,
		"la rareza de garantía existe y no es trivial"
	)
end)

-- ───────────────────────────────────────────────────────────── compañeros y huevos
Test.case("Contenido: compañeros y huevos — referencias, pesos, garantía alcanzable y todo es obtenible", function()
	local rar = {}
	for i, r in Content.rarities do
		rar[r.id] = i
	end
	local zones, wisps = {}, {}
	for _, z in Content.zones do
		zones[z.id] = z
	end
	local names, byZone = {}, {}
	local shapes = {}
	for name in string.gmatch(readSource("src/shared/WispModel.luau"), "function shapes%.(%w+)%(") do
		shapes[name] = true
	end
	Test.truthy(shapes.round and shapes.fox, "se leyeron las formas de WispModel.luau")
	for _, w in Content.wisps do
		Test.truthy(
			string.match(w.id, "^[a-z0-9_]+$") and not wisps[w.id],
			"id de compañero único: " .. tostring(w.id)
		)
		wisps[w.id] = w
		Test.truthy(not names[w.name] and #w.name > 0, "nombre único: " .. tostring(w.name))
		names[w.name] = true
		Test.truthy(rar[w.rarity] ~= nil and zones[w.zone] ~= nil, "referencias de " .. w.id)
		Test.truthy(
			w.mult > 0 and isFinite(w.mult) and w.passive > 0 and w.passive < w.mult * 2,
			"multiplicadores de " .. w.id
		)
		Test.truthy(shapes[w.genome.shape], "forma desconocida «" .. tostring(w.genome.shape) .. "» en " .. w.id)
		Test.truthy(
			isColor(w.genome.body) and isColor(w.genome.accent) and w.genome.size >= 0.5 and w.genome.size <= 1.6,
			"genoma de " .. w.id
		)
		byZone[w.zone] = byZone[w.zone] or {}
		table.insert(byZone[w.zone], w)
	end
	-- dentro de una zona, más rareza = más multiplicador; entre zonas, la misma rareza vale más en la zona siguiente
	for zid, list in byZone do
		table.sort(list, function(x, y)
			return rar[x.rarity] < rar[y.rarity]
		end)
		for i = 2, #list do
			-- la misma rareza puede variar unos puntos entre especies; una rareza mayor siempre vale más
			if rar[list[i].rarity] > rar[list[i - 1].rarity] then
				Test.truthy(
					list[i].mult > list[i - 1].mult,
					`una rareza mayor no sube el multiplicador en {zid}: {list[i].id}`
				)
			end
		end
		Test.eq(#list, 8, "ocho compañeros por zona: " .. zid)
	end
	local firstOf = {}
	for i = 1, #Content.zones do
		local z = Content.zones[i]
		local best = 0
		for _, w in byZone[z.id] do
			best = math.max(best, w.mult)
		end
		firstOf[i] = best
		if i > 1 then
			Test.truthy(best > firstOf[i - 1], "el mejor compañero de la zona siguiente es mejor: " .. z.id)
		end
	end
	-- huevos
	local reachable = {}
	local seen = {}
	local pityIdx = rar[Content.gacha.pityRarity]
	for _, egg in Content.eggs do
		Test.truthy(
			not seen[egg.id] and string.match(egg.id, "^[a-z0-9_]+$"),
			"id de huevo único: " .. tostring(egg.id)
		)
		seen[egg.id] = true
		Test.truthy(zones[egg.zone] ~= nil and #egg.name > 0, "huevo " .. egg.id)
		local coins, gems = egg.cost.coins, egg.cost.gems
		Test.truthy(
			(coins ~= nil) ~= (gems ~= nil),
			"un huevo se paga con monedas o con gemas, no con ambas: " .. egg.id
		)
		Test.truthy(((coins or gems) or 0) > 0 and isFinite(coins or gems), "costo del huevo " .. egg.id)
		Test.truthy(egg.pityAt >= 3 and egg.pityAt <= 100, "garantía de " .. egg.id)
		Test.truthy(#egg.pool >= 3, "el huevo tiene variedad: " .. egg.id)
		local total, canPity = 0, false
		local perRarity = {}
		for _, entry in egg.pool do
			local w = wisps[entry.wisp]
			Test.truthy(w ~= nil, `el huevo {egg.id} nombra un compañero que no existe: {entry.wisp}`)
			Test.eq(w.zone, egg.zone, `el compañero {w.id} sale de un huevo de otra zona ({egg.id})`)
			Test.truthy(entry.weight > 0 and isFinite(entry.weight), "peso positivo")
			total += entry.weight
			reachable[w.id] = true
			perRarity[rar[w.rarity]] = (perRarity[rar[w.rarity]] or 0) + entry.weight
			canPity = canPity or rar[w.rarity] >= pityIdx
		end
		Test.truthy(math.abs(total - 100) < 0.5, `los pesos de {egg.id} suman {total} (se muestran como porcentajes)`)
		Test.truthy(
			canPity,
			"la garantía de " .. egg.id .. " no se puede cumplir: ningún compañero alcanza la rareza pedida"
		)
		if coins then
			-- huevo común: las rarezas más altas son más raras y nunca sobra una tirada gratis de la mejor
			local prev = math.huge
			for i = 1, 6 do
				local share = perRarity[i] or 0
				Test.truthy(share <= prev + 1e-9, `la probabilidad de la rareza {i} sube en {egg.id}`)
				prev = share
			end
			Test.truthy((perRarity[6] or 0) <= 3, "la rareza máxima es de menos del 3 %: " .. egg.id)
		end
	end
	for id in wisps do
		Test.truthy(reachable[id], "ningún huevo da el compañero " .. id)
	end
	-- los costos de huevo con monedas suben con la zona
	local last = 0
	for _, z in Content.zones do
		for _, egg in Content.eggs do
			if egg.zone == z.id and egg.cost.coins then
				Test.truthy(egg.cost.coins > last, "el huevo de " .. z.id .. " cuesta más que el de la zona anterior")
				last = egg.cost.coins
			end
		end
	end
end)

-- ───────────────────────────────────────────────────────────── misiones, regalo diario, códigos
local REWARD_KEYS = { coins = true, gems = true, tickets = true, luckSeconds = true }

local function checkReward(reward, label)
	Test.truthy(type(reward) == "table" and next(reward) ~= nil, label .. ": premio vacío")
	for k, v in reward do
		Test.truthy(REWARD_KEYS[k], `{label}: premio desconocido «{k}»`)
		Test.truthy(isFinite(v) and v > 0 and v == math.floor(v) and v <= 1e9, `{label}: cantidad inválida de {k}`)
	end
end

Test.case("Contenido: misiones, regalo diario y códigos", function()
	local kinds = { collect = true, sell = true, hatch = true, upgrade = true }
	Test.truthy(Content.quests.perDay >= 1 and Content.quests.perDay <= #Content.quests.templates, "misiones por día")
	for i, q in Content.quests.templates do
		Test.truthy(kinds[q.kind], "tipo de misión desconocido «" .. tostring(q.kind) .. "»")
		Test.truthy(q.base >= 1 and q.per >= 0, "meta de la misión " .. i)
		checkReward(q.reward, "misión " .. i)
	end
	Test.eq(#Content.daily.rewards, 7, "siete días de regalo")
	for i, r in Content.daily.rewards do
		checkReward(r, "regalo diario " .. i)
	end
	local seen = {}
	Test.truthy(#Content.codes >= 1, "hay códigos de canje")
	for _, c in Content.codes do
		Test.truthy(
			string.match(c.code, "^[A-Z0-9]+$") and #c.code >= 3 and #c.code <= 20,
			"formato del código " .. tostring(c.code)
		)
		Test.truthy(not seen[c.code], "código repetido " .. c.code)
		seen[c.code] = true
		checkReward(c.reward, "código " .. c.code)
	end
end)

Test.case(
	"Contenido: la economía no se desborda en el máximo (mejoras al tope, 50 renacimientos y todo equipado al nivel máximo)",
	function()
		local Profile = L.shared("Profile")
		local p = Profile.default(Content, 0)
		for _, u in Content.upgrades do
			p.upgrades[u.id] = u.max
		end
		p.rebirths = 50
		local best = {}
		for _, w in Content.wisps do
			table.insert(best, w)
		end
		table.sort(best, function(x, y)
			return x.mult > y.mult
		end)
		for i = 1, Content.player.slotsMax do
			local id = "w" .. i
			p.wisps[id] = { kind = best[i].id, tier = Content.fusion.maxTier }
			table.insert(p.equipped, id)
		end
		local top = Content.zones[#Content.zones]
		local value = Economy.moteValue(Content, p, top.id, 0, Content.events.valueMult)
		local capacity = Economy.bagCapacity(Content, p)
		Test.truthy(isFinite(value) and value > 0, "valor de una mota en el máximo")
		Test.truthy(value * capacity < 1e15, `una venta en el máximo ({value * capacity}) pasa del tope del perfil`)
		Test.truthy(
			isFinite(Economy.passive(Content, p)) and Economy.speed(Content, p) <= 60,
			"velocidad máxima razonable (" .. Economy.speed(Content, p) .. ")"
		)
		Test.truthy(Economy.magnet(Content, p) <= 60, "radio del imán máximo razonable")
		Test.truthy(Economy.luck(Content, p, 0, 0) <= 1.5, "suerte máxima razonable")
		local Rebirth = L.shared("Rebirth")
		Test.truthy(isFinite(Rebirth.requirement(Content, 20)), "requisito de renacer lejano")
	end
)

-- ───────────────────────────────────────────────────────────── tema y textos
Test.case(
	"Tema: colores válidos, zonas del tema = zonas del contenido, iluminación completa y texto legible sobre cada fondo",
	function()
		local ui = Theme.ui
		for _, k in { "bg", "panel", "panel2", "stroke", "accent", "accent2", "text", "sub", "good", "bad" } do
			Test.truthy(isColor(ui[k]), "color de interfaz inválido: " .. k)
		end
		for _, z in Content.zones do
			local t = Theme.zones[z.id]
			Test.truthy(t ~= nil, "el tema no tiene la zona " .. z.id)
			for _, k in { "ground", "rim", "accent", "foliage", "trunk", "glow" } do
				Test.truthy(isColor(t[k]), `color {k} de {z.id}`)
			end
		end
		for k in Theme.zones do
			Test.truthy(Util.find(Content.zones, "id", k), "el tema tiene una zona que el contenido no tiene: " .. k)
		end
		for _, k in { "ground", "rim", "lantern" } do
			Test.truthy(isColor(Theme.hub[k]), "color de la isla central: " .. k)
		end
		local l = Theme.lighting
		Test.truthy(
			l.ClockTime >= 0 and l.ClockTime <= 24 and l.Brightness >= 0 and l.Brightness <= 10,
			"hora y brillo"
		)
		Test.truthy(
			isColor(l.Ambient) and isColor(l.OutdoorAmbient) and isColor(l.ColorShift_Top),
			"colores de iluminación"
		)
		Test.truthy(
			l.Atmosphere.Density >= 0
				and l.Atmosphere.Density <= 1
				and isColor(l.Atmosphere.Color)
				and isColor(l.Atmosphere.Decay),
			"atmósfera"
		)
		Test.truthy(
			l.Bloom.Intensity >= 0 and l.Bloom.Intensity <= 3 and l.Bloom.Size >= 0 and l.Bloom.Threshold >= 0,
			"bloom"
		)
		Test.truthy(
			isColor(l.ColorCorrection.TintColor)
				and math.abs(l.ColorCorrection.Contrast) <= 1
				and math.abs(l.ColorCorrection.Saturation) <= 1,
			"corrección de color"
		)
		-- legibilidad (WCAG): texto claro sobre paneles oscuros y sobre fondos de botón; colores de texto sobre el panel
		local checks = {
			{ "texto/fondo", ui.text, ui.bg, 7 },
			{ "texto/panel", ui.text, ui.panel, 7 },
			{ "texto/panel2", ui.text, ui.panel2, 7 },
			{ "secundario/panel", ui.sub, ui.panel, 4.5 },
			{ "bueno/panel", ui.good, ui.panel, 4.5 },
			{ "texto/botón principal", ui.text, ui.accent, 3.5 },
			{ "texto/botón alterno", ui.text, ui.accent2, 3.5 },
			{ "texto/botón de peligro", ui.text, ui.bad, 3.5 },
		}
		for _, z in Content.zones do
			table.insert(checks, { "acento de " .. z.id .. "/panel", Theme.zones[z.id].accent, ui.panel, 4.5 })
		end
		for _, c in checks do
			local ratio = contrast(c[2], c[3])
			Test.truthy(ratio >= c[4], string.format("contraste %s = %.2f (mínimo %.1f)", c[1], ratio, c[4]))
		end
	end
)

-- Marcadores de formato (%d, %s, %.2f…) en orden: tienen que coincidir entre idiomas o string.format fallaría o mostraría datos cruzados.
local function specifiers(text)
	local out = {}
	for spec in string.gmatch(string.gsub(text, "%%%%", ""), "%%[%d%.%-]*[sdfi]") do
		table.insert(out, spec)
	end
	return table.concat(out, " ")
end

Test.case("Textos: español e inglés tienen las mismas claves, tipos y marcadores de formato", function()
	local es, en = Strings.es, Strings.en
	Test.eq(table.concat(sortedKeys(es), ","), table.concat(sortedKeys(en), ","), "mismas claves en es y en")
	local count = 0
	for key, value in es do
		count += 1
		Test.eq(type(en[key]), type(value), "tipo de " .. key)
		if type(value) == "string" then
			Test.truthy(#value > 0 and #en[key] > 0, "texto vacío en " .. key)
			Test.eq(
				specifiers(value),
				specifiers(en[key]),
				`marcadores de formato de «{key}» distintos entre idiomas`
			)
			Test.truthy(
				not string.find(value, "TODO", 1, true) and not string.find(en[key], "TODO", 1, true),
				"texto pendiente en " .. key
			)
		elseif type(value) == "table" then
			Test.eq(table.concat(sortedKeys(value), ","), table.concat(sortedKeys(en[key]), ","), "claves de " .. key)
			for k, v in value do
				Test.truthy(type(v) == "string" and #v > 0 and #en[key][k] > 0, `texto vacío en {key}.{k}`)
			end
		end
	end
	Test.truthy(count >= 50, "hay textos (" .. count .. " claves)")
	-- los nombres que aparecen en pantalla no se pasan de largo: caben en la interfaz
	for _, w in Content.wisps do
		Test.truthy(#w.name <= 28, "nombre demasiado largo: " .. w.name)
	end
	for _, z in Content.zones do
		Test.truthy(#z.name <= 28, "nombre de zona demasiado largo: " .. z.name)
	end
end)

Test.case(
	"Textos: cada código de error que puede devolver el servidor tiene mensaje, y cada texto que usa el cliente existe",
	function()
		local err = Strings[Content.lang].err
		Test.truthy(err.generic ~= nil, "mensaje genérico")
		-- códigos de error devueltos por la lógica (return false, "codigo") y por el contrato de remotos
		local codes = {}
		for _, path in
			{
				"src/server/Game.luau",
				"src/shared/Collection.luau",
				"src/shared/Gacha.luau",
				"src/shared/Zones.luau",
				"src/shared/Codes.luau",
				"src/shared/Rebirth.luau",
				"src/shared/Daily.luau",
				"src/shared/Quests.luau",
				"src/shared/Remotes.luau",
			}
		do
			local source = readSource(path)
			for code in string.gmatch(source, 'return false, "([a-z_]+)"') do
				codes[code] = path
			end
			for code in string.gmatch(source, 'return nil, "([a-z_]+)"') do
				codes[code] = path
			end
			for code in string.gmatch(source, 'err = "([a-z_]+)"') do
				codes[code] = path
			end
		end
		-- estados internos que el cliente nunca ve (la sesión terminó porque el jugador ya se fue)
		local INTERNAL = { left = true }
		local n, absent = 0, {}
		for code, path in codes do
			if not INTERNAL[code] then
				n += 1
				if err[code] == nil then
					table.insert(absent, `{code} ({path})`)
				end
			end
		end
		table.sort(absent)
		Test.eq(#absent, 0, "errores del servidor sin mensaje: " .. table.concat(absent, ", "))
		Test.truthy(n >= 20, "se leyeron los códigos de error (" .. n .. ")")
		-- claves de texto que el código del cliente y del servidor usan: strings.xxx o s.xxx
		local es = Strings.es
		local missing = {}
		for _, path in
			{
				"src/client/Hud.client.luau",
				"src/client/Panels.luau",
				"src/client/Hatch.luau",
				"src/client/Ambience.client.luau",
				"src/server/World.luau",
				"src/server/Main.server.luau",
			}
		do
			local source = readSource(path)
			for _, alias in { "strings", "s" } do
				if
					alias == "strings"
					or string.find(source, "local s = ", 1, true)
					or string.find(source, "local s=", 1, true)
				then
					for key in string.gmatch(source, "%f[%w_]" .. alias .. "%.([%a_][%w_]*)") do
						if es[key] == nil then
							missing[path .. ": " .. alias .. "." .. key] = true
						end
					end
				end
			end
		end
		local list = sortedKeys(missing)
		Test.eq(#list, 0, "textos usados pero inexistentes: " .. table.concat(list, ", "))
	end
)

-- ───────────────────────────────────────────────────────────── trazado del mundo
Test.case(
	"Mundo: el trazado es determinista, cabe lo pedido, las zonas no se pisan y los puentes llegan de la isla central a cada zona",
	function()
		local Layout = L.shared("Layout")
		local a = Layout.build(Content, Content.seed)
		local c = Layout.build(Content, Content.seed)
		Test.eq(serde.encode("json", a), serde.encode("json", c), "mismo contenido y semilla → mismo mundo")
		local other = Layout.build(Content, Content.seed + 1)
		Test.truthy(serde.encode("json", a) ~= serde.encode("json", other), "otra semilla → otro mundo")
		for _, layout in { a, other } do
			for i, id in layout.order do
				local z = layout.zones[id]
				Test.eq(#z.motes, Content.motes.perZone, "motas de " .. id)
				Test.eq(#z.props, Content.motes.propsPerZone, "adornos de " .. id)
				local ids = {}
				for _, m in z.motes do
					Test.truthy(not ids[m.id], "id de mota repetido " .. m.id)
					ids[m.id] = true
					Test.truthy(Layout.distance(m, z) <= z.radius, "mota fuera de su zona: " .. m.id)
					Test.truthy(
						Layout.distance(m, layout.hub) > layout.hub.radius + 5,
						"mota encima de la isla central: " .. m.id
					)
				end
				for j = i + 1, #layout.order do
					local o = layout.zones[layout.order[j]]
					Test.truthy(
						Layout.distance(z, o) > z.radius + o.radius + 12,
						`las zonas {id} y {layout.order[j]} se pisan`
					)
				end
				Test.truthy(
					Layout.distance(z, layout.hub) > z.radius + layout.hub.radius + 20,
					"zona pegada a la isla central: " .. id
				)
				Test.eq(layout.bridges[i].from ~= nil and layout.bridges[i].to ~= nil, true, "puente de " .. id)
			end
		end
	end
)
