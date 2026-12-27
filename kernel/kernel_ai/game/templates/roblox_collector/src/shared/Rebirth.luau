--!nonstrict
-- Renacer («Amanecer»): reinicia la partida a cambio de un multiplicador permanente, más casillas de compañeros y gemas.
local Util = require(script.Parent.Util)

local Rebirth = {}

-- Monedas que hay que ganar en la partida para renacer por vez número `rebirths + 1`. `growth` puede ser un número (misma razón siempre) o una lista:
-- el paso i usa growth[i] y el último valor se repite. Así los primeros renacimientos (que abren zonas nuevas, con mucho más valor por mota) exigen más.
function Rebirth.requirement(content, rebirths: number): number
	local growth = content.rebirth.growth
	if type(growth) == "number" then
		return math.floor(content.rebirth.baseCoins * growth ^ rebirths)
	end
	local need = content.rebirth.baseCoins
	for i = 1, rebirths do
		need *= growth[math.min(i, #growth)]
	end
	return math.floor(need)
end

function Rebirth.progress(content, p): number
	return Util.clamp(p.run.earned / Rebirth.requirement(content, p.rebirths), 0, 1)
end

function Rebirth.can(content, p): boolean
	return p.run.earned >= Rebirth.requirement(content, p.rebirths)
end

function Rebirth.perform(content, p, now: number): (boolean, string?, number?)
	if not Rebirth.can(content, p) then
		return false, "not_ready", nil
	end
	local gems = content.rebirth.gemsBase + p.rebirths
	p.rebirths += 1
	p.stats.rebirths += 1
	p.gems += gems
	p.coins = 0
	p.bag = { count = 0, value = 0 }
	for id in p.upgrades do
		p.upgrades[id] = 0
	end
	p.zones = { [content.zones[1].id] = true }
	p.run = { earned = 0, startedAt = now }
	return true, nil, gems
end

return Rebirth
