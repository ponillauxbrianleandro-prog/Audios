--!nonstrict
-- Zonas: se compran una vez (monedas) y piden renacimientos mínimos.
local Util = require(script.Parent.Util)

local Zones = {}

function Zones.status(content, p, zoneId: string)
	local zone = Util.find(content.zones, "id", zoneId)
	if not zone then
		return nil
	end
	return {
		owned = p.zones[zoneId] == true,
		rebirthsOk = p.rebirths >= zone.unlock.rebirths,
		cost = zone.unlock.coins,
		needRebirths = zone.unlock.rebirths,
	}
end

function Zones.buy(content, p, zoneId: string): (boolean, string?)
	local s = type(zoneId) == "string" and Zones.status(content, p, zoneId)
	if not s then
		return false, "unknown_zone"
	end
	if s.owned then
		return false, "already_owned"
	end
	if not s.rebirthsOk then
		return false, "need_rebirths"
	end
	if p.coins < s.cost then
		return false, "not_enough_coins"
	end
	p.coins -= s.cost
	p.zones[zoneId] = true
	return true, nil
end

return Zones
