--!nocheck
-- Lógica pura del juego (sin servicios de Roblox). Cada comprobación importante lleva un control que debe fallar si se rompe la regla.
local serde = require("@lune/serde")
local Test = require("./lib/test")
local Loader = require("./lib/loader")
local fixture = require("./fixtures")

local L = Loader.new({ shared = "src/shared", server = "src/server" }, {})
local Util, Format, RateLimit = L.shared("Util"), L.shared("Format"), L.shared("RateLimit")
local Profile, Economy, Collection = L.shared("Profile"), L.shared("Economy"), L.shared("Collection")
local Gacha, Rebirth, Zones = L.shared("Gacha"), L.shared("Rebirth"), L.shared("Zones")
local Quests, Daily, Codes = L.shared("Quests"), L.shared("Daily"), L.shared("Codes")
local Events, Remotes, Layout = L.shared("Events"), L.shared("Remotes"), L.shared("Layout")

local C = fixture
local NOW = 1_700_000_000
local function fresh()
	return Profile.default(C, NOW)
end

-- ─────────────────────────────────────────────────────────────── Util / Format / RateLimit
Test.case("Util.isFinite y sane rechazan NaN, infinito, texto y nil", function()
	for _, bad in { 0 / 0, math.huge, -math.huge, "5", true, {}, false } do
		Test.eq(Util.isFinite(bad), false)
	end
	Test.eq(Util.isFinite(0), true)
	Test.eq(Util.sane(0 / 0, 0, 10), 0)
	Test.eq(Util.sane(math.huge, 0, 10, 3), 3)
	Test.eq(Util.sane(99, 0, 10), 10)
	Test.eq(Util.sane(-5, 0, 10), 0)
end)

Test.case(
	"Util.rng es determinista, está en [0,1) y es razonablemente uniforme; otra semilla da otra secuencia",
	function()
		local a, b, c = Util.rng(42), Util.rng(42), Util.rng(43)
		local same, diff, sum, lo, hi = true, false, 0, 1, 0
		for _ = 1, 100000 do
			local x, y, z = a(), b(), c()
			if x ~= y then
				same = false
			end
			if x ~= z then
				diff = true
			end
			sum += x
			lo, hi = math.min(lo, x), math.max(hi, x)
		end
		Test.truthy(same, "misma semilla")
		Test.truthy(diff, "otra semilla")
		Test.truthy(lo >= 0 and hi < 1, "rango")
		Test.near(sum / 100000, 0.5, 0.01, "media")
	end
)

Test.case("Format.number: abrevia con 3 cifras y no produce «1000K»", function()
	local cases = {
		{ 0, "0" },
		{ 999, "999" },
		{ 1000, "1K" },
		{ 1234, "1.23K" },
		{ 12345, "12.3K" },
		{ 123456, "123K" },
		{ 999999, "1M" },
		{ 1.5e6, "1.5M" },
		{ 2e12, "2T" },
		{ -1500, "-1.5K" },
	}
	for _, c in cases do
		Test.eq(Format.number(c[1]), c[2], tostring(c[1]))
	end
	Test.eq(Format.number(0 / 0), "0")
	Test.eq(Format.duration(59), "59s")
	Test.eq(Format.duration(125), "2m 05s")
	Test.eq(Format.duration(7500), "2h 05m")
end)

Test.case("RateLimit: ráfaga, recarga, aislamiento por clave y reloj hacia atrás", function()
	local rl = RateLimit.new(2, 3)
	for _ = 1, 3 do
		Test.truthy(rl:take("a", 100))
	end
	Test.eq(rl:take("a", 100), false, "la ráfaga se agota")
	Test.truthy(rl:take("b", 100), "otra clave no se ve afectada")
	Test.eq(rl:take("a", 100.4), false, "0.4 s → 0.8 fichas")
	Test.truthy(rl:take("a", 100.6), "1.2 fichas")
	Test.eq(rl:take("a", 50), false, "un reloj que retrocede no regala fichas")
	rl:forget("a")
	Test.truthy(rl:take("a", 50), "tras olvidar la clave vuelve a tener ráfaga")
end)

-- ─────────────────────────────────────────────────────────────── Profile
Test.case("Profile.default es JSON válido (claves de texto) y sobrevive ida y vuelta", function()
	local p = fresh()
	local back = serde.decode("json", serde.encode("json", p))
	Test.eq(back.coins, 0)
	Test.eq(back.zones.a, true)
	Test.eq(back.upgrades.bag, 0)
	local back2 = Profile.migrate(back, C, NOW)
	Test.eq(serde.encode("json", back2) ~= nil, true)
end)

Test.case(
	"Profile.migrate: nil → perfil nuevo; versión futura → rechazo sin tocar; datos corruptos → rechazo",
	function()
		local p, err = Profile.migrate(nil, C, NOW)
		Test.truthy(p and not err)
		local future = { v = 99, coins = 5 }
		local q, err2 = Profile.migrate(future, C, NOW)
		Test.eq(q, nil)
		Test.eq(err2, "future_version")
		Test.eq(future.coins, 5, "el original queda intacto")
		local _, err3 = Profile.migrate("hola", C, NOW)
		Test.eq(err3, "corrupt")
		local old = Profile.migrate({ v = 1, coins = 77 }, C, NOW)
		Test.eq(old.coins, 77)
		Test.truthy(old.daily and old.quests and old.boosts, "campos faltantes se completan")
	end
)

Test.case("Profile.sanitize corrige NaN, negativos, desbordes, referencias inválidas y exceso de casillas", function()
	local p = fresh()
	p.coins, p.gems, p.tickets = 0 / 0, -50, math.huge
	p.upgrades.bag = 999
	p.upgrades.fantasma = 4
	p.wisps = {
		["1"] = { kind = "w1", tier = 1 },
		["2"] = { kind = "nope", tier = 1 },
		["3"] = { kind = "w3", tier = 9 },
		["x"] = { kind = "w1", tier = 1 },
	}
	p.equipped = { "1", "1", "2", "3", "9" }
	p.zones = { zzz = true }
	p.pity = { egg_a = -3, egg_z = 5 }
	p.nextId = 1
	Profile.sanitize(p, C)
	Test.eq(p.coins, 0)
	Test.eq(p.gems, 0)
	Test.eq(p.tickets, 0)
	Test.eq(p.upgrades.bag, 5)
	Test.eq(p.upgrades.fantasma, nil)
	Test.eq(p.wisps["2"], nil)
	Test.eq(p.wisps["x"], nil)
	Test.eq(p.wisps["3"].tier, 3)
	Test.eq(table.concat(p.equipped, ","), "1,3")
	Test.eq(p.zones.zzz, nil)
	Test.eq(p.zones.a, true)
	Test.eq(p.pity.egg_a, 0)
	Test.eq(p.pity.egg_z, nil)
	Test.truthy(p.nextId > 3)
end)

-- ─────────────────────────────────────────────────────────────── Economy
Test.case("Economy: costos, multiplicadores y valor de una mota se componen como se espera", function()
	local p = fresh()
	local bag = Economy.upgradeDef(C, "bag")
	Test.eq(Economy.upgradeCost(bag, 0), 10)
	Test.eq(Economy.upgradeCost(bag, 2), 23)
	p.upgrades.value = 2
	p.rebirths = 2
	p.wisps = { ["1"] = { kind = "w3", tier = 2 } }
	p.equipped = { "1" }
	-- 1 × zona b (5) × (1+0.25×2) × (1 + 0.5×2) × (1 + 0.5×2) = 5 × 1.5 × 2 × 2
	Test.near(Economy.moteValue(C, p, "b", NOW), 30, 1e-9)
	Test.near(Economy.moteValue(C, p, "b", NOW, 2), 60, 1e-9, "el evento multiplica")
	p.boosts.value = { mult = 3, untilT = NOW + 10 }
	Test.near(Economy.moteValue(C, p, "b", NOW), 90, 1e-9, "refuerzo activo")
	Test.near(Economy.moteValue(C, p, "b", NOW + 11), 30, 1e-9, "refuerzo vencido")
	Test.eq(Economy.bagCapacity(C, p), 10)
	p.upgrades.bag = 3
	Test.eq(Economy.bagCapacity(C, p), 25)
	Test.eq(Economy.slots(C, p), 4)
	p.rebirths = 9
	Test.eq(Economy.slots(C, p), 4, "tope de casillas")
end)

Test.case("Economy.offline respeta el tope de tiempo y la eficiencia; sin compañeros no hay ganancia", function()
	local p = fresh()
	Test.eq(Economy.offline(C, p, 99999), 0)
	p.wisps = { ["1"] = { kind = "w3", tier = 1 } }
	p.equipped = { "1" }
	Test.eq(Economy.passive(C, p), 2)
	Test.eq(Economy.offline(C, p, 100), 100)
	Test.eq(Economy.offline(C, p, 28800), 28800)
	Test.eq(Economy.offline(C, p, 10 * 28800), 28800, "tope de 8 h")
	Test.eq(Economy.offline(C, p, -50), 0)
end)

-- ─────────────────────────────────────────────────────────────── Colección
Test.case("Collection: alta, límites de inventario y de casillas, y autoequipar", function()
	local p = fresh()
	local ids = {}
	for i = 1, 12 do
		local ok, _, id = Collection.add(C, p, i % 2 == 0 and "w3" or "w1")
		Test.truthy(ok)
		table.insert(ids, id)
	end
	local ok, err = Collection.add(C, p, "w1")
	Test.eq(ok, false)
	Test.eq(err, "inventory_full")
	Test.truthy(Collection.equip(C, p, ids[1]))
	Test.truthy(Collection.equip(C, p, ids[2]))
	local ok2, err2 = Collection.equip(C, p, ids[3])
	Test.eq(ok2, false)
	Test.eq(err2, "no_free_slot")
	Test.eq(select(2, Collection.equip(C, p, ids[1])), "already_equipped")
	Test.eq(select(2, Collection.equip(C, p, "999")), "unknown_wisp")
	Test.eq(select(2, Collection.equip(C, p, 5)), "unknown_wisp")
	Collection.autoEquip(C, p)
	Test.eq(#p.equipped, 2)
	for _, id in p.equipped do
		Test.eq(p.wisps[id].kind, "w3", "autoequipar elige los de mayor multiplicador")
	end
	Test.truthy(Collection.unequip(p, p.equipped[1]))
	Test.eq(select(2, Collection.unequip(p, "nada")), "not_equipped")
end)

Test.case(
	"Collection.fuse: 3 iguales → 1 de nivel superior; prefiere gastar los no equipados; errores claros",
	function()
		local p = fresh()
		local ids = {}
		for _ = 1, 4 do
			local _, _, id = Collection.add(C, p, "w1")
			table.insert(ids, id)
		end
		Collection.equip(C, p, ids[1])
		local ok, _, newId = Collection.fuse(C, p, "w1", 1)
		Test.truthy(ok)
		Test.eq(p.wisps[newId].tier, 2)
		Test.eq(Collection.count(p), 2, "4 − 3 + 1")
		Test.truthy(p.wisps[ids[1]], "el equipado se conservó (se gastaron los libres)")
		Test.eq(p.stats.fused, 1)
		Test.eq(select(2, Collection.fuse(C, p, "w1", 1)), "not_enough_copies")
		Test.eq(select(2, Collection.fuse(C, p, "w1", 3)), "max_tier")
		Test.eq(select(2, Collection.fuse(C, p, "zzz", 1)), "unknown_wisp")
		Test.eq(select(2, Collection.fuse(C, p, "w1", 1.5)), "bad_args")
		Test.eq(select(2, Collection.fuse(C, p, 7, 1)), "bad_args")
		-- una copia menos que el mínimo: no fusiona y no toca nada (el límite exacto)
		local r = fresh()
		for _ = 1, C.fusion.need - 1 do
			Collection.add(C, r, "w1")
		end
		Test.eq(select(2, Collection.fuse(C, r, "w1", 1)), "not_enough_copies", "una copia menos que el mínimo")
		Test.eq(Collection.count(r), C.fusion.need - 1, "no gastó nada")
		Test.eq(r.stats.fused, 0, "no cuenta como fusión")
		-- con solo equipados también funciona y los quita del equipo
		local q = fresh()
		for _ = 1, 3 do
			local _, _, id = Collection.add(C, q, "w2")
			Collection.equip(C, q, id)
		end
		Test.truthy(Collection.fuse(C, q, "w2", 1))
		Test.eq(Collection.count(q), 1)
		Test.eq(#q.equipped, 1, "el resultado ocupa una casilla libre")
	end
)

-- ─────────────────────────────────────────────────────────────── Huevos
local function chiSquare(counts, probs, n)
	local x = 0
	for k, pr in probs do
		local e = pr * n
		x += (counts[k] - e) ^ 2 / e
	end
	return x
end

Test.case(
	"Gacha: la distribución medida coincide con la teórica (χ²) y el control con otra distribución NO",
	function()
		local egg = C.eggs[1]
		local rng = Util.rng(2024)
		local n = 60000
		local counts = { w1 = 0, w2 = 0, w3 = 0, w4 = 0 }
		for _ = 1, n do
			local p = fresh() -- sin piedad acumulada: cada tirada parte de cero
			local def = Gacha.roll(C, p, egg, rng, 0)
			counts[def.id] += 1
		end
		local probs = { w1 = 0.6, w2 = 0.3, w3 = 0.09, w4 = 0.01 }
		Test.truthy(chiSquare(counts, probs, n) < 16.3, "χ² (3 g.l., p=0.001) = " .. chiSquare(counts, probs, n)) -- sin sesgo
		local wrong = { w1 = 0.55, w2 = 0.3, w3 = 0.13, w4 = 0.02 }
		Test.truthy(chiSquare(counts, wrong, n) > 16.3, "el control debe detectar otra distribución")
	end
)

Test.case("Gacha: la suerte desplaza probabilidad hacia lo raro y nunca elimina lo común", function()
	local egg = C.eggs[1]
	local function share(luck, id)
		local list, total = Gacha.weights(C, egg, luck)
		for _, it in list do
			if it.def.id == id then
				return it.weight / total
			end
		end
	end
	Test.truthy(share(1, "w4") > share(0, "w4") * 2)
	Test.truthy(share(1, "w1") < share(0, "w1"))
	Test.truthy(share(1, "w1") > 0.1)
	Test.near(share(-5, "w4"), share(0, "w4"), 1e-12, "suerte negativa se trata como 0")
end)

Test.case(
	"Gacha: piedad — tras pityAt tiradas sin rareza alta, la siguiente la garantiza y reinicia la cuenta",
	function()
		local p = fresh()
		local egg = C.eggs[1]
		local lowest = function()
			return 0
		end
		for i = 1, egg.pityAt - 1 do
			local def, guaranteed = Gacha.roll(C, p, egg, lowest, 0)
			Test.eq(def.rarity, "common", "tirada " .. i)
			Test.eq(guaranteed, false)
			Test.eq(p.pity.egg_a, i)
		end
		local def, guaranteed = Gacha.roll(C, p, egg, lowest, 0)
		Test.truthy(def.rarity ~= "common", "la tirada garantizada")
		Test.eq(guaranteed, true)
		Test.eq(p.pity.egg_a, 0)
		-- control: sin piedad, el mismo azar sigue dando común
		local q = fresh()
		local egg2 = table.clone(egg)
		egg2.pityAt = 10 ^ 9
		for _ = 1, 20 do
			Test.eq(Gacha.roll(C, q, egg2, lowest, 0).rarity, "common")
		end
	end
)

Test.case("Gacha.hatch: validaciones, cobro atómico y uso de boleto gratis", function()
	local rng = Util.rng(7)
	local p = fresh()
	local function snapshot()
		return serde.encode("json", p)
	end
	local before = snapshot()
	for _, bad in { 0, 11, 1.5, -1, "3", 0 / 0, math.huge, nil } do
		local ok, err = Gacha.hatch(C, p, "egg_a", bad, rng, NOW)
		Test.eq(ok, false)
		Test.eq(err, "bad_count")
	end
	Test.eq(select(2, Gacha.hatch(C, p, "nope", 1, rng, NOW)), "unknown_egg")
	Test.eq(select(2, Gacha.hatch(C, p, 5, 1, rng, NOW)), "unknown_egg")
	Test.eq(select(2, Gacha.hatch(C, p, "egg_a", 1, rng, NOW)), "not_enough_funds")
	Test.eq(select(2, Gacha.hatch(C, p, "egg_b", 1, rng, NOW)), "zone_locked")
	Test.eq(snapshot(), before, "los intentos fallidos no cambian nada")
	p.coins = 350
	local ok, _, res = Gacha.hatch(C, p, "egg_a", 3, rng, NOW)
	Test.truthy(ok)
	Test.eq(#res, 3)
	Test.eq(p.coins, 50)
	Test.eq(Collection.count(p), 3)
	Test.eq(p.stats.hatched, 3)
	p.tickets = 1
	local ok2 = Gacha.hatch(C, p, "egg_a", 1, rng, NOW)
	Test.truthy(ok2)
	Test.eq(p.coins, 50, "el boleto cubre el huevo")
	Test.eq(p.tickets, 0)
	p.coins = 10000
	for _ = 1, 8 do
		Gacha.hatch(C, p, "egg_a", 1, rng, NOW)
	end
	local count = Collection.count(p)
	local coins = p.coins
	Test.eq(select(2, Gacha.hatch(C, p, "egg_a", 5, rng, NOW)), "inventory_full")
	Test.eq(p.coins, coins, "no cobra si no entra")
	Test.eq(Collection.count(p), count)
end)

-- ─────────────────────────────────────────────────────────────── Renacer, zonas, misiones, diario, códigos, eventos
Test.case("Rebirth: requisito creciente, reinicio selectivo y permanencia de lo importante", function()
	local p = fresh()
	Test.eq(Rebirth.requirement(C, 0), 1000)
	Test.eq(Rebirth.requirement(C, 3), 8000)
	Test.eq(select(2, Rebirth.perform(C, p, NOW)), "not_ready")
	p.run.earned, p.coins = 999, 999
	Test.eq(Rebirth.can(C, p), false)
	p.run.earned = 1500
	p.coins = 700
	p.upgrades.bag = 3
	p.bag = { count = 4, value = 12 }
	p.zones.b = true
	Collection.add(C, p, "w3")
	p.codes.HOLA = NOW
	local ok, _, gems = Rebirth.perform(C, p, NOW + 5)
	Test.truthy(ok)
	Test.eq(gems, 5)
	Test.eq(p.rebirths, 1)
	Test.eq(p.gems, 5)
	Test.eq(p.coins, 0)
	Test.eq(p.upgrades.bag, 0)
	Test.eq(p.bag.count, 0)
	Test.eq(p.zones.b, nil)
	Test.eq(p.run.earned, 0)
	Test.eq(Collection.count(p), 1, "los compañeros se conservan")
	Test.truthy(p.codes.HOLA, "los códigos canjeados se conservan")
	Test.near(Economy.rebirthMult(C, p), 1.5, 1e-9)
	Test.eq(Rebirth.can(C, p), false)
	Test.near(Rebirth.progress(C, p), 0, 1e-9)
end)

Test.case("Zones.buy: orden de validaciones y cobro", function()
	local p = fresh()
	Test.eq(select(2, Zones.buy(C, p, "x")), "unknown_zone")
	Test.eq(select(2, Zones.buy(C, p, 3)), "unknown_zone")
	Test.eq(select(2, Zones.buy(C, p, "a")), "already_owned")
	Test.eq(select(2, Zones.buy(C, p, "c")), "need_rebirths")
	Test.eq(select(2, Zones.buy(C, p, "b")), "not_enough_coins")
	p.coins = 1500
	Test.truthy(Zones.buy(C, p, "b"))
	Test.eq(p.coins, 500)
	Test.eq(p.zones.b, true)
end)

Test.case("Quests: las del día son las mismas para todos, cambian con el día y se reclaman una sola vez", function()
	local a, b = fresh(), fresh()
	Quests.ensure(C, a, NOW)
	Quests.ensure(C, b, NOW + 3600)
	Test.eq(#a.quests.list, 2)
	for i = 1, 2 do
		Test.eq(a.quests.list[i].kind, b.quests.list[i].kind)
		Test.eq(a.quests.list[i].target, b.quests.list[i].target)
	end
	local c = fresh()
	local differs = false
	for d = 1, 20 do
		Quests.ensure(C, c, NOW + d * 86400)
		if c.quests.list[1].kind ~= a.quests.list[1].kind or c.quests.list[1].target ~= a.quests.list[1].target then
			differs = true
		end
	end
	Test.truthy(differs, "control: otros días generan otras misiones")
	Test.eq(Quests.ensure(C, a, NOW + 10), false, "mismo día: no regenera")
	local q = a.quests.list[1]
	Test.eq(select(2, Quests.claim(a, 1)), "not_done")
	Quests.record(a, q.kind, 10 ^ 6)
	Test.eq(q.progress, q.target, "el progreso se limita a la meta")
	local before = a.coins + a.gems + a.tickets
	Test.truthy(Quests.claim(a, 1))
	Test.truthy(a.coins + a.gems + a.tickets > before)
	Test.eq(select(2, Quests.claim(a, 1)), "already_claimed")
	Test.eq(select(2, Quests.claim(a, 9)), "unknown_quest")
	Test.eq(select(2, Quests.claim(a, "1")), "unknown_quest")
end)

Test.case("Daily: racha por días UTC consecutivos, reinicio al faltar y ciclo de 7", function()
	local p = fresh()
	local day0 = 19000 * 86400 + 100
	Test.truthy(Daily.status(C, p, day0).available)
	local ok, _, r1 = Daily.claim(C, p, day0)
	Test.truthy(ok)
	Test.eq(r1.coins, 100)
	Test.eq(r1.streak, 1)
	Test.eq(select(2, Daily.claim(C, p, day0 + 3600)), "already_claimed")
	local _, _, r2 = Daily.claim(C, p, day0 + 86400)
	Test.eq(r2.streak, 2)
	Test.eq(r2.coins, 200)
	local _, _, r3 = Daily.claim(C, p, day0 + 3 * 86400)
	Test.eq(r3.streak, 1, "faltó un día: se reinicia")
	Test.eq(r3.coins, 100)
	for d = 4, 9 do
		Daily.claim(C, p, day0 + d * 86400)
	end
	Test.eq(p.daily.streak, 7)
	local _, _, r8 = Daily.claim(C, p, day0 + 10 * 86400)
	Test.eq(r8.streak, 8)
	Test.eq(r8.coins, 100, "tras el día 7 el ciclo vuelve al primer premio")
	Test.near(Daily.status(C, p, 19011 * 86400 - 50).secondsLeft, 50, 1)
end)

Test.case("Codes: normalización, canje único, vencimiento, desconocidos y refuerzos acumulables", function()
	local p = fresh()
	for _, bad in { 5, "", "a", string.rep("A", 30), "HOLA!", "HOLA MUNDO", {}, false } do
		Test.eq(select(2, Codes.redeem(C, p, bad, NOW)), "invalid_code")
	end
	Test.eq(Codes.normalize("  hola "), "HOLA")
	Test.truthy(Codes.redeem(C, p, " hola ", NOW))
	Test.eq(p.coins, 500)
	Test.eq(p.gems, 5)
	Test.eq(select(2, Codes.redeem(C, p, "HOLA", NOW)), "already_redeemed")
	Test.eq(select(2, Codes.redeem(C, p, "VIEJO", 2000)), "expired_code")
	Test.truthy(Codes.redeem(C, p, "VIEJO", 500), "antes del vencimiento sí")
	Test.eq(select(2, Codes.redeem(C, p, "NOEXISTE", NOW)), "invalid_code")
	Test.truthy(Codes.redeem(C, p, "SUERTE", NOW))
	Test.eq(p.boosts.luck.untilT, NOW + 600)
	Test.near(Economy.luck(C, p, NOW + 1, 0), 1, 1e-9, "refuerzo de suerte ×2 = +1")
	Test.near(Economy.luck(C, p, NOW + 601, 0), 0, 1e-9)
end)

Test.case("Events: ventana periódica exacta y baliza comunitaria", function()
	local e0 = Events.at(C, 1200 * 5)
	Test.truthy(e0.active)
	Test.eq(e0.endsIn, 180)
	Test.eq(e0.valueMult, 2)
	local e1 = Events.at(C, 1200 * 5 + 179)
	Test.truthy(e1.active)
	local e2 = Events.at(C, 1200 * 5 + 180)
	Test.eq(e2.active, false)
	Test.eq(e2.startsIn, 1020)
	Test.eq(e2.valueMult, 1)
	local b = Events.newBeacon()
	Test.eq(Events.beaconGoal(C, 3), 300)
	Test.eq(Events.beaconPush(C, b, 299, 3, NOW), false)
	Test.eq(Events.serverLuck(C, b, NOW), 0)
	Test.eq(Events.beaconPush(C, b, 2, 3, NOW), true)
	Test.eq(b.progress, 1)
	Test.eq(b.completed, 1)
	Test.eq(Events.serverLuck(C, b, NOW + 299), 0.25)
	Test.eq(Events.serverLuck(C, b, NOW + 300), 0)
end)

-- ─────────────────────────────────────────────────────────────── Remotes y Layout
Test.case("Remotes.validate: solo pasa lo declarado, con tipos exactos; todo lo demás se rechaza", function()
	local ok = Remotes.validate("buy", { id = "bag", extra = "x" })
	Test.eq(ok.id, "bag")
	Test.eq(ok.extra, nil, "los campos no declarados se descartan")
	Test.eq(Remotes.validate("sell", nil) ~= nil, true)
	local bad = {
		{ "buy", {} },
		{ "buy", { id = 5 } },
		{ "buy", { id = "" } },
		{ "buy", { id = string.rep("x", 49) } },
		{ "buy", "bag" },
		{ "hatch", { egg = "e", count = 1.5 } },
		{ "hatch", { egg = "e", count = 0 / 0 } },
		{ "hatch", { egg = "e", count = math.huge } },
		{ "hatch", { egg = "e", count = "3" } },
		{ "hatch", { egg = "e", count = 10 ^ 7 } },
		{ "quest", { index = {} } },
	}
	for i, c in bad do
		local r, err = Remotes.validate(c[1], c[2])
		Test.eq(r, nil, "caso " .. i)
		Test.eq(err, "bad_args", "caso " .. i)
	end
	Test.eq(select(2, Remotes.validate("hackear", {})), "unknown_action")
	Test.eq(select(2, Remotes.validate(5, {})), "bad_action")
	Test.truthy(Remotes.validate("hatch", { egg = "e", count = 10 }))
end)

Test.case("Layout: determinista, motas separadas y dentro de su isla, islas sin solaparse", function()
	local a, b, c = Layout.build(C, 5), Layout.build(C, 5), Layout.build(C, 6)
	Test.eq(serde.encode("json", a), serde.encode("json", b))
	Test.truthy(serde.encode("json", a) ~= serde.encode("json", c), "control: otra semilla, otro trazado")
	for _, id in a.order do
		local z = a.zones[id]
		Test.eq(#z.motes, C.motes.perZone)
		for i, m in z.motes do
			Test.truthy(Layout.distance(m, z) <= z.radius, "mota dentro de la isla")
			for j = i + 1, #z.motes do
				Test.truthy(Layout.distance(m, z.motes[j]) >= 6 - 1e-9, "motas separadas")
			end
		end
		Test.truthy(Layout.distance(z, a.hub) > z.radius + a.hub.radius, "la isla no pisa el centro")
		for _, other in a.order do
			if other ~= id then
				Test.truthy(Layout.distance(z, a.zones[other]) > z.radius + a.zones[other].radius, "islas separadas")
			end
		end
	end
	Test.eq(#a.bridges, #C.zones)
end)
