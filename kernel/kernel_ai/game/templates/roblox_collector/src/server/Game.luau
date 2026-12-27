--!nonstrict
-- Núcleo del servidor: sesiones, validación y aplicación de acciones, recolección, producción pasiva y guardado.
-- No toca servicios de Roblox: todo lo externo entra por `deps` (reloj, azar, guardado, posición, avisos), así se prueba entero con Lune.
-- deps: content, layout, persistence, now() → epoch, rng() → [0,1), push(player, "full"|"tick", datos), notify(player, kind, data), loadout(player, texto),
--       position(player) → {x,y,z}|nil, spawn(fn), onMote(id, available), applyStats(player, speed, magnet), isPresent(player)
local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")
local Util = require(Shared.Util)
local Profile = require(Shared.Profile)
local Economy = require(Shared.Economy)
local Collection = require(Shared.Collection)
local Gacha = require(Shared.Gacha)
local Rebirth = require(Shared.Rebirth)
local Zones = require(Shared.Zones)
local Quests = require(Shared.Quests)
local Daily = require(Shared.Daily)
local Codes = require(Shared.Codes)
local Events = require(Shared.Events)
local Remotes = require(Shared.Remotes)
local RateLimit = require(Shared.RateLimit)
local Layout = require(Shared.Layout)

local Game = {}
Game.__index = Game

local AUTOSAVE_SECONDS = 60

function Game.new(deps)
	local self = setmetatable({}, Game)
	self.deps = deps
	self.content = deps.content
	self.layout = deps.layout
	self.sessions = {}
	self.limiter = RateLimit.new(10, 20)
	self.beacon = Events.newBeacon()
	self.lastEvent = false
	self.motes = {}
	for zoneId, zone in self.layout.zones do
		for _, m in zone.motes do
			self.motes[m.id] = { id = m.id, zone = zoneId, x = m.x, z = m.z, backAt = 0, taken = false }
		end
	end
	return self
end

function Game:_now(): number
	return self.deps.now()
end

function Game:_players(): number
	return math.max(1, Util.count(self.sessions))
end

function Game:_serverLuck(now: number): number
	return Events.serverLuck(self.content, self.beacon, now)
end

-- Datos de renacimiento completos: los usan tanto el estado entero como la actualización de cada segundo (el cliente nunca recibe una versión a medias).
local function rebirthInfo(c, p)
	return {
		count = p.rebirths,
		need = Rebirth.requirement(c, p.rebirths),
		earned = p.run.earned,
		mult = Economy.rebirthMult(c, p),
		ready = Rebirth.can(c, p),
	}
end

-- Estado que ve el cliente (todo derivado en el servidor).
function Game:snapshot(player)
	local s = self.sessions[player]
	if not s then
		return nil
	end
	local c, p, now = self.content, s.profile, self:_now()
	local up = {}
	for _, def in c.upgrades do
		local lvl = Economy.level(p, def.id)
		up[def.id] = { level = lvl, max = def.max, cost = lvl < def.max and Economy.upgradeCost(def, lvl) or nil }
	end
	local wisps = {}
	for id, inst in p.wisps do
		wisps[id] = { kind = inst.kind, tier = inst.tier, equipped = Collection.isEquipped(p, id) }
	end
	local zones = {}
	for _, z in c.zones do
		zones[z.id] = Zones.status(c, p, z.id)
	end
	local ev = Events.at(c, now)
	local luck = Economy.luck(c, p, now, self:_serverLuck(now))
	return {
		coins = p.coins,
		gems = p.gems,
		tickets = p.tickets,
		bag = { count = p.bag.count, value = math.floor(p.bag.value), capacity = Economy.bagCapacity(c, p) },
		upgrades = up,
		wisps = wisps,
		equipped = p.equipped,
		slots = Economy.slots(c, p),
		pity = p.pity,
		rebirth = rebirthInfo(c, p),
		zones = zones,
		quests = p.quests.list,
		daily = Daily.status(c, p, now),
		event = ev,
		beacon = {
			progress = self.beacon.progress,
			goal = Events.beaconGoal(c, self:_players()),
			buffUntil = self.beacon.buffUntil,
		},
		mult = {
			wisps = Economy.wispMult(c, p),
			rebirth = Economy.rebirthMult(c, p),
			value = Economy.valueMult(c, p),
			luck = luck,
		},
		passive = Economy.passive(c, p),
		boosts = p.boosts,
		stats = p.stats,
		now = now,
	}
end

-- Lista de compañeros equipados como texto «especie:nivel,…» (la usan los demás clientes para dibujar los seguidores).
function Game:loadout(player): string
	local s = self.sessions[player]
	local parts = {}
	for _, id in s.profile.equipped do
		local w = s.profile.wisps[id]
		table.insert(parts, w.kind .. ":" .. w.tier)
	end
	return table.concat(parts, ",")
end

function Game:push(player)
	local snap = self:snapshot(player)
	if snap then
		local s = self.sessions[player]
		local text = self:loadout(player)
		if s.loadout ~= text then
			s.loadout = text
			self.deps.loadout(player, text)
		end
		self.deps.push(player, "full", snap)
	end
end

-- Actualización liviana de cada segundo (lo que cambia solo): monedas, bolsa, evento y baliza.
function Game:pushTick(player)
	local s = self.sessions[player]
	if not s then
		return
	end
	local p, now = s.profile, self:_now()
	self.deps.push(player, "tick", {
		coins = p.coins,
		bag = { count = p.bag.count, value = math.floor(p.bag.value), capacity = Economy.bagCapacity(self.content, p) },
		rebirth = rebirthInfo(self.content, p),
		event = Events.at(self.content, now),
		beacon = {
			progress = self.beacon.progress,
			goal = Events.beaconGoal(self.content, self:_players()),
			buffUntil = self.beacon.buffUntil,
		},
		passive = Economy.passive(self.content, p),
		now = now,
	})
end

function Game:_applyStats(player)
	local s = self.sessions[player]
	if s then
		self.deps.applyStats(player, Economy.speed(self.content, s.profile), Economy.magnet(self.content, s.profile))
	end
end

-- Carga el perfil (puede bloquear esperando al almacén) y abre la sesión. Devuelve (ok, motivo).
function Game:join(player)
	local now = self:_now()
	local raw, status = self.deps.persistence:load(player.UserId)
	if status then
		return false, status
	end
	local profile, err = Profile.migrate(raw, self.content, now)
	if not profile then
		return false, err
	end
	if not self.deps.isPresent(player) then
		self.deps.persistence:save(player.UserId, profile, true)
		return false, "left"
	end
	Quests.ensure(self.content, profile, now)
	local away = now - profile.lastSeen
	local gain = (profile.lastSeen > 0 and away > 60) and Economy.offline(self.content, profile, away) or 0
	if gain > 0 then
		Economy.credit(profile, gain)
	end
	profile.lastSeen = now
	self.sessions[player] =
		{ profile = profile, userId = player.UserId, lastSave = now, passiveFrac = 0, lastScore = 0, lockedNotice = 0 }
	self:_applyStats(player)
	self:push(player)
	if gain > 0 then
		self.deps.notify(player, "offline", { coins = gain, seconds = math.min(away, self.content.offline.capSeconds) })
	end
	return true, nil
end

function Game:leave(player)
	local s = self.sessions[player]
	if not s then
		return
	end
	s.profile.lastSeen = self:_now()
	self.deps.persistence:save(s.userId, s.profile, true)
	self.sessions[player] = nil
	self.limiter:forget(player)
end

function Game:saveAll(release: boolean?)
	for _, s in self.sessions do
		s.profile.lastSeen = self:_now()
		self.deps.persistence:save(s.userId, s.profile, release)
		s.lastSave = self:_now()
	end
end

-- ───────────────────────────────────────────────────────────── acciones (todas validadas antes de llegar acá)
local A = {}

function A.state(_self, _player, _s, _args, _now)
	return true, nil, nil
end

function A.sell(self, player, s, _args, _now)
	local pos = self.deps.position(player)
	local hub = self.layout.hub
	if not pos or Layout.distance({ x = pos.x, z = pos.z }, hub) > hub.radius + 14 then
		return false, "too_far", nil
	end
	local p = s.profile
	local gain = math.floor(p.bag.value)
	if p.bag.count == 0 then
		return false, "bag_empty", nil
	end
	Economy.credit(p, gain)
	local sold = p.bag.count
	p.bag = { count = 0, value = 0 }
	Quests.record(p, "sell", gain)
	self.deps.notify(player, "sold", { coins = gain, motes = sold })
	return true, nil, { coins = gain }
end

function A.buy(self, player, s, args, _now)
	local p, c = s.profile, self.content
	local def = Economy.upgradeDef(c, args.id)
	if not def then
		return false, "unknown_upgrade", nil
	end
	local lvl = Economy.level(p, def.id)
	if lvl >= def.max then
		return false, "max_level", nil
	end
	local cost = Economy.upgradeCost(def, lvl)
	if p.coins < cost then
		return false, "not_enough_coins", nil
	end
	p.coins -= cost
	p.upgrades[def.id] = lvl + 1
	Quests.record(p, "upgrade", 1)
	self:_applyStats(player)
	return true, nil, { id = def.id, level = lvl + 1 }
end

function A.hatch(self, _player, s, args, now)
	local p, c = s.profile, self.content
	local ok, err, results = Gacha.hatch(c, p, args.egg, args.count, self.deps.rng, now, self:_serverLuck(now))
	if not ok then
		return false, err, nil
	end
	for _, r in results do
		if #p.equipped < Economy.slots(c, p) then
			table.insert(p.equipped, r.id)
		end
	end
	Quests.record(p, "hatch", #results)
	return true, nil, { results = results }
end

function A.equip(self, _player, s, args, _now)
	local ok, err = Collection.equip(self.content, s.profile, args.id)
	return ok, err, nil
end

function A.unequip(_self, _player, s, args, _now)
	local ok, err = Collection.unequip(s.profile, args.id)
	return ok, err, nil
end

function A.autoequip(self, _player, s, _args, _now)
	Collection.autoEquip(self.content, s.profile)
	return true, nil, nil
end

function A.fuse(self, _player, s, args, _now)
	local ok, err, id = Collection.fuse(self.content, s.profile, args.kind, args.tier)
	return ok, err, ok and { id = id } or nil
end

function A.rebirth(self, player, s, _args, now)
	local ok, err, gems = Rebirth.perform(self.content, s.profile, now)
	if ok then
		self:_applyStats(player)
		self.deps.notify(player, "rebirth", { gems = gems, count = s.profile.rebirths })
	end
	return ok, err, ok and { gems = gems } or nil
end

function A.zone(self, _player, s, args, _now)
	local ok, err = Zones.buy(self.content, s.profile, args.id)
	return ok, err, nil
end

function A.daily(self, _player, s, _args, now)
	local ok, err, reward = Daily.claim(self.content, s.profile, now)
	return ok, err, reward
end

function A.quest(_self, _player, s, args, _now)
	local ok, err, reward = Quests.claim(s.profile, args.index)
	return ok, err, reward
end

function A.code(self, _player, s, args, now)
	local ok, err, reward = Codes.redeem(self.content, s.profile, args.code, now)
	return ok, err, reward
end

-- Punto de entrada de los pedidos remotos. Devuelve siempre una tabla { ok, err?, ... } y nunca lanza errores por datos del cliente.
function Game:handle(player, action, args)
	local s = self.sessions[player]
	if not s then
		return { ok = false, err = "no_session" }
	end
	local now = self:_now()
	if not self.limiter:take(player, now) then
		return { ok = false, err = "rate_limited" }
	end
	local clean, verr = Remotes.validate(action, args)
	if not clean then
		return { ok = false, err = verr }
	end
	Quests.ensure(self.content, s.profile, now)
	local ok, err, extra = A[action](self, player, s, clean, now)
	if ok then
		Profile.sanitize(s.profile, self.content)
		self:push(player)
	end
	local reply = { ok = ok, err = err }
	if type(extra) == "table" then
		for k, v in extra do
			reply[k] = v
		end
	end
	return reply
end

-- ───────────────────────────────────────────────────────────── mundo: motas
function Game:_respawnSeconds(now: number): number
	local ev = Events.at(self.content, now)
	return self.content.motes.respawn / ev.spawnMult
end

-- Recoge las motas dentro del radio del imán de cada jugador (autoridad del servidor; el cliente no manda nada).
function Game:collectTick(now: number)
	for id, m in self.motes do
		if m.taken and now >= m.backAt then
			m.taken = false
			self.deps.onMote(id, true)
		end
	end
	local ev = Events.at(self.content, now)
	for player, s in self.sessions do
		local pos = self.deps.position(player)
		local p = s.profile
		if pos then
			local radius = Economy.magnet(self.content, p)
			local cap = Economy.bagCapacity(self.content, p)
			local took = 0
			for id, m in self.motes do
				if p.bag.count >= cap then
					break
				end
				if not m.taken and (m.x - pos.x) ^ 2 + (m.z - pos.z) ^ 2 <= radius ^ 2 then
					if p.zones[m.zone] then
						m.taken = true
						m.backAt = now + self:_respawnSeconds(now)
						p.bag.count += 1
						p.bag.value += Economy.moteValue(self.content, p, m.zone, now, ev.valueMult)
						p.stats.motes += 1
						took += 1
						self.deps.onMote(id, false)
					elseif now - s.lockedNotice > 6 then
						s.lockedNotice = now
						self.deps.notify(player, "zone_locked", { zone = m.zone })
					end
				end
			end
			if took > 0 then
				Quests.record(p, "collect", took)
				if Events.beaconPush(self.content, self.beacon, took, self:_players(), now) then
					for other in self.sessions do
						self.deps.notify(other, "beacon", { seconds = self.content.events.beaconBuff.seconds })
					end
				end
				if p.bag.count >= cap then
					self.deps.notify(player, "bag_full", {})
				end
				self:push(player)
			end
		end
	end
end

-- Un paso por segundo: producción pasiva, cambio de evento, misiones del día y guardado automático.
function Game:secondTick(now: number)
	local ev = Events.at(self.content, now)
	local changed = ev.active ~= self.lastEvent
	self.lastEvent = ev.active
	for player, s in self.sessions do
		local p = s.profile
		s.passiveFrac += Economy.passive(self.content, p) * (ev.active and ev.valueMult or 1)
		local whole = math.floor(s.passiveFrac)
		if whole > 0 then
			s.passiveFrac -= whole
			Economy.credit(p, whole)
		end
		Quests.ensure(self.content, p, now)
		if changed then
			self.deps.notify(player, ev.active and "event_start" or "event_end", { endsIn = ev.endsIn })
		end
		if now - s.lastSave >= AUTOSAVE_SECONDS then
			s.lastSave = now
			p.lastSeen = now
			local userId, copy = s.userId, Util.deepCopy(p)
			self.deps.spawn(function()
				self.deps.persistence:save(userId, copy, false)
			end)
		end
		self:pushTick(player)
	end
end

return Game
