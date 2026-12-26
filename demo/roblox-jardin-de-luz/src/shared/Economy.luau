--!nonstrict
-- Economía pura: costos, multiplicadores y producción. Todas las funciones reciben el contenido (datos) y el perfil.
local Util = require(script.Parent.Util)

local Economy = {}

function Economy.upgradeDef(content, id: string)
	return Util.find(content.upgrades, "id", id)
end

function Economy.upgradeCost(def, level: number): number
	return math.floor(def.base * def.growth ^ level + 0.5)
end

function Economy.level(p, id: string): number
	return p.upgrades[id] or 0
end

function Economy.speed(content, p): number
	return content.player.walkSpeed + Economy.upgradeDef(content, "speed").perLevel * Economy.level(p, "speed")
end

function Economy.magnet(content, p): number
	return content.player.magnetBase + Economy.upgradeDef(content, "magnet").perLevel * Economy.level(p, "magnet")
end

function Economy.bagCapacity(content, p): number
	return content.player.bagBase + Economy.upgradeDef(content, "bag").perLevel * Economy.level(p, "bag")
end

local function boostActive(p, name: string, now: number): number
	local b = p.boosts[name]
	if b and b.untilT > now then
		return b.mult
	end
	return 1
end

function Economy.luck(content, p, now: number, serverLuck: number?): number
	return Economy.upgradeDef(content, "luck").perLevel * Economy.level(p, "luck")
		+ (boostActive(p, "luck", now) - 1)
		+ (serverLuck or 0)
end

function Economy.slots(content, p): number
	return content.player.slotsBase + math.min(p.rebirths, content.player.slotsMax - content.player.slotsBase)
end

function Economy.wispInstanceMult(content, inst): number
	local def = Util.find(content.wisps, "id", inst.kind)
	return def.mult * content.fusion.tierMult[inst.tier]
end

function Economy.wispMult(content, p): number
	local total = 1
	for _, id in p.equipped do
		total += Economy.wispInstanceMult(content, p.wisps[id])
	end
	return total
end

function Economy.rebirthMult(content, p): number
	return 1 + content.rebirth.multPer * p.rebirths
end

function Economy.valueMult(content, p): number
	return 1 + Economy.upgradeDef(content, "value").perLevel * Economy.level(p, "value")
end

-- Valor en monedas de UN mote recogido en `zoneId` (se fija al recogerlo).
function Economy.moteValue(content, p, zoneId: string, now: number, eventMult: number?): number
	local zone = Util.find(content.zones, "id", zoneId)
	return content.motes.value
		* zone.valueMult
		* Economy.valueMult(content, p)
		* Economy.wispMult(content, p)
		* Economy.rebirthMult(content, p)
		* boostActive(p, "value", now)
		* (eventMult or 1)
end

-- Monedas por segundo que producen los compañeros equipados aunque el jugador no recoja nada.
function Economy.passive(content, p): number
	local total = 0
	for _, id in p.equipped do
		local inst = p.wisps[id]
		local def = Util.find(content.wisps, "id", inst.kind)
		total += def.passive * content.fusion.tierMult[inst.tier]
	end
	return total * Economy.rebirthMult(content, p)
end

function Economy.offline(content, p, seconds: number): number
	local s = Util.clamp(seconds, 0, content.offline.capSeconds)
	return math.floor(Economy.passive(content, p) * s * content.offline.efficiency)
end

function Economy.credit(p, amount: number)
	p.coins += amount
	p.run.earned += amount
	p.stats.coins += amount
end

return Economy
