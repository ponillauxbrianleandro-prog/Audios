--!strict
-- Utilidades puras (sin servicios de Roblox): se prueban fuera de Studio con Lune.
local Util = {}

function Util.isFinite(x: any): boolean
	return type(x) == "number" and x == x and x ~= math.huge and x ~= -math.huge
end

function Util.clamp(x: number, lo: number, hi: number): number
	return math.max(lo, math.min(hi, x))
end

-- Convierte lo que venga (NaN, infinito, nil, texto, tabla) en un número finito dentro de [lo, hi].
function Util.sane(x: any, lo: number, hi: number, fallback: number?): number
	if not Util.isFinite(x) then
		return fallback or lo
	end
	return Util.clamp(x :: number, lo, hi)
end

function Util.deepCopy(value: any): any
	if type(value) ~= "table" then
		return value
	end
	local out = {}
	for k, v in value do
		out[k] = Util.deepCopy(v)
	end
	return out
end

-- Generador pseudoaleatorio determinista (xorshift32): misma semilla, misma secuencia; devuelve valores en [0, 1).
function Util.rng(seed: number): () -> number
	local x = bit32.band(math.floor(seed), 0xFFFFFFFF)
	if x == 0 then
		x = 0x9E3779B9
	end
	return function()
		x = bit32.bxor(x, bit32.lshift(x, 13))
		x = bit32.bxor(x, bit32.rshift(x, 17))
		x = bit32.bxor(x, bit32.lshift(x, 5))
		return x / 4294967296
	end
end

function Util.dayIndex(epochSeconds: number): number
	return math.floor(epochSeconds / 86400)
end

function Util.sortedKeys(t: { [string]: any }): { string }
	local keys = {}
	for k in t do
		table.insert(keys, k)
	end
	table.sort(keys)
	return keys
end

function Util.count(t: { [any]: any }): number
	local n = 0
	for _ in t do
		n += 1
	end
	return n
end

function Util.find(list: { any }, key: string, value: any): any?
	for _, item in list do
		if item[key] == value then
			return item
		end
	end
	return nil
end

function Util.indexOf(list: { any }, key: string, value: any): number
	for i, item in list do
		if item[key] == value then
			return i
		end
	end
	return 0
end

return Util
