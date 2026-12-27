--!strict
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Economy = require(ReplicatedStorage.Shared.Economy)
local Config = require(ReplicatedStorage.Shared.Config)

local buyRemote = Instance.new("RemoteEvent")
buyRemote.Name = "Buy"
buyRemote.Parent = ReplicatedStorage

local states: { [Player]: Economy.State } = {}

local function publish(player: Player)
	local stats = player:FindFirstChild("leaderstats")
	local state = states[player]
	if not stats or not state then
		return
	end
	local coins = stats:FindFirstChild("Coins") :: IntValue?
	local level = stats:FindFirstChild("Level") :: IntValue?
	if coins then
		coins.Value = state.coins
	end
	if level then
		level.Value = state.level
	end
end

Players.PlayerAdded:Connect(function(player: Player)
	local stats = Instance.new("Folder")
	stats.Name = "leaderstats"
	local coins = Instance.new("IntValue")
	coins.Name = "Coins"
	coins.Parent = stats
	local level = Instance.new("IntValue")
	level.Name = "Level"
	level.Parent = stats
	stats.Parent = player
	states[player] = { coins = 0, level = 0 }
	publish(player)
end)

Players.PlayerRemoving:Connect(function(player: Player)
	states[player] = nil
end)

buyRemote.OnServerEvent:Connect(function(player: Player)
	local state = states[player]
	if not state then
		return
	end
	local newState, bought = Economy.buy(state, Config)
	if bought then
		states[player] = newState
		publish(player)
	end
end)

task.spawn(function()
	while true do
		task.wait(1)
		for player, state in states do
			state.coins += math.floor(Economy.incomePerSecond(Config, state.level))
			publish(player)
		end
	end
end)
