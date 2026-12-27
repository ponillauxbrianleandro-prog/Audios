--!strict
-- Formato de números y tiempos para la interfaz.
local Format = {}

local SUFFIX = { "", "K", "M", "B", "T", "Qa", "Qi", "Sx", "Sp", "Oc", "No", "Dc" }

local function trim(text: string): string
	if string.find(text, ".", 1, true) then
		text = string.gsub(text, "0+$", "")
		text = string.gsub(text, "%.$", "")
	end
	return text
end

function Format.number(n: number): string
	if n ~= n then
		return "0"
	end
	if n < 0 then
		return "-" .. Format.number(-n)
	end
	if n < 1000 then
		return tostring(math.floor(n))
	end
	if n == math.huge then
		return "∞"
	end
	local idx = math.min(math.floor(math.log10(n) / 3), #SUFFIX - 1)
	local scaled = n / 10 ^ (idx * 3)
	local function render(s: number): string
		if s < 10 then
			return string.format("%.2f", s)
		elseif s < 100 then
			return string.format("%.1f", s)
		end
		return string.format("%.0f", s)
	end
	local text = render(scaled)
	if (tonumber(text) or 0) >= 1000 and idx < #SUFFIX - 1 then
		idx += 1
		text = render(scaled / 1000)
	end
	return trim(text) .. SUFFIX[idx + 1]
end

function Format.duration(seconds: number): string
	local s = math.max(0, math.floor(seconds))
	if s >= 3600 then
		return string.format("%dh %02dm", s // 3600, (s % 3600) // 60)
	elseif s >= 60 then
		return string.format("%dm %02ds", s // 60, s % 60)
	end
	return string.format("%ds", s)
end

function Format.percent(x: number): string
	return string.format("%d%%", math.floor(x * 100 + 0.5))
end

return Format
