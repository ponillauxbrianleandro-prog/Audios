--!nonstrict
-- Inventario de compañeros: alta, equipar, fusionar. Los identificadores son texto ("1", "2"…) para que el perfil sea JSON válido.
local Util = require(script.Parent.Util)
local Economy = require(script.Parent.Economy)

local Collection = {}

function Collection.count(p): number
	return Util.count(p.wisps)
end

function Collection.add(content, p, kind: string, tier: number?): (boolean, string?, string?)
	if Collection.count(p) >= content.player.inventoryMax then
		return false, "inventory_full", nil
	end
	local id = tostring(p.nextId)
	p.nextId += 1
	p.wisps[id] = { kind = kind, tier = tier or 1 }
	return true, nil, id
end

function Collection.isEquipped(p, id: string): boolean
	return table.find(p.equipped, id) ~= nil
end

function Collection.equip(content, p, id: string): (boolean, string?)
	if type(id) ~= "string" or not p.wisps[id] then
		return false, "unknown_wisp"
	end
	if Collection.isEquipped(p, id) then
		return false, "already_equipped"
	end
	if #p.equipped >= Economy.slots(content, p) then
		return false, "no_free_slot"
	end
	table.insert(p.equipped, id)
	return true, nil
end

function Collection.unequip(p, id: string): (boolean, string?)
	local i = type(id) == "string" and table.find(p.equipped, id)
	if not i then
		return false, "not_equipped"
	end
	table.remove(p.equipped, i)
	return true, nil
end

-- Equipa los mejores compañeros (por multiplicador) hasta llenar las casillas.
function Collection.autoEquip(content, p)
	local ids = {}
	for id in p.wisps do
		table.insert(ids, id)
	end
	table.sort(ids, function(a, b)
		local ma, mb = Economy.wispInstanceMult(content, p.wisps[a]), Economy.wispInstanceMult(content, p.wisps[b])
		if ma ~= mb then
			return ma > mb
		end
		return tonumber(a) < tonumber(b)
	end)
	p.equipped = {}
	for _, id in ids do
		if #p.equipped >= Economy.slots(content, p) then
			break
		end
		table.insert(p.equipped, id)
	end
end

-- Fusiona `fusion.need` copias de la misma especie y nivel en una de nivel superior. Gasta primero las no equipadas.
function Collection.fuse(content, p, kind: string, tier: number): (boolean, string?, string?)
	if type(kind) ~= "string" or type(tier) ~= "number" or tier ~= math.floor(tier) then
		return false, "bad_args", nil
	end
	if not Util.find(content.wisps, "id", kind) then
		return false, "unknown_wisp", nil
	end
	if tier < 1 or tier >= content.fusion.maxTier then
		return false, "max_tier", nil
	end
	local free, used = {}, {}
	for id, inst in p.wisps do
		if inst.kind == kind and inst.tier == tier then
			table.insert(Collection.isEquipped(p, id) and used or free, id)
		end
	end
	local byNum = function(a, b)
		return tonumber(a) < tonumber(b)
	end
	table.sort(free, byNum)
	table.sort(used, byNum)
	if #free + #used < content.fusion.need then
		return false, "not_enough_copies", nil
	end
	local chosen = {}
	for _, list in { free, used } do
		for _, id in list do
			if #chosen < content.fusion.need then
				table.insert(chosen, id)
			end
		end
	end
	for _, id in chosen do
		p.wisps[id] = nil
		local i = table.find(p.equipped, id)
		if i then
			table.remove(p.equipped, i)
		end
	end
	local ok, err, newId = Collection.add(content, p, kind, tier + 1)
	if not ok then
		return false, err, nil
	end
	p.stats.fused += 1
	if #p.equipped < Economy.slots(content, p) then
		table.insert(p.equipped, newId)
	end
	return true, nil, newId
end

return Collection
