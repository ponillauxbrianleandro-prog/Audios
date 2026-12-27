--!nonstrict
-- Interfaz del jugador: monedas, bolsa, evento, baliza, botones de ventanas y avisos. Todo lo que muestra viene del servidor.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local player = Players.LocalPlayer
local Shared = ReplicatedStorage:WaitForChild("Shared")
local Content = require(Shared.Content)
local Theme = require(Shared.Theme)
local Strings = require(Shared.Strings)
local Format = require(Shared.Format)
local UI = require(script.Parent.UI)
local Panels = require(script.Parent.Panels)
local Hatch = require(script.Parent.Hatch)

-- Los nombres de zonas, mejoras y compañeros vienen en el idioma del juego (Content.lang): la interfaz usa el mismo para no mezclar idiomas.
local strings = Strings[Content.lang] or Strings.es

local remotes = ReplicatedStorage:WaitForChild("Remotes")
local actionRemote = remotes:WaitForChild("Action")
local stateEvent = remotes:WaitForChild("State")
local notifyEvent = remotes:WaitForChild("Notify")

local gui = UI.make("ScreenGui", {
	Name = "GameUI",
	ResetOnSpawn = false,
	IgnoreGuiInset = true,
	ZIndexBehavior = Enum.ZIndexBehavior.Sibling,
	Parent = player:WaitForChild("PlayerGui"),
})
local root = UI.make("Frame", { Name = "Root", Size = UDim2.fromScale(1, 1), BackgroundTransparency = 1, Parent = gui })
local scale = UI.make("UIScale", { Parent = root })
local function fit()
	local camera = workspace.CurrentCamera
	local size = camera and camera.ViewportSize or Vector2.new(1280, 720)
	scale.Scale = math.clamp(math.min(size.X / 1280, size.Y / 720), 0.55, 1.35)
end
fit()
if workspace.CurrentCamera then
	workspace.CurrentCamera:GetPropertyChangedSignal("ViewportSize"):Connect(fit)
end

-- ───────────────────────────────────────────────────────────── estado
local snap = nil
local board = {}
local toasts = UI.make("Frame", {
	Name = "Toasts",
	AnchorPoint = Vector2.new(0.5, 0),
	Position = UDim2.new(0.5, 0, 0, 96),
	Size = UDim2.fromOffset(420, 300),
	BackgroundTransparency = 1,
	ZIndex = 60,
	Parent = root,
}, { UI.list(Enum.FillDirection.Vertical, 6, Enum.HorizontalAlignment.Center) })

local function toast(text, kind)
	local color = kind == "good" and Theme.ui.good or kind == "bad" and Theme.ui.bad or Theme.ui.accent2
	local frame = UI.make("Frame", {
		Size = UDim2.fromOffset(400, 44),
		BackgroundColor3 = UI.rgb(Theme.ui.panel),
		BackgroundTransparency = 0.05,
		ZIndex = 61,
		Parent = toasts,
	}, { UI.corner(12), UI.stroke(color, 2, 0.1) })
	UI.label(Theme, {
		Text = text,
		Size = UDim2.fromScale(1, 1),
		TextSize = 17,
		TextXAlignment = Enum.TextXAlignment.Center,
		TextColor3 = UI.rgb(Theme.ui.text),
		ZIndex = 62,
		Parent = frame,
	})
	task.delay(3.2, function()
		UI.tween(frame, 0.4, { BackgroundTransparency = 1 })
		task.wait(0.45)
		frame:Destroy()
	end)
end

local function invoke(action, args)
	local ok, reply = pcall(function()
		return actionRemote:InvokeServer(action, args)
	end)
	if ok and type(reply) == "table" then
		return reply
	end
	return { ok = false, err = "network" }
end

local hatch
local panels = Panels.new({
	theme = Theme,
	content = Content,
	strings = strings,
	snap = function()
		return snap
	end,
	invoke = invoke,
	toast = toast,
	hatch = function(results)
		task.spawn(hatch.play, results)
	end,
	board = function()
		return board
	end,
}, root)
hatch = Hatch.new({ theme = Theme, content = Content, strings = strings }, gui)

-- ───────────────────────────────────────────────────────────── barra superior: monedas, gemas, boletos
local function pill(name, icon, x, color)
	local frame = UI.make("Frame", {
		Name = name,
		Position = UDim2.fromOffset(x, 14),
		Size = UDim2.fromOffset(190, 46),
		BackgroundColor3 = UI.rgb(Theme.ui.panel),
		Parent = root,
	}, { UI.corner(23), UI.stroke(color, 2.5, 0.1), UI.gradient(Theme.ui.panel2, Theme.ui.bg, 90) })
	UI.label(Theme, {
		Text = icon,
		Size = UDim2.fromOffset(46, 46),
		TextSize = 26,
		TextXAlignment = Enum.TextXAlignment.Center,
		Parent = frame,
	})
	return UI.label(Theme, {
		Name = "Value",
		Text = "0",
		Position = UDim2.fromOffset(46, 0),
		Size = UDim2.new(1, -56, 1, 0),
		TextSize = 22,
		TextXAlignment = Enum.TextXAlignment.Right,
		Parent = frame,
	})
end
local coinsLabel = pill("Coins", "🪙", 16, Theme.ui.accent)
local gemsLabel = pill("Gems", "💎", 214, Theme.ui.accent2)
local ticketsLabel = pill("Tickets", "🎟", 412, Theme.ui.good)

-- ───────────────────────────────────────────────────────────── bolsa y pasivo (abajo, centro)
local bagFrame = UI.make("Frame", {
	Name = "Bag",
	AnchorPoint = Vector2.new(0.5, 1),
	Position = UDim2.new(0.5, 0, 1, -96),
	Size = UDim2.fromOffset(420, 58),
	BackgroundColor3 = UI.rgb(Theme.ui.panel),
	Parent = root,
}, { UI.corner(16), UI.stroke(Theme.ui.stroke, 2.5, 0.1) })
local bagBar = UI.bar(
	Theme,
	{ Position = UDim2.fromOffset(12, 30), Size = UDim2.new(1, -24, 0, 18), Parent = bagFrame },
	Theme.ui.accent
)
local bagText = UI.label(
	Theme,
	{ Text = "", Position = UDim2.fromOffset(14, 4), Size = UDim2.new(1, -28, 0, 24), TextSize = 16, Parent = bagFrame }
)

-- ───────────────────────────────────────────────────────────── evento y baliza (arriba, derecha)
local eventFrame = UI.make("Frame", {
	Name = "Event",
	AnchorPoint = Vector2.new(1, 0),
	Position = UDim2.new(1, -16, 0, 14),
	Size = UDim2.fromOffset(300, 74),
	BackgroundColor3 = UI.rgb(Theme.ui.panel),
	Parent = root,
}, { UI.corner(16), UI.stroke(Theme.ui.accent2, 2.5, 0.1) })
local eventText = UI.label(Theme, {
	Text = "",
	Position = UDim2.fromOffset(14, 4),
	Size = UDim2.new(1, -28, 0, 26),
	TextSize = 17,
	Parent = eventFrame,
})
local beaconBar = UI.bar(
	Theme,
	{ Position = UDim2.fromOffset(14, 38), Size = UDim2.new(1, -28, 0, 22), Parent = eventFrame },
	Theme.ui.accent2
)

-- ───────────────────────────────────────────────────────────── botones de ventanas (abajo)
local menu = UI.make("Frame", {
	Name = "Menu",
	AnchorPoint = Vector2.new(0.5, 1),
	Position = UDim2.new(0.5, 0, 1, -16),
	Size = UDim2.fromOffset(760, 64),
	BackgroundTransparency = 1,
	Parent = root,
}, { UI.list(Enum.FillDirection.Horizontal, 8, Enum.HorizontalAlignment.Center) })
local buttons = {
	{ "upgrades", "⬆", strings.panelUpgrades },
	{ "hatchery", "🥚", strings.panelHatchery },
	{ "wisps", "✨", strings.panelWisps },
	{ "quests", "📜", strings.panelQuests },
	{ "rebirth", "🌅", strings.panelRebirth },
	{ "codes", "🎁", strings.panelCodes },
	{ "board", "🏆", strings.panelBoard },
}
for i, b in buttons do
	local btn = UI.button(Theme, {
		Name = b[1],
		Text = b[2] .. "\n" .. b[3],
		TextSize = 13,
		Size = UDim2.fromOffset(100, 60),
		LayoutOrder = i,
		Parent = menu,
	}, function()
		if panels.current == b[1] then
			panels.close()
		else
			panels.open(b[1])
		end
	end, "secondary")
	btn.TextWrapped = true
end

-- ───────────────────────────────────────────────────────────── refresco
local function refresh()
	if not snap then
		return
	end
	coinsLabel.Text = Format.number(snap.coins)
	gemsLabel.Text = Format.number(snap.gems)
	ticketsLabel.Text = tostring(snap.tickets)
	local bag = snap.bag
	bagText.Text = string.format(strings.bag, bag.count, bag.capacity, Format.number(bag.value))
	bagBar.set(bag.count / math.max(1, bag.capacity), bag.count >= bag.capacity and strings.bagFull or "")
	local ev = snap.event
	if ev.active then
		eventText.Text = string.format(strings.eventActive, Format.duration(ev.endsIn), ev.valueMult)
	else
		eventText.Text = string.format(strings.eventNext, Format.duration(ev.startsIn))
	end
	local bc = snap.beacon
	local luckLeft = bc.buffUntil - snap.now
	if luckLeft > 0 then
		beaconBar.set(1, string.format(strings.beaconBuff, Format.duration(luckLeft)))
	else
		beaconBar.set(
			bc.progress / math.max(1, bc.goal),
			string.format(strings.beacon, Format.number(bc.progress), Format.number(bc.goal))
		)
	end
	panels.refresh(snap)
end

-- Las actualizaciones livianas ("tick") traen subtablas parciales (p. ej. rebirth = { earned }): se mezclan por dentro, no se reemplazan.
local function merge(dst, src)
	for k, v in src do
		if type(v) == "table" and type(dst[k]) == "table" then
			merge(dst[k], v)
		else
			dst[k] = v
		end
	end
end

stateEvent.OnClientEvent:Connect(function(kind, data)
	if kind == "full" then
		snap = data
	elseif snap then
		merge(snap, data)
	end
	refresh()
end)

notifyEvent.OnClientEvent:Connect(function(kind, data)
	if kind == "open" then
		panels.open(data.panel)
	elseif kind == "board" then
		board = data
		if panels.current == "board" then
			panels.refresh(snap)
		end
	elseif kind == "offline" then
		toast(string.format(strings.offline, Format.number(data.coins), Format.duration(data.seconds)), "good")
	elseif kind == "sold" then
		toast(string.format(strings.sold, Format.number(data.coins), data.motes), "good")
	elseif kind == "bag_full" then
		toast(strings.bagFullToast, "bad")
	elseif kind == "zone_locked" then
		toast(strings.zoneLockedToast, "bad")
	elseif kind == "event_start" then
		toast(strings.eventStart, "good")
	elseif kind == "event_end" then
		toast(strings.eventEnd, "info")
	elseif kind == "beacon" then
		toast(string.format(strings.beaconDone, Format.duration(data.seconds)), "good")
	elseif kind == "rebirth" then
		toast(string.format(strings.rebirthDone, data.count, data.gems), "good")
	end
end)

invoke("state", {})
