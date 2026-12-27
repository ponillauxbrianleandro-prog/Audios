--!nocheck
-- Servidor sin Roblox: guardado con bloqueo de sesión, reintentos, acciones validadas, recolección, producción pasiva y evento.
local serde = require("@lune/serde")
local Test = require("./lib/test")
local Loader = require("./lib/loader")
local fixture = require("./fixtures")

local L = Loader.new({ shared = "src/shared", server = "src/server" }, {})
local Util, Layout, Events = L.shared("Util"), L.shared("Layout"), L.shared("Events")
local Persistence, Game = L.server("Persistence"), L.server("Game")

local C = fixture
local T0 = 1_700_000_000 -- múltiplo de 1200 + 0 → arranca dentro de un evento si T0 % 1200 < 180
local T_QUIET = T0 - (T0 % 1200) + 600 -- fuera de evento

-- ─────────────────────────────────────────────────────────────── almacén falso con la semántica de UpdateAsync
local function fakeStore()
	local store = { data = {}, failures = 0, calls = 0 }
	function store:UpdateAsync(key, transform)
		self.calls += 1
		if self.failures > 0 then
			self.failures -= 1
			error("DataStore request was throttled")
		end
		local old = self.data[key] and serde.decode("json", self.data[key]) or nil
		local new = transform(old)
		if new ~= nil then
			self.data[key] = serde.encode("json", new) -- como el real: lo guardado es JSON, no la tabla viva
		end
		return new
	end
	return store
end

local function persistence(store, job, clock)
	local waits = {}
	local p = Persistence.new({
		store = store,
		jobId = job,
		now = function()
			return clock.t
		end,
		wait = function(s)
			table.insert(waits, s)
		end,
	})
	return p, waits
end

Test.case("Persistence: perfil nuevo → nil; guardar y cargar devuelve lo mismo (JSON)", function()
	local store, clock = fakeStore(), { t = T0 }
	local p = persistence(store, "A", clock)
	local data, status = p:load(1)
	Test.eq(data, nil)
	Test.eq(status, nil)
	Test.truthy(p:save(1, { coins = 12, wisps = { ["1"] = { kind = "w1", tier = 1 } } }, false))
	local back = p:load(1)
	Test.eq(back.coins, 12)
	Test.eq(back.wisps["1"].kind, "w1")
end)

Test.case("Persistence: el bloqueo de sesión impide que dos servidores escriban y vence con el tiempo", function()
	local store, clock = fakeStore(), { t = T0 }
	local a = persistence(store, "A", clock)
	local b = persistence(store, "B", clock)
	a:load(7)
	Test.truthy(a:save(7, { coins = 1 }, false))
	local data, status = b:load(7)
	Test.eq(data, nil)
	Test.eq(status, "locked")
	local ok, why = b:save(7, { coins = 999 }, false)
	Test.eq(ok, false)
	Test.eq(why, "locked")
	Test.eq(a:load(7).coins, 1, "el intruso no sobrescribió nada")
	clock.t += 121
	local data2, status2 = b:load(7)
	Test.eq(status2, nil, "el bloqueo venció")
	Test.eq(data2.coins, 1)
	-- liberar al salir permite entrar de inmediato
	local c = persistence(fakeStore(), "A", clock)
	c:load(9)
	c:save(9, { coins = 5 }, true)
	local d = persistence(c.store, "B", clock)
	Test.eq(select(2, d:load(9)), nil)
end)

Test.case(
	"Persistence: reintenta con espera creciente; si el almacén sigue caído devuelve el motivo sin lanzar errores",
	function()
		local store, clock = fakeStore(), { t = T0 }
		local p, waits = persistence(store, "A", clock)
		store.failures = 2
		Test.truthy(p:save(3, { coins = 4 }, false))
		Test.eq(table.concat(waits, ","), "1,2")
		store.failures = 99
		local data, status = p:load(3)
		Test.eq(data, nil)
		Test.eq(status, "unavailable")
		local ok, why = p:save(3, { coins = 5 }, false)
		Test.eq(ok, false)
		Test.truthy(string.find(why, "throttled"))
		store.failures = 0
		Test.eq(p:load(3).coins, 4, "lo último guardado con éxito sigue ahí")
	end
)

-- ─────────────────────────────────────────────────────────────── entorno del servidor de juego
local function world(opts)
	opts = opts or {}
	local w = {
		clock = { t = opts.t or T_QUIET },
		loadouts = {},
		pushes = {},
		notes = {},
		motes = {},
		stats = {},
		positions = {},
		store = opts.store or fakeStore(),
		present = {},
		spawned = 0,
	}
	local layout = Layout.build(opts.content or C, 11)
	w.layout = layout
	local per = persistence(w.store, opts.job or "A", w.clock)
	w.persistence = per
	w.rng = Util.rng(99)
	w.game = Game.new({
		content = opts.content or C,
		layout = layout,
		persistence = per,
		now = function()
			return w.clock.t
		end,
		rng = w.rng,
		push = function(player, kind, data)
			w.pushes[player] = { kind = kind, data = data }
		end,
		notify = function(player, kind, data)
			table.insert(w.notes, { player = player, kind = kind, data = data })
		end,
		loadout = function(player, text)
			w.loadouts[player] = text
		end,
		position = function(player)
			return w.positions[player]
		end,
		spawn = function(fn)
			w.spawned += 1
			fn()
		end,
		onMote = function(id, available)
			w.motes[id] = available
		end,
		applyStats = function(player, speed, magnet)
			w.stats[player] = { speed = speed, magnet = magnet }
		end,
		isPresent = function(player)
			return w.present[player] ~= false
		end,
	})
	function w.player(id)
		local pl = { UserId = id, Name = "P" .. id }
		w.positions[pl] = { x = 0, y = 3, z = 0 }
		return pl
	end
	function w.notesOf(kind)
		local n = 0
		for _, x in w.notes do
			if x.kind == kind then
				n += 1
			end
		end
		return n
	end
	return w
end

local function joined(opts)
	local w = world(opts)
	local pl = w.player(1)
	local ok, why = w.game:join(pl)
	Test.truthy(ok, tostring(why))
	return w, pl
end

local function act(w, pl, action, args)
	w.clock.t += 0.2
	return w.game:handle(pl, action, args)
end

Test.case("Game: unirse crea la sesión, aplica velocidad/imán y envía el estado completo", function()
	local w, pl = joined()
	Test.eq(w.pushes[pl].kind, "full")
	Test.eq(w.pushes[pl].data.coins, 0)
	Test.eq(w.stats[pl].speed, 16)
	Test.eq(w.stats[pl].magnet, 6)
	Test.eq(#w.pushes[pl].data.quests, 2)
	Test.eq(w.pushes[pl].data.bag.capacity, 10)
end)

Test.case("Game: pedidos antes de unirse, después de salir o con basura no rompen nada", function()
	local w = world()
	local ghost = w.player(5)
	Test.eq(w.game:handle(ghost, "buy", { id = "bag" }).err, "no_session")
	local w2, pl = joined()
	w2.game:leave(pl)
	Test.eq(w2.game:handle(pl, "state", {}).err, "no_session")
	local w3, p3 = joined()
	local junk = {
		{ nil, nil },
		{ 5, {} },
		{ "buy", 5 },
		{ "buy", { id = {} } },
		{ "hatch", { egg = "egg_a", count = 0 / 0 } },
		{ "hackear", {} },
		{ "fuse", { kind = "w1", tier = math.huge } },
		{ "code", { code = 7 } },
	}
	for i, c in junk do
		local r = act(w3, p3, c[1], c[2])
		Test.eq(r.ok, false, "caso " .. i)
		Test.truthy(r.err, "caso " .. i)
	end
	Test.eq(w3.game.sessions[p3].profile.coins, 0)
end)

Test.case("Game: demasiados pedidos seguidos se frenan (límite de frecuencia) y luego se recupera", function()
	local w, pl = joined()
	local limited = 0
	for _ = 1, 60 do
		if w.game:handle(pl, "state", {}).err == "rate_limited" then
			limited += 1
		end
	end
	Test.truthy(limited > 30, "se frenó la ráfaga")
	w.clock.t += 10
	Test.eq(w.game:handle(pl, "state", {}).ok, true)
end)

Test.case("Game: recolectar → bolsa → vender cerca del centro; lejos no se puede", function()
	local w, pl = joined()
	local zone = w.layout.zones.a
	local m = zone.motes[1]
	w.positions[pl] = { x = m.x, y = 3, z = m.z }
	w.game:collectTick(w.clock.t)
	local p = w.game.sessions[pl].profile
	Test.truthy(p.bag.count >= 1, "recogió la mota")
	Test.eq(w.motes[m.id], false, "la mota se oculta")
	Test.eq(p.bag.value, p.bag.count * 1, "valor 1 por mota en la zona a, sin multiplicadores")
	local n = p.bag.count
	Test.eq(act(w, pl, "sell").err, "too_far", "lejos del centro")
	w.positions[pl] = { x = 5, y = 3, z = 5 }
	local r = act(w, pl, "sell")
	Test.truthy(r.ok)
	Test.eq(r.coins, n)
	Test.eq(p.coins, n)
	Test.eq(p.bag.count, 0)
	Test.eq(act(w, pl, "sell").err, "bag_empty")
	Test.eq(w.notesOf("sold"), 1)
	-- reaparece tras el tiempo de reaparición
	w.game:collectTick(w.clock.t + 6)
	Test.eq(w.motes[m.id], true)
end)

Test.case("Game: la bolsa llena frena la recolección y avisa; zona bloqueada no se recolecta", function()
	-- con más motas a mano que capacidad (si no, el tope nunca se alcanzaría y la prueba no probaría nada)
	local content = Util.deepCopy(C)
	content.motes.perZone = 30
	local w, pl = joined({ content = content })
	local zone = w.layout.zones.a
	local p = w.game.sessions[pl].profile
	w.positions[pl] = { x = zone.x, y = 3, z = zone.z }
	p.upgrades.magnet = 40 -- radio enorme: alcanza todas las motas de la zona
	local capacity = content.player.bagBase
	Test.truthy(#zone.motes > capacity, "hay más motas (" .. #zone.motes .. ") que capacidad (" .. capacity .. ")")
	for _ = 1, 5 do
		w.game:collectTick(w.clock.t)
	end
	Test.eq(p.bag.count, capacity, "se llena hasta la capacidad exacta y no más")
	Test.truthy(w.notesOf("bag_full") >= 1, "avisó que la bolsa está llena")
	Test.eq(w.game.sessions[pl].profile.stats.motes, capacity, "solo cuentan las motas realmente recogidas")
	local locked = w.layout.zones.b
	w.positions[pl] = { x = locked.x, y = 3, z = locked.z }
	p.bag = { count = 0, value = 0 }
	p.upgrades.magnet = 5
	w.game:collectTick(w.clock.t + 100)
	Test.eq(p.bag.count, 0, "zona sin comprar")
	Test.truthy(w.notesOf("zone_locked") >= 1)
end)

Test.case("Game: comprar mejoras valida costo y tope, y aplica velocidad/imán", function()
	local w, pl = joined()
	local p = w.game.sessions[pl].profile
	Test.eq(act(w, pl, "buy", { id = "speed" }).err, "not_enough_coins")
	Test.eq(act(w, pl, "buy", { id = "nada" }).err, "unknown_upgrade")
	p.coins = 100
	local r = act(w, pl, "buy", { id = "speed" })
	Test.truthy(r.ok)
	Test.eq(p.coins, 80)
	Test.eq(w.stats[pl].speed, 17)
	p.coins = 1e6
	for _ = 1, 10 do
		act(w, pl, "buy", { id = "speed" })
	end
	Test.eq(p.upgrades.speed, 5)
	Test.eq(act(w, pl, "buy", { id = "speed" }).err, "max_level")
end)

Test.case("Game: huevos, equipar automático, fusionar y renacer de punta a punta", function()
	local w, pl = joined()
	local p = w.game.sessions[pl].profile
	p.coins = 100000
	local r = act(w, pl, "hatch", { egg = "egg_a", count = 5 })
	Test.truthy(r.ok)
	Test.eq(#r.results, 5)
	Test.eq(#p.equipped, 2, "se equipan solos hasta llenar las casillas")
	Test.eq(act(w, pl, "hatch", { egg = "egg_a", count = 11 }).err, "bad_count")
	Test.eq(act(w, pl, "hatch", { egg = "egg_b", count = 1 }).err, "zone_locked")
	local id = r.results[1].id
	Test.eq(act(w, pl, "unequip", { id = id }).ok or act(w, pl, "equip", { id = id }).ok, true)
	Test.truthy(act(w, pl, "autoequip").ok)
	p.run.earned = 5000
	local rb = act(w, pl, "rebirth")
	Test.truthy(rb.ok)
	Test.eq(p.rebirths, 1)
	Test.eq(act(w, pl, "rebirth").err, "not_ready")
	Test.truthy(#p.wisps > 0 or next(p.wisps) ~= nil, "se conservan los compañeros")
	Test.eq(w.notesOf("rebirth"), 1)
end)

Test.case("Game: producción pasiva por segundo, evento y guardado automático cada 60 s", function()
	local w, pl = joined({ t = T_QUIET })
	local p = w.game.sessions[pl].profile
	p.wisps = { ["1"] = { kind = "w3", tier = 1 } } -- pasivo 2/s
	p.equipped = { "1" }
	for _ = 1, 10 do
		w.clock.t += 1
		w.game:secondTick(w.clock.t)
	end
	Test.eq(p.coins, 20)
	Test.eq(p.run.earned, 20)
	Test.truthy(w.spawned >= 0)
	local before = w.store.calls
	for _ = 1, 60 do
		w.clock.t += 1
		w.game:secondTick(w.clock.t)
	end
	Test.truthy(w.store.calls > before, "hubo guardado automático")
	Test.eq(w.pushes[pl].kind, "tick")
	-- dentro de un evento rinde el doble
	local w2, p2 = joined({ t = T0 - (T0 % 1200) + 5 })
	local q = w2.game.sessions[p2].profile
	q.wisps = { ["1"] = { kind = "w3", tier = 1 } }
	q.equipped = { "1" }
	for _ = 1, 5 do
		w2.clock.t += 1
		w2.game:secondTick(w2.clock.t)
	end
	Test.eq(q.coins, 20, "2/s × 2 (evento) × 5 s")
	Test.truthy(w2.notesOf("event_start") >= 1)
end)

Test.case("Game: ganancias sin conexión al volver (con tope) y salir guarda con liberación", function()
	local w, pl = joined({ t = T_QUIET })
	local p = w.game.sessions[pl].profile
	p.wisps = { ["1"] = { kind = "w3", tier = 1 } }
	p.equipped = { "1" }
	w.game:leave(pl)
	w.clock.t += 7200
	local pl2 = w.player(1)
	local ok = w.game:join(pl2)
	Test.truthy(ok)
	Test.eq(w.game.sessions[pl2].profile.coins, 7200, "2/s × 7200 s × 0.5")
	Test.eq(w.notesOf("offline"), 1)
	w.game:leave(pl2)
	w.clock.t += 10 * 86400
	local pl3 = w.player(1)
	w.game:join(pl3)
	Test.eq(w.game.sessions[pl3].profile.coins, 7200 + 28800, "tope de 8 h")
end)

Test.case("Game: si el jugador se fue mientras cargaba, no queda sesión y se libera el bloqueo", function()
	local w = world()
	local pl = w.player(2)
	w.present[pl] = false
	local ok, why = w.game:join(pl)
	Test.eq(ok, false)
	Test.eq(why, "left")
	Test.eq(w.game.sessions[pl], nil)
	local other = persistence(w.store, "Z", w.clock)
	Test.eq(select(2, other:load(2)), nil, "bloqueo liberado")
end)

Test.case("Game: perfil de una versión futura o servidor ocupado → no entra (y no se sobrescribe)", function()
	local store = fakeStore()
	store.data["u_4"] = serde.encode("json", { data = { v = 99, coins = 5 } })
	local w = world({ store = store })
	local pl = w.player(4)
	local ok, why = w.game:join(pl)
	Test.eq(ok, false)
	Test.eq(why, "future_version")
	Test.eq(serde.decode("json", store.data["u_4"]).data.coins, 5, "intacto")
	local w2 = world({ store = fakeStore(), job = "A" })
	local other = persistence(w2.store, "B", w2.clock)
	other:load(8)
	local ok2, why2 = w2.game:join(w2.player(8))
	Test.eq(ok2, false)
	Test.eq(why2, "locked")
end)

Test.case("Game: la baliza comunitaria suma lo recogido por todos, se completa y da suerte al servidor", function()
	local content = Util.deepCopy(C)
	content.events.beaconGoalPerPlayer = 3 -- meta 6 con dos jugadores
	local w = world({ t = T_QUIET, content = content })
	local a, b = w.player(1), w.player(2)
	w.game:join(a)
	w.game:join(b)
	local zone = w.layout.zones.a
	for _, pl in { a, b } do
		w.game.sessions[pl].profile.upgrades.magnet = 5
		w.positions[pl] = { x = zone.x, y = 3, z = zone.z }
	end
	local total = 0
	for _ = 1, 60 do
		w.clock.t += 6
		w.game:collectTick(w.clock.t)
		for _, pl in { a, b } do
			total += w.game.sessions[pl].profile.bag.count
			w.game.sessions[pl].profile.bag = { count = 0, value = 0 }
		end
	end
	local beacon = w.game.beacon
	Test.truthy(total >= 6, "se recogieron suficientes motas: " .. total)
	Test.truthy(beacon.completed >= 1, "la baliza se completó")
	Test.eq(beacon.completed * 6 + beacon.progress, total, "lo aportado = metas cumplidas + progreso")
	Test.truthy(w.notesOf("beacon") >= 2, "avisó a los dos jugadores")
	Test.eq(Events.serverLuck(content, beacon, beacon.buffUntil - 1), 0.25)
end)

Test.case("Game: el estado enviado al cliente es JSON válido", function()
	local w, pl = joined()
	local snap = w.game:snapshot(pl)
	local text = serde.encode("json", snap)
	Test.truthy(#text > 100)
	local back = serde.decode("json", text)
	Test.eq(back.bag.capacity, 10)
	Test.eq(back.zones.a.owned, true)
	Test.eq(back.upgrades.bag.cost, 10)
end)
