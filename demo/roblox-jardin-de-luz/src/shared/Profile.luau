--!nonstrict
-- Perfil del jugador: valores por defecto, migración entre versiones y saneamiento de lo que viene del DataStore.
-- Todo lo que se guarda usa claves de texto y números finitos (el DataStore serializa en JSON).
local Util = require(script.Parent.Util)

local Profile = {}
Profile.SCHEMA = 1
local BIG = 1e18

function Profile.default(content, now: number)
	local zones = {}
	zones[content.zones[1].id] = true
	local upgrades = {}
	for _, def in content.upgrades do
		upgrades[def.id] = 0
	end
	return {
		v = Profile.SCHEMA,
		createdAt = now,
		lastSeen = now,
		coins = 0,
		gems = 0,
		tickets = content.player.startTickets or 0,
		bag = { count = 0, value = 0 },
		upgrades = upgrades,
		wisps = {},
		equipped = {},
		nextId = 1,
		pity = {},
		rebirths = 0,
		zones = zones,
		run = { earned = 0, startedAt = now },
		stats = { motes = 0, coins = 0, hatched = 0, fused = 0, rebirths = 0, quests = 0 },
		daily = { streak = 0, lastDay = -1 },
		quests = { day = -1, list = {} },
		codes = {},
		boosts = {},
	}
end

local function isArray(t)
	return type(t) == "table" and (#t > 0 or next(t) == nil)
end

local function fill(dst, src)
	for k, v in src do
		if dst[k] == nil then
			dst[k] = Util.deepCopy(v)
		elseif type(v) == "table" and type(dst[k]) == "table" and not isArray(v) then
			fill(dst[k], v)
		end
	end
end

-- Corrige en el lugar: números finitos y acotados, referencias válidas, sin contenido desconocido.
function Profile.sanitize(p, content)
	p.coins = math.floor(Util.sane(p.coins, 0, BIG))
	p.gems = math.floor(Util.sane(p.gems, 0, BIG))
	p.tickets = math.floor(Util.sane(p.tickets, 0, 1e6))
	p.rebirths = math.floor(Util.sane(p.rebirths, 0, 1e4))
	p.lastSeen = Util.sane(p.lastSeen, 0, 4e9)
	p.createdAt = Util.sane(p.createdAt, 0, 4e9)
	p.bag.count = math.floor(Util.sane(p.bag.count, 0, 1e6))
	p.bag.value = Util.sane(p.bag.value, 0, BIG)
	p.run.earned = Util.sane(p.run.earned, 0, BIG)
	p.run.startedAt = Util.sane(p.run.startedAt, 0, 4e9)
	for _, def in content.upgrades do
		p.upgrades[def.id] = math.floor(Util.sane(p.upgrades[def.id], 0, def.max))
	end
	for id in p.upgrades do
		if not Util.find(content.upgrades, "id", id) then
			p.upgrades[id] = nil
		end
	end
	local maxId = 0
	for id, inst in p.wisps do
		local n = tonumber(id)
		if type(inst) ~= "table" or not n or not Util.find(content.wisps, "id", inst.kind) then
			p.wisps[id] = nil
		else
			inst.tier = math.floor(Util.sane(inst.tier, 1, content.fusion.maxTier, 1))
			maxId = math.max(maxId, n)
		end
	end
	p.nextId = math.max(math.floor(Util.sane(p.nextId, 1, 1e9, 1)), maxId + 1)
	local seen, kept = {}, {}
	local slots = content.player.slotsBase + math.min(p.rebirths, content.player.slotsMax - content.player.slotsBase)
	for _, id in p.equipped do
		if type(id) == "string" and p.wisps[id] and not seen[id] and #kept < slots then
			seen[id] = true
			table.insert(kept, id)
		end
	end
	p.equipped = kept
	for id in p.zones do
		if not Util.find(content.zones, "id", id) then
			p.zones[id] = nil
		end
	end
	p.zones[content.zones[1].id] = true
	for id, n in p.pity do
		p.pity[id] = (Util.find(content.eggs, "id", id) and math.floor(Util.sane(n, 0, 1e6))) or nil
	end
	p.daily.streak = math.floor(Util.sane(p.daily.streak, 0, 1e6))
	p.daily.lastDay = math.floor(Util.sane(p.daily.lastDay, -1, 1e6, -1))
	for key, v in p.stats do
		p.stats[key] = Util.sane(v, 0, BIG)
	end
	return p
end

-- `raw` es lo leído del almacén (o nil). Devuelve (perfil, nil) o (nil, "future_version") si fue guardado por una versión más nueva
-- del juego: en ese caso NO se debe sobrescribir.
function Profile.migrate(raw, content, now: number)
	if raw == nil then
		return Profile.default(content, now), nil
	end
	if type(raw) ~= "table" then
		return nil, "corrupt"
	end
	local v = raw.v
	if type(v) ~= "number" then
		v = 1
	end
	if v > Profile.SCHEMA then
		return nil, "future_version"
	end
	local p = Util.deepCopy(raw)
	fill(p, Profile.default(content, now))
	p.v = Profile.SCHEMA
	return Profile.sanitize(p, content), nil
end

return Profile
