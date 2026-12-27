--!nonstrict
-- Códigos canjeables: se validan en el servidor, una vez por perfil, con vencimiento opcional.
local Codes = {}

function Codes.normalize(text: any): string?
	if type(text) ~= "string" or #text < 3 or #text > 24 then
		return nil
	end
	local trimmed = string.gsub(text, "^%s*(.-)%s*$", "%1")
	local t = string.upper(trimmed)
	if not string.match(t, "^[A-Z0-9%-]+$") then
		return nil
	end
	return t
end

function Codes.redeem(content, p, text: any, now: number): (boolean, string?, any?)
	local code = Codes.normalize(text)
	if not code then
		return false, "invalid_code", nil
	end
	for _, def in content.codes do
		if def.code == code then
			if def.expires and now > def.expires then
				return false, "expired_code", nil
			end
			if p.codes[code] then
				return false, "already_redeemed", nil
			end
			p.codes[code] = now
			p.coins += def.reward.coins or 0
			p.gems += def.reward.gems or 0
			p.tickets += def.reward.tickets or 0
			if def.reward.luckSeconds then
				p.boosts.luck = {
					mult = 2,
					untilT = math.max(now, (p.boosts.luck and p.boosts.luck.untilT) or 0) + def.reward.luckSeconds,
				}
			end
			return true, nil, def.reward
		end
	end
	return false, "invalid_code", nil
end

return Codes
