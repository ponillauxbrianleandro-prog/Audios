--!nocheck
local Test = require("./lib/test")
local Economy = require("../src/shared/Economy")
local Config = require("../src/shared/Config")

Test.case("costo de mejora: geométrico y entero", function()
	Test.eq(Economy.upgradeCost(Config, 0), 10)
	Test.eq(Economy.upgradeCost(Config, 1), 13)
	Test.eq(Economy.upgradeCost(Config, 5), 44)
end)

Test.case("ingreso por segundo crece por nivel", function()
	Test.near(Economy.incomePerSecond(Config, 0), 1, 1e-9)
	Test.near(Economy.incomePerSecond(Config, 2), 1.5625, 1e-9)
end)

Test.case("el costo y el ingreso son estrictamente crecientes hasta el nivel máximo", function()
	for level = 1, Config.maxLevel - 1 do
		Test.truthy(Economy.upgradeCost(Config, level) > Economy.upgradeCost(Config, level - 1), `costo nivel {level}`)
		Test.truthy(
			Economy.incomePerSecond(Config, level) > Economy.incomePerSecond(Config, level - 1),
			`ingreso nivel {level}`
		)
	end
end)

Test.case("comprar descuenta monedas, sube de nivel y no muta el estado de entrada", function()
	local before = { coins = 25, level = 0 }
	local after, bought = Economy.buy(before, Config)
	Test.eq(bought, true)
	Test.eq(after.coins, 15)
	Test.eq(after.level, 1)
	Test.eq(before.coins, 25, "estado original")
	Test.eq(before.level, 0, "estado original")
end)

Test.case("no se compra sin saldo ni por encima del nivel máximo", function()
	local poor, boughtPoor = Economy.buy({ coins = 9, level = 0 }, Config)
	Test.eq(boughtPoor, false)
	Test.eq(poor.coins, 9)
	local rich, boughtMax = Economy.buy({ coins = 10 ^ 12, level = Config.maxLevel }, Config)
	Test.eq(boughtMax, false)
	Test.eq(rich.level, Config.maxLevel)
end)

Test.case("ganancias sin conexión: con tope y sin negativos", function()
	Test.eq(Economy.offlineEarnings(Config, 0, 10000, 3600), 3600)
	Test.eq(Economy.offlineEarnings(Config, 0, -50, 3600), 0)
	Test.eq(Economy.offlineEarnings(Config, 2, 100, 3600), 156)
end)

Test.case("secuencia pseudoaleatoria de compras: las monedas nunca son negativas y el nivel nunca baja", function()
	-- Generador congruencial propio: Lune no trae `Random` de Roblox y así la secuencia es idéntica en cualquier entorno.
	local seed = 12345
	local function nextInt(lo: number, hi: number): number
		seed = (seed * 1103515245 + 12345) % 2147483648
		return lo + seed % (hi - lo + 1)
	end
	local state = { coins = 0, level = 0 }
	local lastLevel = 0
	for _ = 1, 500 do
		state.coins += nextInt(0, 60)
		local newState = Economy.buy(state, Config)
		state = newState
		Test.truthy(state.coins >= 0, "monedas no negativas")
		Test.truthy(state.level >= lastLevel, "el nivel no baja")
		lastLevel = state.level
	end
	Test.truthy(state.level > 3, "la secuencia debe progresar")
end)
