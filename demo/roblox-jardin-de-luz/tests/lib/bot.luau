--!nocheck
-- Jugador-robot: juega la partida REAL (Main.server, World y Game dentro del runtime simulado de tests/mocks) con una política razonable
-- (recoger, vender cuando la bolsa se llena, comprar, abrir huevos, comprar zonas y renacer) y registra cuándo ocurre cada hito.
-- Es un MODELO del ritmo de la economía, no una medición con personas: un jugador real tarda más (duda, mira, chatea) y un experto usa
-- cosas que el robot no usa (fusión, misiones, códigos, regalo diario, intercambio de gemas).
local serde = require("@lune/serde")
local Boot = require("./boot")

local Bot = {}

local STEP = 0.25 -- igual que el reloj de recolección del servidor

-- Opciones: minutes (tope de tiempo virtual), rebirths (parar tras N renacimientos), planner (compra por retorno estimado), idle (no hace nada), eager (comprar mejoras apenas alcanza),
-- upShare (si no es eager: solo mejoras cuyo costo sea ≤ esta fracción del objetivo grande), hatchCap (huevos por tipo y por partida antes de ahorrar),
-- saveFrac (fracción del precio de la próxima zona a partir de la cual el robot deja de gastar en lo chico y ahorra), profile(p) (modifica el perfil inicial), epoch (reloj de inicio; fija en qué punto del ciclo de eventos arranca la partida).
function Bot.play(opts)
	local epoch = opts.epoch or 1_700_000_000
	local b = Boot.new({ epoch = epoch })
	local world, Content, layout = b.world, b.Content, b.layout
	local userId = 7001
	if opts.profile then
		local profile = b.L.shared("Profile").default(Content, world.now())
		opts.profile(profile)
		world.store(b.storeName).data["u_" .. userId] = serde.encode("json", { data = profile, savedAt = world.now() })
	end
	local player = world.addPlayer(userId, "Robot")
	world.advance(1)
	local action = b.remotes.Action
	local motes = world.workspace.World.Motes
	local humanoid = player.Character:FindFirstChildOfClass("Humanoid")
	local snap
	local t0 = world.now()
	local res = { t = {}, purchases = {}, runs = {}, hatched = 0, fused = 0, timeline = {} }

	local function clock()
		return world.now() - t0
	end
	local function mark(name)
		if not res.t[name] then
			res.t[name] = clock()
		end
	end
	local function bought(kind)
		table.insert(res.purchases, { t = clock(), kind = kind })
	end
	-- El estado que ve el cliente: el último "full" más los "tick" posteriores.
	local function refresh()
		local fired = world.fired
		for i = 1, #fired do
			local f = fired[i]
			if f.remote == "State" and f.player == player then
				if f.args[1] == "full" then
					snap = f.args[2]
				elseif snap then
					for k, v in f.args[2] do
						snap[k] = v
					end
				end
			end
		end
		table.clear(fired)
	end
	local function call(name, args)
		local r = action:InvokeServer(name, args)
		refresh()
		return r
	end

	local pos = { x = 0, z = 0 }
	local function setPos(x, z)
		pos.x, pos.z = x, z
		b.moveTo(player, x, z)
	end
	setPos(0, 0)
	world.advance(0.5)
	refresh()

	-- ── decisiones de compra
	local function cheapestUpgrade()
		local best
		for _, def in Content.upgrades do
			local u = snap.upgrades[def.id]
			if u.cost and (not best or u.cost < best.cost) then
				best = { id = def.id, cost = u.cost }
			end
		end
		return best
	end
	local function bestEgg()
		local best
		for _, egg in Content.eggs do
			local cost = egg.cost.coins
			if cost and snap.zones[egg.zone].owned and (not best or cost > best.cost) then
				best = { id = egg.id, cost = cost }
			end
		end
		return best
	end
	local function nextZone()
		for _, z in Content.zones do
			local st = snap.zones[z.id]
			if not st.owned and st.rebirthsOk then
				return { id = z.id, cost = st.cost }
			end
		end
		return nil
	end
	-- Lo que el robot está juntando: el huevo si todavía no le alcanza; si no, la próxima zona.
	local saveFrac = opts.saveFrac or 0.35
	local function goal()
		local z, e = nextZone(), bestEgg()
		if z and snap.coins >= z.cost * saveFrac then
			return { kind = "zone", id = z.id, cost = z.cost }
		end
		if e and snap.coins < e.cost and snap.tickets == 0 then
			return { kind = "egg", id = e.id, cost = e.cost }
		end
		if z then
			return { kind = "zone", id = z.id, cost = z.cost }
		end
		return nil
	end

	-- Fusiona de a tres iguales (lo mismo que hace «Fusionar todo» en la interfaz) y vuelve a equipar lo mejor. Devuelve cuántas fusiones hizo.
	local function fuseSome(limit)
		local need, maxTier = Content.fusion.need, Content.fusion.maxTier
		local counts = {}
		for _, w in snap.wisps do
			local key = w.kind .. ":" .. w.tier
			counts[key] = (counts[key] or 0) + 1
		end
		local done = 0
		for key, n in counts do
			local kind, tier = string.match(key, "^(.*):(%d+)$")
			tier = tonumber(tier)
			while n >= need and tier < maxTier and done < limit do
				local r = call("fuse", { kind = kind, tier = tier })
				if not r.ok then
					break
				end
				n -= need
				done += 1
				res.fused += 1
				bought("fuse")
			end
		end
		if done > 0 then
			call("autoequip", {})
		end
		return done
	end

	local hatchedThisRun = {}
	local function describeRun(pre)
		local levels = {}
		for _, def in Content.upgrades do
			levels[def.id] = pre.upgrades[def.id].level
		end
		local owned = 0
		for _ in pre.wisps do
			owned += 1
		end
		return {
			n = pre.rebirth.count + 1,
			at = clock(),
			wispMult = pre.mult.wisps,
			valueMult = pre.mult.value,
			rebirthMult = pre.mult.rebirth,
			levels = levels,
			companions = owned,
		}
	end

	-- ── política «planificadora»: el jugador informado. Estima cuánto sube el ingreso con cada compra posible (mejoras, zona, un huevo) con un modelo simple
	-- de cuántas motas por segundo junta, compra lo que antes se paga solo y ahorra si lo mejor está por alcanzarse.
	local Util = b.L.shared("Util")
	local Gacha = b.L.shared("Gacha")
	local firstZone = layout.zones[Content.zones[1].id]
	local density = Content.motes.perZone / (math.pi * (firstZone.radius - 6) ^ 2)
	local travel = 2 * (math.sqrt(firstZone.x ^ 2 + firstZone.z ^ 2) - firstZone.radius * 0.4)
	local plannerGoal

	local function bestZoneMult()
		local best = 1
		for _, z in Content.zones do
			if snap.zones[z.id].owned and z.valueMult > best then
				best = z.valueMult
			end
		end
		return best
	end

	-- Ingreso estimado (monedas/s) con el estado actual y, opcionalmente, algún cambio: over.levels[id], over.zoneMult, over.wisp.
	local function income(over)
		over = over or {}
		local function lvl(id)
			return over.levels and over.levels[id] or snap.upgrades[id].level
		end
		local function def(id)
			return Util.find(Content.upgrades, "id", id)
		end
		local speed = Content.player.walkSpeed + def("speed").perLevel * lvl("speed")
		local magnet = Content.player.magnetBase + def("magnet").perLevel * lvl("magnet")
		local cap = Content.player.bagBase + def("bag").perLevel * lvl("bag")
		local walkRate = math.min(speed * 2 * magnet * density, Content.motes.perZone / Content.motes.respawn * 0.5)
		local rate = cap / (cap / walkRate + travel / speed + 2)
		local perMote = Content.motes.value
			* (over.zoneMult or bestZoneMult())
			* (1 + def("value").perLevel * lvl("value"))
			* (over.wisp or snap.mult.wisps)
			* snap.mult.rebirth
		return rate * perMote + snap.passive
	end

	-- Cuánto sube en promedio el multiplicador de compañeros con UN huevo más (se equipa si hay casilla libre o si supera al peor equipado).
	local function expectedWispGain(egg)
		local equipped, minEq = 0, math.huge
		for _, w in snap.wisps do
			if w.equipped then
				local def = Util.find(Content.wisps, "id", w.kind)
				local m = def.mult * Content.fusion.tierMult[w.tier]
				equipped += 1
				minEq = math.min(minEq, m)
			end
		end
		local list, total = Gacha.weights(Content, egg, snap.mult.luck or 0)
		local gain = 0
		for _, item in list do
			local m = item.def.mult * Content.fusion.tierMult[1]
			local g = 0
			if equipped < snap.slots then
				g = m
			elseif m > minEq then
				g = m - minEq
			end
			gain += item.weight / total * g
		end
		return gain
	end

	local function candidates()
		local list = {}
		local base = income()
		for _, def in Content.upgrades do
			local u = snap.upgrades[def.id]
			if u.cost and def.id ~= "luck" then
				table.insert(list, {
					kind = "upgrade",
					id = def.id,
					cost = u.cost,
					gain = income({ levels = { [def.id] = u.level + 1 } }) - base,
				})
			end
		end
		for _, z in Content.zones do
			local st = snap.zones[z.id]
			if not st.owned and st.rebirthsOk and z.valueMult > bestZoneMult() then
				table.insert(
					list,
					{ kind = "zone", id = z.id, cost = st.cost, gain = income({ zoneMult = z.valueMult }) - base }
				)
			end
		end
		for _, egg in Content.eggs do
			if egg.cost.coins and snap.zones[egg.zone].owned then
				table.insert(list, {
					kind = "egg",
					id = egg.id,
					cost = egg.cost.coins,
					gain = income({ wisp = snap.mult.wisps + expectedWispGain(egg) }) - base,
				})
			end
		end
		for _, c in list do
			c.payback = c.gain > 1e-9 and c.cost / c.gain or math.huge
		end
		table.sort(list, function(x, y)
			return x.payback < y.payback
		end)
		return list, base
	end

	local function spend()
		for _ = 1, 14 do
			if snap.rebirth.ready then
				local run = describeRun(snap)
				local r = call("rebirth", {})
				if r.ok then
					table.insert(res.runs, run)
					mark("rebirth" .. run.n)
					bought("rebirth")
					hatchedThisRun = {}
				end
				return
			end
			if opts.planner then
				local list, base = candidates()
				local free = snap.tickets > 0 and bestEgg() or nil
				local pick
				if free then
					pick = { kind = "egg", id = Content.eggs[1].id, cost = 0 }
				else
					local aff, any
					for _, c in list do
						if c.payback < math.huge then
							any = any or c
							if c.cost <= snap.coins then
								aff = c
								break
							end
						end
					end
					plannerGoal = any
					if
						aff
						and any
						and any ~= aff
						and any.payback < aff.payback * 0.8
						and (any.cost - snap.coins) / math.max(base, 0.01) < aff.payback
					then
						aff = nil -- vale más esperar lo que está por alcanzarse
					end
					pick = aff
				end
				local ok = false
				if pick then
					if pick.kind == "zone" then
						ok = call("zone", { id = pick.id }).ok
						if ok then
							mark("zone_" .. pick.id .. "_r" .. snap.rebirth.count)
						end
					elseif pick.kind == "egg" then
						ok = call("hatch", { egg = pick.id, count = 1 }).ok
						if ok then
							res.hatched += 1
							mark("hatch" .. res.hatched)
							mark("hatch_" .. pick.id .. "_r" .. snap.rebirth.count)
							call("autoequip", {})
						end
					else
						ok = call("buy", { id = pick.id }).ok
						if ok then
							mark("firstUpgrade")
						end
					end
					if ok then
						bought(pick.kind == "egg" and "hatch" or pick.kind)
					end
				end
				if not ok and fuseSome(3) == 0 then
					return
				end
				continue
			end
			local z, e, up = nextZone(), bestEgg(), cheapestUpgrade()
			local did = false
			-- ahorrando: con la zona a la vista solo se compra lo que cuesta poco comparado con ella
			local saving = z ~= nil and snap.coins >= z.cost * saveFrac and snap.coins < z.cost
			local small = z and z.cost * 0.04 or math.huge
			if z and snap.coins >= z.cost then
				local r = call("zone", { id = z.id })
				did = r.ok
				if did then
					mark("zone_" .. z.id .. "_r" .. snap.rebirth.count)
					bought("zone")
				end
			elseif
				e
				and (snap.coins >= e.cost or snap.tickets > 0)
				and (not saving or e.cost <= small or snap.tickets > 0)
				and ((hatchedThisRun[e.id] or 0) < (opts.hatchCap or 14) or snap.coins >= 4 * e.cost)
			then
				local r = call("hatch", { egg = e.id, count = 1 })
				did = r.ok
				if did then
					hatchedThisRun[e.id] = (hatchedThisRun[e.id] or 0) + 1
					res.hatched += 1
					mark("hatch_" .. e.id .. "_r" .. snap.rebirth.count)
					mark("hatch" .. res.hatched)
					bought("hatch")
					call("autoequip", {})
				end
			end
			if not did and fuseSome(3) > 0 then
				did = true
			end
			if not did and up and snap.coins >= up.cost and (not saving or up.cost <= small) then
				local g = z or e
				if opts.eager or not g or up.cost <= g.cost * (opts.upShare or 0.25) then
					local r = call("buy", { id = up.id })
					did = r.ok
					if did then
						mark("firstUpgrade")
						bought("upgrade")
					end
				end
			end
			if not did then
				return
			end
		end
	end

	-- ── movimiento
	local function bestZone()
		local best
		for _, z in Content.zones do
			if snap.zones[z.id].owned then
				best = z.id
			end
		end
		return best
	end
	local function nearestMote(zoneId)
		local best, bd
		for _, mo in layout.zones[zoneId].motes do
			local part = motes:FindFirstChild(mo.id)
			if part and part.Transparency == 0 then
				local d = (mo.x - pos.x) ^ 2 + (mo.z - pos.z) ^ 2
				if not bd or d < bd then
					best, bd = mo, d
				end
			end
		end
		return best
	end
	local function walk(tx, tz)
		local dx, dz = tx - pos.x, tz - pos.z
		local d = math.sqrt(dx * dx + dz * dz)
		local s = humanoid.WalkSpeed * STEP
		if d <= s then
			setPos(tx, tz)
			return 0
		end
		setPos(pos.x + dx / d * s, pos.z + dz / d * s)
		return d - s
	end

	local mode = "gather"
	local steps = math.floor((opts.minutes or 60) * 60 / STEP)
	local lastSpend = -1
	if not opts.idle then
		spend()
	end
	for _ = 1, steps do
		refresh()
		if opts.idle then
			-- control negativo: un jugador parado en la isla central no tiene que progresar
			mode = "idle"
		end
		if mode == "gather" then
			local goalNow = opts.planner and plannerGoal or goal()
			local full = snap.bag.count >= snap.bag.capacity
			-- ir a vender antes si lo que lleva alcanza para la próxima compra
			local enough = snap.bag.count > 0
				and goalNow ~= nil
				and snap.coins < goalNow.cost
				and snap.coins + snap.bag.value >= goalNow.cost
			local target = (not full and not enough) and nearestMote(bestZone()) or nil
			if full or enough or (not target and snap.bag.count > 0) then
				mode = "sell"
			elseif target then
				walk(target.x, target.z)
			end
		end
		if mode == "sell" then
			if walk(0, 0) <= layout.hub.radius * 0.5 then
				local r = call("sell", {})
				if r.ok then
					mark("firstSale")
				end
				spend()
				mode = "gather"
			end
		end
		world.advance(STEP)
		local second = clock()
		if opts.idle then
			continue
		end
		if second % 60 == 0 and second ~= res.lastLine then
			res.lastLine = second
			table.insert(
				res.timeline,
				{ t = second, lifetime = snap.stats.coins, wisp = snap.mult.wisps, value = snap.mult.value }
			)
		end
		if second ~= lastSpend and second % 5 == 0 then
			lastSpend = second
			refresh()
			spend()
		end
		if opts.rebirths and #res.runs >= opts.rebirths then
			break
		end
	end
	refresh()
	world.assertNoErrors("simulación de equilibrio")
	res.minutes = clock() / 60
	res.final = {
		coins = snap.coins,
		earned = snap.rebirth.earned,
		rebirths = snap.rebirth.count,
		lifetime = snap.stats.coins,
		gems = snap.gems,
	}
	return res
end

-- Mayor espera (segundos) entre dos compras consecutivas dentro de [from, to].
function Bot.maxGap(res, from, to)
	local last, gap, at = from, 0, from
	for _, p in res.purchases do
		if p.t >= from and p.t <= to then
			if p.t - last > gap then
				gap, at = p.t - last, p.t
			end
			last = p.t
		end
	end
	return gap, at
end

-- Duración (segundos) de cada partida entre renacimientos.
function Bot.runLengths(res)
	local out, prev = {}, 0
	for _, run in res.runs do
		table.insert(out, run.at - prev)
		prev = run.at
	end
	return out
end

return Bot
