--!nocheck
-- Contenido mínimo para probar la lógica sin depender del juego generado (nombres, precios y curvas reales).
return {
	schema = 1,
	id = "fixture",
	title = "Fixture",
	motes = { value = 1, respawn = 5, collectRadius = 8, perZone = 10, propsPerZone = 6 },
	player = { walkSpeed = 16, magnetBase = 6, bagBase = 10, slotsBase = 2, slotsMax = 4, inventoryMax = 12 },
	zones = {
		{ id = "a", name = "A", valueMult = 1, unlock = { coins = 0, rebirths = 0 }, props = { "tree" } },
		{ id = "b", name = "B", valueMult = 5, unlock = { coins = 1000, rebirths = 0 }, props = { "rock", "tree" } },
		{ id = "c", name = "C", valueMult = 20, unlock = { coins = 5000, rebirths = 1 }, props = { "crystal" } },
	},
	upgrades = {
		{ id = "bag", name = "Bolsa", base = 10, growth = 1.5, max = 5, perLevel = 5 },
		{ id = "speed", name = "Velocidad", base = 20, growth = 1.5, max = 5, perLevel = 1 },
		{ id = "magnet", name = "Imán", base = 20, growth = 1.5, max = 5, perLevel = 2 },
		{ id = "value", name = "Valor", base = 30, growth = 1.5, max = 5, perLevel = 0.25 },
		{ id = "luck", name = "Suerte", base = 50, growth = 1.6, max = 5, perLevel = 0.1 },
	},
	rarities = {
		{ id = "common", name = "Común", color = { 200, 200, 200 } },
		{ id = "rare", name = "Rara", color = { 80, 140, 255 } },
		{ id = "epic", name = "Épica", color = { 190, 90, 255 } },
	},
	gacha = { pityRarity = "rare", maxBatch = 10 },
	wisps = {
		{ id = "w1", name = "Uno", rarity = "common", zone = "a", mult = 0.1, passive = 0.5 },
		{ id = "w2", name = "Dos", rarity = "common", zone = "a", mult = 0.12, passive = 0.6 },
		{ id = "w3", name = "Tres", rarity = "rare", zone = "a", mult = 0.5, passive = 2 },
		{ id = "w4", name = "Cuatro", rarity = "epic", zone = "a", mult = 2, passive = 8 },
	},
	eggs = {
		{
			id = "egg_a",
			name = "Huevo A",
			zone = "a",
			cost = { coins = 100 },
			pityAt = 5,
			pool = {
				{ wisp = "w1", weight = 60 },
				{ wisp = "w2", weight = 30 },
				{ wisp = "w3", weight = 9 },
				{ wisp = "w4", weight = 1 },
			},
		},
		{
			id = "egg_b",
			name = "Huevo B",
			zone = "b",
			cost = { coins = 500 },
			pityAt = 5,
			pool = { { wisp = "w3", weight = 1 } },
		},
	},
	rebirth = { baseCoins = 1000, growth = 2, multPer = 0.5, gemsBase = 5 },
	fusion = { need = 3, maxTier = 3, tierMult = { 1, 2, 5 } },
	quests = {
		perDay = 2,
		templates = {
			{ kind = "collect", base = 10, per = 5, reward = { gems = 2 } },
			{ kind = "sell", base = 100, per = 50, reward = { coins = 200 } },
			{ kind = "hatch", base = 2, per = 1, reward = { tickets = 1 } },
			{ kind = "upgrade", base = 2, per = 1, reward = { gems = 1 } },
		},
	},
	daily = {
		rewards = {
			{ coins = 100 },
			{ coins = 200 },
			{ gems = 5 },
			{ coins = 400 },
			{ coins = 600 },
			{ gems = 10 },
			{ tickets = 1, coins = 1000 },
		},
	},
	events = {
		cycle = 1200,
		duration = 180,
		valueMult = 2,
		spawnMult = 2,
		beaconGoalPerPlayer = 100,
		beaconBuff = { luck = 0.25, seconds = 300 },
	},
	codes = {
		{ code = "HOLA", reward = { coins = 500, gems = 5 } },
		{ code = "VIEJO", reward = { coins = 1 }, expires = 1000 },
		{ code = "SUERTE", reward = { luckSeconds = 600 } },
	},
	offline = { capSeconds = 28800, efficiency = 0.5 },
}
