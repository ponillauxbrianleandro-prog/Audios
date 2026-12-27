--!strict
--[[
	Economía pura (sin servicios de Roblox): se prueba fuera de Studio con Lune.
	Curvas típicas de juegos de progresión: costo geométrico, ingreso por nivel y ganancias sin conexión con tope.
]]

export type Config = {
	baseCost: number,
	growth: number,
	baseIncome: number,
	incomeGrowth: number,
	maxLevel: number,
}

export type State = {
	coins: number,
	level: number,
}

local Economy = {}

function Economy.upgradeCost(cfg: Config, level: number): number
	return math.floor(cfg.baseCost * cfg.growth ^ level)
end

function Economy.incomePerSecond(cfg: Config, level: number): number
	return cfg.baseIncome * cfg.incomeGrowth ^ level
end

function Economy.canAfford(state: State, cfg: Config): boolean
	return state.level < cfg.maxLevel and state.coins >= Economy.upgradeCost(cfg, state.level)
end

-- Devuelve el estado nuevo y si la compra se hizo; nunca modifica el estado recibido.
function Economy.buy(state: State, cfg: Config): (State, boolean)
	if not Economy.canAfford(state, cfg) then
		return { coins = state.coins, level = state.level }, false
	end
	return { coins = state.coins - Economy.upgradeCost(cfg, state.level), level = state.level + 1 }, true
end

-- Ganancias acumuladas durante `seconds` de ausencia, con un tope (`capSeconds`) para que no se pueda abusar.
function Economy.offlineEarnings(cfg: Config, level: number, seconds: number, capSeconds: number): number
	local effective = math.clamp(seconds, 0, capSeconds)
	return math.floor(Economy.incomePerSecond(cfg, level) * effective)
end

return Economy
