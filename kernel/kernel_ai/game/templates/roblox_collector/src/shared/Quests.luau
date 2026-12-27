--!nonstrict
-- Misiones diarias: 3 por día, generadas por la fecha (todos los servidores generan las mismas para el mismo día UTC).
local Util = require(script.Parent.Util)

local Quests = {}

function Quests.generate(content, p, day: number)
	local r = Util.rng(day * 7919 + 17)
	local pool = table.clone(content.quests.templates)
	local list = {}
	for _ = 1, math.min(content.quests.perDay, #pool) do
		local i = 1 + math.floor(r() * #pool)
		local t = table.remove(pool, i)
		local scale = 1 + 0.5 * p.rebirths
		table.insert(list, {
			kind = t.kind,
			target = math.floor((t.base + t.per * r() * 4) * scale),
			progress = 0,
			claimed = false,
			reward = Util.deepCopy(t.reward),
		})
	end
	return list
end

-- Regenera las misiones si cambió el día. Devuelve true si hubo cambio.
function Quests.ensure(content, p, now: number): boolean
	local day = Util.dayIndex(now)
	if p.quests.day == day then
		return false
	end
	p.quests = { day = day, list = Quests.generate(content, p, day) }
	return true
end

function Quests.record(p, kind: string, amount: number)
	for _, q in p.quests.list do
		if q.kind == kind and not q.claimed then
			q.progress = math.min(q.target, q.progress + amount)
		end
	end
end

function Quests.claim(p, index: number): (boolean, string?, any?)
	local q = type(index) == "number" and p.quests.list[index]
	if not q then
		return false, "unknown_quest", nil
	end
	if q.claimed then
		return false, "already_claimed", nil
	end
	if q.progress < q.target then
		return false, "not_done", nil
	end
	q.claimed = true
	p.coins += q.reward.coins or 0
	p.gems += q.reward.gems or 0
	p.tickets += q.reward.tickets or 0
	p.stats.quests += 1
	return true, nil, q.reward
end

return Quests
