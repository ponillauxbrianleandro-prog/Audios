--!nonstrict
-- Evento temporal (determinista por reloj: todos los servidores coinciden) y baliza comunitaria del servidor.
local Events = {}

function Events.at(content, t: number)
	local e = content.events
	local phase = t % e.cycle
	if phase < e.duration then
		return {
			active = true,
			endsIn = e.duration - phase,
			startsIn = 0,
			valueMult = e.valueMult,
			spawnMult = e.spawnMult,
		}
	end
	return { active = false, endsIn = 0, startsIn = e.cycle - phase, valueMult = 1, spawnMult = 1 }
end

function Events.newBeacon()
	return { progress = 0, buffUntil = 0, completed = 0 }
end

function Events.beaconGoal(content, players: number): number
	return content.events.beaconGoalPerPlayer * math.max(1, players)
end

-- Suma aporte; si se llega a la meta, activa el beneficio de suerte para todo el servidor. Devuelve true al completarse.
function Events.beaconPush(content, beacon, amount: number, players: number, now: number): boolean
	beacon.progress += amount
	local goal = Events.beaconGoal(content, players)
	if beacon.progress >= goal then
		beacon.progress -= goal
		beacon.completed += 1
		beacon.buffUntil = now + content.events.beaconBuff.seconds
		return true
	end
	return false
end

function Events.serverLuck(content, beacon, now: number): number
	return beacon.buffUntil > now and content.events.beaconBuff.luck or 0
end

return Events
