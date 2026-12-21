--!nonstrict
-- Vida del mundo (solo visual, en cada cliente): las motas flotan y giran; los compañeros equipados siguen a su dueño,
-- también los de los demás jugadores (el servidor publica la lista en el atributo «Loadout» del jugador).
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Content = require(Shared.Content)
local Util = require(Shared.Util)
local WispModel = require(Shared.WispModel)

local OFFSETS = {
	{ -3, 2.2, 3.2 },
	{ 3, 2.2, 3.2 },
	{ 0, 3.8, 5.2 },
	{ -5.2, 3.2, 5.4 },
	{ 5.2, 3.2, 5.4 },
	{ 0, 5.6, 7.4 },
}

-- ───────────────────────────────────────────────────────────── motas
local motes = {}
task.spawn(function()
	local world = workspace:WaitForChild("World")
	local folder = world:WaitForChild("Motes")
	for i, part in folder:GetChildren() do
		motes[part] = { base = part.CFrame, phase = i * 0.7 }
	end
end)

-- ───────────────────────────────────────────────────────────── seguidores
local container = Instance.new("Folder")
container.Name = "Followers"
container.Parent = workspace

local followers = {} -- [Player] = { signature, items = { { model, cf } } }

local function clear(player)
	local f = followers[player]
	if f then
		for _, item in f.items do
			item.model:Destroy()
		end
		followers[player] = nil
	end
end

local function rebuild(player)
	local text = player:GetAttribute("Loadout") or ""
	local f = followers[player]
	if f and f.signature == text then
		return
	end
	clear(player)
	local items = {}
	if text ~= "" then
		for _, entry in string.split(text, ",") do
			local kind, tier = string.match(entry, "^([%w_]+):(%d)$")
			local def = kind and Util.find(Content.wisps, "id", kind)
			if def and #items < #OFFSETS then
				table.insert(items, { model = WispModel.build(def, tonumber(tier), CFrame.new(), container), cf = nil })
			end
		end
	end
	followers[player] = { signature = text, items = items }
end

local function watch(player)
	player:GetAttributeChangedSignal("Loadout"):Connect(function()
		rebuild(player)
	end)
	rebuild(player)
end

for _, player in Players:GetPlayers() do
	watch(player)
end
Players.PlayerAdded:Connect(watch)
Players.PlayerRemoving:Connect(clear)

RunService.RenderStepped:Connect(function(dt)
	local t = os.clock()
	for part, m in motes do
		part.CFrame = m.base * CFrame.new(0, math.sin(t * 2 + m.phase) * 0.35, 0) * CFrame.Angles(0, t + m.phase, 0)
	end
	local k = 1 - math.exp(-9 * dt)
	for player, f in followers do
		local character = player.Character
		local root = character and character:FindFirstChild("HumanoidRootPart")
		if root then
			for i, item in f.items do
				local o = OFFSETS[i]
				local target = root.CFrame * CFrame.new(o[1], o[2] + math.sin(t * 2.2 + i) * 0.3, o[3])
				item.cf = item.cf and item.cf:Lerp(target, k) or target
				item.model:PivotTo(item.cf * CFrame.Angles(0, math.rad(180), 0))
			end
		end
	end
end)
