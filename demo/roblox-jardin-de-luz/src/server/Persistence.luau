--!nonstrict
-- Guardado en DataStore con bloqueo de sesión (un solo servidor escribe un perfil a la vez), reintentos con espera creciente y sin
-- perder datos: si el almacén falla, el perfil sigue en memoria y se vuelve a intentar en el siguiente guardado.
-- `deps`: store (con :UpdateAsync(clave, función)), jobId, now() → segundos, wait(segundos), retries, lockSeconds.
local Persistence = {}
Persistence.__index = Persistence

function Persistence.new(deps)
	return setmetatable({
		store = deps.store,
		jobId = deps.jobId or "local",
		now = deps.now,
		wait = deps.wait or function() end,
		retries = deps.retries or 4,
		lockSeconds = deps.lockSeconds or 120,
	}, Persistence)
end

function Persistence:_key(userId)
	return "u_" .. tostring(userId)
end

function Persistence:_lockedByOther(old, now)
	return old ~= nil and old.lock ~= nil and old.lock.job ~= self.jobId and now - old.lock.t < self.lockSeconds
end

function Persistence:_update(key, transform)
	local lastErr
	for attempt = 1, self.retries do
		local ok, err = pcall(function()
			self.store:UpdateAsync(key, transform)
		end)
		if ok then
			return true, nil
		end
		lastErr = err
		self.wait(2 ^ (attempt - 1))
	end
	return false, tostring(lastErr)
end

-- Devuelve (datos | nil, estado): estado = nil si todo bien, "locked" si otro servidor tiene el perfil, "unavailable" si el almacén falla.
function Persistence:load(userId)
	local key, now = self:_key(userId), self.now()
	local data, locked = nil, false
	local ok = self:_update(key, function(old)
		if self:_lockedByOther(old, now) then
			locked = true
			return nil
		end
		locked = false
		data = old and old.data or nil
		local record = old or {}
		record.lock = { job = self.jobId, t = now }
		return record
	end)
	if not ok then
		return nil, "unavailable"
	end
	if locked then
		return nil, "locked"
	end
	return data, nil
end

-- `release`: libera el bloqueo (al salir). Devuelve (ok, motivo).
function Persistence:save(userId, profile, release: boolean?)
	local key, now = self:_key(userId), self.now()
	local wrote = false
	local ok, err = self:_update(key, function(old)
		if self:_lockedByOther(old, now) then
			wrote = false
			return nil
		end
		wrote = true
		return { data = profile, savedAt = now, lock = (not release) and { job = self.jobId, t = now } or nil }
	end)
	if not ok then
		return false, err
	end
	if not wrote then
		return false, "locked"
	end
	return true, nil
end

return Persistence
