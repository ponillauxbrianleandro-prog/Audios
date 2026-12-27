--!nonstrict
-- Animación de eclosión: el huevo tiembla, destella y muestra los compañeros obtenidos con el color de su rareza.
local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")
local Util = require(Shared.Util)
local Format = require(Shared.Format)
local UI = require(script.Parent.UI)
local Panels = require(script.Parent.Panels)

local Hatch = {}

function Hatch.new(ctx, gui)
	local c, s, t = ctx.content, ctx.strings, ctx.theme
	local busy = false
	local self = {}

	local function revealCard(parent, result, size, position)
		local def = Util.find(c.wisps, "id", result.kind)
		local rarity = Util.find(c.rarities, "id", def.rarity)
		local cell = UI.make(
			"Frame",
			{ Size = size, Position = position, BackgroundColor3 = UI.rgb(t.ui.panel), ZIndex = 52, Parent = parent },
			{ UI.corner(16), UI.stroke(rarity.color, 3, 0), UI.gradient(t.ui.panel2, t.ui.bg, 90) }
		)
		local view = Panels.preview(ctx, def, 1, UDim2.new(1, 0, 0.6, 0))
		view.ZIndex = 53
		view.Parent = cell
		UI.label(t, {
			Text = def.name,
			Position = UDim2.fromScale(0, 0.6),
			Size = UDim2.fromScale(1, 0.14),
			TextScaled = true,
			TextXAlignment = Enum.TextXAlignment.Center,
			ZIndex = 53,
			Parent = cell,
		})
		UI.label(t, {
			Text = rarity.name .. (result.guaranteed and "  ★" or ""),
			Position = UDim2.fromScale(0, 0.75),
			Size = UDim2.fromScale(1, 0.1),
			TextScaled = true,
			TextXAlignment = Enum.TextXAlignment.Center,
			TextColor3 = UI.rgb(rarity.color),
			ZIndex = 53,
			Parent = cell,
		})
		UI.label(t, {
			Text = "x" .. Format.number(def.mult),
			Position = UDim2.fromScale(0, 0.86),
			Size = UDim2.fromScale(1, 0.1),
			TextScaled = true,
			TextXAlignment = Enum.TextXAlignment.Center,
			Font = Enum.Font.Gotham,
			TextColor3 = UI.rgb(t.ui.sub),
			ZIndex = 53,
			Parent = cell,
		})
		cell.Size = UDim2.new(size.X.Scale * 0.2, size.X.Offset * 0.2, size.Y.Scale * 0.2, size.Y.Offset * 0.2)
		UI.tween(cell, 0.3, { Size = size }, Enum.EasingStyle.Back)
		return cell
	end

	function self.play(results)
		if busy or #results == 0 then
			return
		end
		busy = true
		local skipped = false
		local overlay = UI.make("TextButton", {
			Name = "HatchOverlay",
			Text = "",
			AutoButtonColor = false,
			Size = UDim2.fromScale(1, 1),
			BackgroundColor3 = Color3.fromRGB(10, 8, 20),
			BackgroundTransparency = 0.25,
			ZIndex = 50,
			Parent = gui,
		})
		overlay.MouseButton1Click:Connect(function()
			skipped = true
		end)
		local best = 1
		for _, r in results do
			local idx = Util.indexOf(c.rarities, "id", r.rarity)
			if idx > best then
				best = idx
			end
		end
		local color = c.rarities[best].color
		local egg = UI.make("Frame", {
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = UDim2.fromScale(0.5, 0.5),
			Size = UDim2.fromOffset(150, 190),
			BackgroundColor3 = UI.rgb(color),
			ZIndex = 51,
			Parent = overlay,
		}, { UI.corner(80), UI.stroke({ 255, 255, 255 }, 4, 0.3), UI.gradient({ 255, 255, 255 }, color, 90) })
		for i = 1, 9 do
			if skipped then
				break
			end
			UI.tween(egg, 0.07, { Rotation = (i % 2 == 0 and 1 or -1) * (6 + i * 1.6) })
			task.wait(0.085)
		end
		UI.tween(egg, 0.12, { Rotation = 0, Size = UDim2.fromOffset(190, 230), BackgroundTransparency = 1 })
		local flash = UI.make("Frame", {
			Size = UDim2.fromScale(1, 1),
			BackgroundColor3 = Color3.fromRGB(255, 255, 255),
			BackgroundTransparency = 0.1,
			ZIndex = 55,
			Parent = overlay,
		})
		UI.tween(flash, 0.45, { BackgroundTransparency = 1 })
		egg:Destroy()
		if #results == 1 then
			revealCard(overlay, results[1], UDim2.fromOffset(250, 330), UDim2.new(0.5, -125, 0.5, -165))
		else
			local per = 5
			for i, r in results do
				local col, row = (i - 1) % per, (i - 1) // per
				revealCard(
					overlay,
					r,
					UDim2.fromOffset(150, 200),
					UDim2.new(0.5, -(per * 160) / 2 + col * 160, 0.5, -210 + row * 210)
				)
				task.wait(0.06)
			end
		end
		UI.label(t, {
			Text = s.tapToContinue,
			Position = UDim2.new(0, 0, 1, -60),
			Size = UDim2.new(1, 0, 0, 40),
			TextXAlignment = Enum.TextXAlignment.Center,
			TextSize = 20,
			TextColor3 = UI.rgb(t.ui.sub),
			ZIndex = 56,
			Parent = overlay,
		})
		local waited = 0
		skipped = false
		while not skipped and waited < 6 do
			task.wait(0.1)
			waited += 0.1
		end
		overlay:Destroy()
		busy = false
	end

	return self
end

return Hatch
