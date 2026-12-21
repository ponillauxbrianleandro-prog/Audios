--!nonstrict
-- Huevos: tablas de probabilidad con suerte y «piedad» (garantía tras N tiradas sin rareza alta). Todo con un generador inyectado,
-- así las pruebas son deterministas y se puede medir la distribución real.
local Util = require(script.Parent.Util)
local Collection = require(script.Parent.Collection)
local Economy = require(script.Parent.Economy)

local Gacha = {}

local function rarityIndex(content, id: string): number
	return Util.indexOf(content.rarities, "id", id)
end

-- Pesos ajustados por suerte: cada escalón de rareza pesa (1 + suerte × escalón) veces más. `minRarity` descarta lo inferior.
function Gacha.weights(content, egg, luck: number, minRarity: number?)
	local list, total = {}, 0
	for _, entry in egg.pool do
		local def = Util.find(content.wisps, "id", entry.wisp)
		local idx = rarityIndex(content, def.rarity)
		if idx >= (minRarity or 1) then
			local w = entry.weight * (1 + math.max(0, luck) * (idx - 1))
			table.insert(list, { def = def, weight = w, index = idx })
			total += w
		end
	end
	return list, total
end

function Gacha.pick(list, total: number, r: number)
	local x = r * total
	for _, item in list do
		x -= item.weight
		if x < 0 then
			return item
		end
	end
	return list[#list]
end

-- Una tirada. Modifica la cuenta de piedad del perfil. Devuelve la definición del compañero y si fue garantizado.
function Gacha.roll(content, p, egg, rng: () -> number, luck: number)
	local pityIdx = rarityIndex(content, content.gacha.pityRarity)
	local count = p.pity[egg.id] or 0
	local forced = count + 1 >= egg.pityAt
	local list, total = Gacha.weights(content, egg, luck, forced and pityIdx or 1)
	local item = Gacha.pick(list, total, rng())
	p.pity[egg.id] = item.index >= pityIdx and 0 or count + 1
	return item.def, forced and item.index >= pityIdx and count + 1 >= egg.pityAt
end

-- Eclosión de `count` huevos (1 a content.gacha.maxBatch). Valida todo antes de cobrar; si el inventario no alcanza, no cobra nada.
function Gacha.hatch(content, p, eggId: string, count: number, rng: () -> number, now: number, serverLuck: number?)
	local egg = Util.find(content.eggs, "id", eggId)
	if type(eggId) ~= "string" or not egg then
		return false, "unknown_egg", nil
	end
	if type(count) ~= "number" or count ~= math.floor(count) or count < 1 or count > content.gacha.maxBatch then
		return false, "bad_count", nil
	end
	if not p.zones[egg.zone] then
		return false, "zone_locked", nil
	end
	if Collection.count(p) + count > content.player.inventoryMax then
		return false, "inventory_full", nil
	end
	local cost = (egg.cost.coins or 0) * count
	local gemCost = (egg.cost.gems or 0) * count
	local usedTicket = false
	if cost > 0 and count == 1 and p.tickets > 0 and egg.zone == content.zones[1].id then
		usedTicket, cost, gemCost = true, 0, 0
	end
	if p.coins < cost or p.gems < gemCost then
		return false, "not_enough_funds", nil
	end
	p.coins -= cost
	p.gems -= gemCost
	if usedTicket then
		p.tickets -= 1
	end
	local luck = Economy.luck(content, p, now, serverLuck)
	local results = {}
	for _ = 1, count do
		local def, guaranteed = Gacha.roll(content, p, egg, rng, luck)
		local _, _, id = Collection.add(content, p, def.id, 1)
		p.stats.hatched += 1
		table.insert(results, { id = id, kind = def.id, rarity = def.rarity, guaranteed = guaranteed })
	end
	return true, nil, results
end

return Gacha
