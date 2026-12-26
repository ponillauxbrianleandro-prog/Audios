--!nonstrict
-- Recompensa diaria con racha: reclamar en días consecutivos (UTC) sube la racha; faltar un día la reinicia.
local Util = require(script.Parent.Util)

local Daily = {}

function Daily.status(content, p, now: number)
	local day = Util.dayIndex(now)
	local available = p.daily.lastDay ~= day
	local streak = p.daily.streak
	if available and p.daily.lastDay >= 0 and day - p.daily.lastDay > 1 then
		streak = 0
	end
	local nextStreak = available and streak + 1 or streak
	local n = #content.daily.rewards
	return {
		available = available,
		streak = streak,
		next = ((nextStreak - 1) % n) + 1,
		secondsLeft = (day + 1) * 86400 - now,
	}
end

function Daily.claim(content, p, now: number): (boolean, string?, any?)
	local s = Daily.status(content, p, now)
	if not s.available then
		return false, "already_claimed", nil
	end
	local reward = content.daily.rewards[s.next]
	p.daily.streak = s.streak + 1
	p.daily.lastDay = Util.dayIndex(now)
	local scale = 1 + 0.5 * p.rebirths
	p.coins += math.floor((reward.coins or 0) * scale)
	p.gems += reward.gems or 0
	p.tickets += reward.tickets or 0
	return true,
		nil,
		{
			coins = math.floor((reward.coins or 0) * scale),
			gems = reward.gems or 0,
			tickets = reward.tickets or 0,
			streak = p.daily.streak,
		}
end

return Daily
