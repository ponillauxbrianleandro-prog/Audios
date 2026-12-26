--!nonstrict
-- Mini kit de interfaz: construye elementos con esquinas redondeadas, bordes y degradados a partir de la paleta del tema.
local TweenService = game:GetService("TweenService")

local UI = {}

local function rgb(c)
	return Color3.fromRGB(c[1], c[2], c[3])
end
UI.rgb = rgb

function UI.make(className, props, children)
	local inst = Instance.new(className)
	local parent
	for k, v in props or {} do
		if k == "Parent" then
			parent = v
		else
			inst[k] = v
		end
	end
	for _, child in children or {} do
		child.Parent = inst
	end
	inst.Parent = parent
	return inst
end

function UI.corner(radius)
	return UI.make("UICorner", { CornerRadius = UDim.new(0, radius) })
end

function UI.stroke(color, thickness, transparency)
	return UI.make("UIStroke", {
		Color = rgb(color),
		Thickness = thickness or 2,
		Transparency = transparency or 0,
		ApplyStrokeMode = Enum.ApplyStrokeMode.Border,
	})
end

function UI.gradient(a, b, rotation)
	return UI.make("UIGradient", { Color = ColorSequence.new(rgb(a), rgb(b)), Rotation = rotation or 90 })
end

function UI.padding(px)
	return UI.make("UIPadding", {
		PaddingTop = UDim.new(0, px),
		PaddingBottom = UDim.new(0, px),
		PaddingLeft = UDim.new(0, px),
		PaddingRight = UDim.new(0, px),
	})
end

function UI.list(direction, padding, align)
	return UI.make("UIListLayout", {
		FillDirection = direction or Enum.FillDirection.Vertical,
		Padding = UDim.new(0, padding or 6),
		SortOrder = Enum.SortOrder.LayoutOrder,
		HorizontalAlignment = align or Enum.HorizontalAlignment.Left,
	})
end

function UI.label(theme, props)
	local p = {
		BackgroundTransparency = 1,
		Font = Enum.Font.GothamBold,
		TextColor3 = rgb(theme.ui.text),
		TextSize = 18,
		TextXAlignment = Enum.TextXAlignment.Left,
	}
	for k, v in props do
		p[k] = v
	end
	return UI.make("TextLabel", p)
end

function UI.tween(inst, seconds, goal, style)
	local tween = TweenService:Create(
		inst,
		TweenInfo.new(seconds, style or Enum.EasingStyle.Quad, Enum.EasingDirection.Out),
		goal
	)
	tween:Play()
	return tween
end

-- Botón con color de acento, borde, degradado y retroalimentación al pasar/pulsar. `kind`: "primary" | "secondary" | "danger" | "ghost".
function UI.button(theme, props, onClick, kind)
	local base = kind == "secondary" and theme.ui.panel2
		or kind == "danger" and theme.ui.bad
		or kind == "ghost" and theme.ui.panel
		or theme.ui.accent
	local p = {
		AutoButtonColor = false,
		BackgroundColor3 = rgb(base),
		Font = Enum.Font.GothamBold,
		TextColor3 = rgb(theme.ui.text),
		TextSize = 18,
		Size = UDim2.fromOffset(120, 40),
	}
	for k, v in props do
		p[k] = v
	end
	local btn = UI.make(
		"TextButton",
		p,
		{ UI.corner(10), UI.stroke(theme.ui.stroke, 1.5, 0.35), UI.gradient({ 255, 255, 255 }, { 190, 190, 200 }, 90) }
	)
	btn.MouseEnter:Connect(function()
		UI.tween(
			btn,
			0.12,
			{ Size = UDim2.new(p.Size.X.Scale, p.Size.X.Offset + 4, p.Size.Y.Scale, p.Size.Y.Offset + 2) }
		)
	end)
	btn.MouseLeave:Connect(function()
		UI.tween(btn, 0.12, { Size = p.Size })
	end)
	btn.MouseButton1Click:Connect(function()
		UI.tween(
			btn,
			0.08,
			{ Size = UDim2.new(p.Size.X.Scale, p.Size.X.Offset - 4, p.Size.Y.Scale, p.Size.Y.Offset - 2) }
		)
		task.delay(0.09, function()
			UI.tween(btn, 0.12, { Size = p.Size })
		end)
		if onClick and btn:GetAttribute("Enabled") ~= false then
			onClick()
		end
	end)
	return btn
end

-- Activa o desactiva un botón (se ve apagado y no responde).
function UI.setEnabled(_theme, btn, enabled)
	btn:SetAttribute("Enabled", enabled)
	btn.BackgroundTransparency = enabled and 0 or 0.55
	btn.TextTransparency = enabled and 0 or 0.45
end

-- Ventana modal con título y cierre. Devuelve { frame, body, show(), hide() }.
function UI.window(theme, parent, title, size)
	local frame = UI.make("Frame", {
		Name = "Window_" .. title,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = size or UDim2.fromOffset(620, 460),
		BackgroundColor3 = rgb(theme.ui.panel),
		Visible = false,
		ZIndex = 20,
		Parent = parent,
	}, { UI.corner(18), UI.stroke(theme.ui.stroke, 2.5, 0.1), UI.gradient(theme.ui.panel, theme.ui.bg, 90) })
	local head = UI.make(
		"Frame",
		{ Name = "Head", Size = UDim2.new(1, 0, 0, 52), BackgroundTransparency = 1, ZIndex = 21, Parent = frame }
	)
	UI.label(theme, {
		Text = title,
		Size = UDim2.new(1, -70, 1, 0),
		Position = UDim2.fromOffset(20, 0),
		TextSize = 26,
		ZIndex = 22,
		Parent = head,
	})
	local win = { frame = frame }
	local close = UI.button(theme, {
		Text = "✕",
		Size = UDim2.fromOffset(40, 40),
		Position = UDim2.new(1, -48, 0, 6),
		TextSize = 20,
		ZIndex = 22,
		Parent = head,
	}, function()
		win.hide()
	end, "danger")
	close.Name = "Close"
	win.body = UI.make("ScrollingFrame", {
		Name = "Body",
		Position = UDim2.fromOffset(14, 58),
		Size = UDim2.new(1, -28, 1, -72),
		BackgroundTransparency = 1,
		BorderSizePixel = 0,
		ScrollBarThickness = 6,
		AutomaticCanvasSize = Enum.AutomaticSize.Y,
		CanvasSize = UDim2.new(),
		ZIndex = 21,
		Parent = frame,
	}, { UI.list(Enum.FillDirection.Vertical, 8) })
	function win.show()
		frame.Visible = true
		frame.Size = UDim2.new(
			(size or UDim2.fromOffset(620, 460)).X.Scale,
			(size or UDim2.fromOffset(620, 460)).X.Offset - 40,
			(size or UDim2.fromOffset(620, 460)).Y.Scale,
			(size or UDim2.fromOffset(620, 460)).Y.Offset - 30
		)
		UI.tween(frame, 0.18, { Size = size or UDim2.fromOffset(620, 460) }, Enum.EasingStyle.Back)
	end
	function win.hide()
		frame.Visible = false
	end
	return win
end

function UI.clear(container)
	for _, child in container:GetChildren() do
		if
			child.ClassName ~= "UIListLayout"
			and child.ClassName ~= "UIGridLayout"
			and child.ClassName ~= "UIPadding"
		then
			child:Destroy()
		end
	end
end

-- Barra de progreso: devuelve { frame, set(fracción, texto) }.
function UI.bar(theme, props, color)
	local frame = UI.make(
		"Frame",
		{ BackgroundColor3 = rgb(theme.ui.bg), Size = UDim2.new(1, 0, 0, 22) },
		{ UI.corner(11), UI.stroke(theme.ui.stroke, 1.5, 0.4) }
	)
	for k, v in props or {} do
		frame[k] = v
	end
	local fill = UI.make("Frame", {
		Name = "Fill",
		Size = UDim2.fromScale(0, 1),
		BackgroundColor3 = rgb(color or theme.ui.accent),
		ZIndex = frame.ZIndex + 1,
		Parent = frame,
	}, { UI.corner(11), UI.gradient({ 255, 255, 255 }, { 170, 170, 180 }, 90) })
	local text = UI.label(theme, {
		Name = "Text",
		Size = UDim2.fromScale(1, 1),
		TextXAlignment = Enum.TextXAlignment.Center,
		TextSize = 14,
		ZIndex = frame.ZIndex + 2,
		Parent = frame,
	})
	local bar = { frame = frame }
	function bar.set(fraction, label)
		UI.tween(fill, 0.2, { Size = UDim2.fromScale(math.clamp(fraction, 0, 1), 1) })
		text.Text = label or ""
	end
	return bar
end

return UI
