--!nonstrict
-- Cubo de fichas por clave (jugador/acción): limita la frecuencia de los pedidos remotos para que un cliente no sature al servidor.
local RateLimit = {}
RateLimit.__index = RateLimit

function RateLimit.new(ratePerSecond: number, burst: number)
	return setmetatable({ rate = ratePerSecond, burst = burst, buckets = {} }, RateLimit)
end

function RateLimit:take(key: any, now: number): boolean
	local b = self.buckets[key]
	if not b then
		b = { tokens = self.burst, last = now }
		self.buckets[key] = b
	end
	b.tokens = math.min(self.burst, b.tokens + math.max(0, now - b.last) * self.rate)
	b.last = now
	if b.tokens >= 1 then
		b.tokens -= 1
		return true
	end
	return false
end

function RateLimit:forget(key: any)
	self.buckets[key] = nil
end

return RateLimit
