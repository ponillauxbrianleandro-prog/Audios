--!nonstrict
-- Arranque del servidor: crea los remotos, construye el mundo, conecta jugadores y programa los pasos periódicos.
-- La lógica vive en Game (probada sin Roblox); acá solo se cablean los servicios reales.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local DataStoreService = game:GetService("DataStoreService")
local RunService = game:GetService("RunService")
local Lighting = game:GetService("Lighting")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Content = require(Shared.Content)
local Theme = require(Shared.Theme)
local Strings = require(Shared.Strings)
local Layout = require(Shared.Layout)
local Game = require(script.Parent.Game)
local Look = require(script.Parent.Look)
local Persistence = require(script.Parent.Persistence)
local World = require(script.Parent.World)

local strings = Strings[Content.lang] or Strings.es

-- ───────────────────────────────────────────────────────────── remotos
local remotes = Instance.new("Folder")
remotes.Name = "Remotes"
local actionRemote = Instance.new("RemoteFunction")
actionRemote.Name = "Action"
actionRemote.Parent = remotes
local stateRemote = Instance.new("RemoteEvent")
stateRemote.Name = "State"
stateRemote.Parent = remotes
local notifyRemote = Instance.new("RemoteEvent")
notifyRemote.Name = "Notify"
notifyRemote.Parent = remotes
remotes.Parent = ReplicatedStorage

-- ───────────────────────────────────────────────────────────── almacén
-- En Studio sin acceso a la API de servicios el DataStore siempre falla: se usa memoria y se avisa (el progreso no se conserva).
local function memoryStore()
	local data = {}
	return {
		UpdateAsync = function(_, key, transform)
			local new = transform(data[key])
			if new ~= nil then
				data[key] = new
			end
			return new
		end,
	}
end

local store
local scoreStore
if RunService:IsStudio() then
	warn(
		"["
			.. Content.title
			.. "] Studio: el progreso se guarda solo en memoria. Publicá el lugar para usar DataStore."
	)
	store = memoryStore()
else
	store = DataStoreService:GetDataStore(Content.id .. "_v" .. Content.schema)
	local okScore, ordered = pcall(function()
		return DataStoreService:GetOrderedDataStore(Content.id .. "_motes_v" .. Content.schema)
	end)
	scoreStore = okScore and ordered or nil
end

local persistence = Persistence.new({
	store = store,
	jobId = game.JobId ~= "" and game.JobId or "studio",
	now = os.time,
	wait = task.wait,
})

-- ───────────────────────────────────────────────────────────── servidor de juego
local layout = Layout.build(Content, Content.seed)
local worldRef
local gameRef

local function characterPosition(player)
	local character = player.Character
	local root = character and character:FindFirstChild("HumanoidRootPart")
	if not root then
		return nil
	end
	return { x = root.Position.X, y = root.Position.Y, z = root.Position.Z }
end

local rng = Random.new()
gameRef = Game.new({
	content = Content,
	layout = layout,
	persistence = persistence,
	now = os.time,
	rng = function()
		return rng:NextNumber()
	end,
	push = function(player, kind, data)
		stateRemote:FireClient(player, kind, data)
	end,
	notify = function(player, kind, data)
		notifyRemote:FireClient(player, kind, data)
	end,
	loadout = function(player, text)
		player:SetAttribute("Loadout", text)
	end,
	position = characterPosition,
	spawn = task.spawn,
	onMote = function(id, available)
		if worldRef then
			worldRef.setMote(id, available)
		end
	end,
	applyStats = function(player, speed, _magnet)
		local character = player.Character
		local humanoid = character and character:FindFirstChildOfClass("Humanoid")
		if humanoid then
			humanoid.WalkSpeed = speed
		end
		player:SetAttribute("WalkSpeed", speed)
	end,
	isPresent = function(player)
		return player.Parent == Players
	end,
})

local function run(player, action, args)
	return gameRef:handle(player, action, args)
end

Look.apply(Lighting, Theme)
worldRef = World.build(Content, layout, Theme, strings, {
	sell = function(player)
		run(player, "sell", {})
	end,
	zone = function(player, zoneId)
		run(player, "zone", { id = zoneId })
	end,
	egg = function(player, eggId)
		notifyRemote:FireClient(player, "open", { panel = "hatchery", egg = eggId })
	end,
}, Workspace)

actionRemote.OnServerInvoke = function(player, action, args)
	local ok, result = pcall(run, player, action, args)
	if ok then
		return result
	end
	warn("[Action] error: " .. tostring(result))
	return { ok = false, err = "server_error" }
end

-- ───────────────────────────────────────────────────────────── jugadores
local function onJoin(player)
	local ok, why
	for attempt = 1, 4 do
		ok, why = gameRef:join(player)
		if ok or why ~= "locked" or player.Parent ~= Players then
			break
		end
		task.wait(3 * attempt) -- el servidor anterior todavía suelta el perfil
	end
	if not ok and player.Parent == Players then
		player:Kick(strings.kickLoad)
	end
end

local function onCharacter(player)
	gameRef:_applyStats(player)
end

local function setup(player)
	local stats = Instance.new("Folder")
	stats.Name = "leaderstats"
	local motes = Instance.new("IntValue")
	motes.Name = strings.leaderboardName
	motes.Parent = stats
	stats.Parent = player
	player.CharacterAdded:Connect(function()
		onCharacter(player)
	end)
	onJoin(player)
end

Players.PlayerAdded:Connect(setup)

Players.PlayerRemoving:Connect(function(player)
	gameRef:leave(player)
end)

game:BindToClose(function()
	gameRef:saveAll(true)
end)

for _, player in Players:GetPlayers() do
	task.spawn(setup, player)
end

-- ───────────────────────────────────────────────────────────── relojes periódicos
task.spawn(function()
	while true do
		task.wait(0.25)
		gameRef:collectTick(os.time())
	end
end)

task.spawn(function()
	while true do
		task.wait(1)
		gameRef:secondTick(os.time())
		for player, session in gameRef.sessions do
			local stats = player:FindFirstChild("leaderstats")
			local value = stats and stats:FindFirstChild(strings.leaderboardName)
			if value then
				value.Value = math.floor(session.profile.stats.motes)
			end
		end
	end
end)

-- tabla de líderes: cada minuto se publican las motas totales y se lee el Top 10
if scoreStore then
	local names = {}
	local function nameOf(userId)
		if names[userId] then
			return names[userId]
		end
		local ok, name = pcall(Players.GetNameFromUserIdAsync, Players, userId)
		names[userId] = ok and name or ("#" .. tostring(userId))
		return names[userId]
	end
	task.spawn(function()
		while true do
			task.wait(60)
			for _, session in gameRef.sessions do
				pcall(
					scoreStore.SetAsync,
					scoreStore,
					tostring(session.userId),
					math.floor(session.profile.stats.motes)
				)
			end
			local ok, pages = pcall(scoreStore.GetSortedAsync, scoreStore, false, 10)
			if ok then
				local rows = {}
				for rank, entry in pages:GetCurrentPage() do
					table.insert(rows, { rank = rank, name = nameOf(tonumber(entry.key) or 0), value = entry.value })
				end
				notifyRemote:FireAllClients("board", rows)
			end
		end
	end)
end
