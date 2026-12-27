--!nonstrict
-- Ventanas del juego: mejoras, huevos, compañeros, misiones, renacer/zonas, códigos y tabla de líderes.
-- ctx: theme, content, strings, format, snap() → último estado, invoke(action, args) → respuesta, toast(texto, tipo), hatch(resultados)
local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")
local Util = require(Shared.Util)
local Format = require(Shared.Format)
local WispModel = require(Shared.WispModel)
local UI = require(script.Parent.UI)

local Panels = {}

local function rarityColor(content, id)
	local r = Util.find(content.rarities, "id", id)
	return r and r.color or { 255, 255, 255 }
end

local function preview(_ctx, def, tier, size)
	local vp = UI.make("ViewportFrame", { Size = size, BackgroundTransparency = 1, ZIndex = 23 })
	local world = Instance.new("WorldModel")
	world.Parent = vp
	WispModel.build(def, tier, CFrame.new(0, 0, 0), world)
	local cam = Instance.new("Camera")
	cam.FieldOfView = 38
	cam.CFrame = CFrame.lookAt(Vector3.new(0.8, 0.6, 4.6), Vector3.new(0, 0.1, 0))
	cam.Parent = vp
	vp.CurrentCamera = cam
	return vp
end
Panels.preview = preview

local function card(ctx, parent, height, accent)
	local t = ctx.theme
	return UI.make(
		"Frame",
		{ Size = UDim2.new(1, -8, 0, height), BackgroundColor3 = UI.rgb(t.ui.panel2), ZIndex = 22, Parent = parent },
		{ UI.corner(12), UI.stroke(accent or t.ui.stroke, 1.5, 0.3) }
	)
end

local function say(ctx, reply, okText)
	if reply and reply.ok then
		if okText then
			ctx.toast(okText, "good")
		end
	else
		local code = reply and reply.err or "network"
		ctx.toast(ctx.strings.err[code] or ctx.strings.err.generic, "bad")
	end
end

-- ───────────────────────────────────────────────────────────── mejoras
local function buildUpgrades(ctx, win)
	local c, s, t = ctx.content, ctx.strings, ctx.theme
	return function(snap)
		UI.clear(win.body)
		for i, def in c.upgrades do
			local info = snap.upgrades[def.id]
			local row = card(ctx, win.body, 74)
			row.LayoutOrder = i
			UI.label(t, {
				Text = def.name,
				Position = UDim2.fromOffset(16, 8),
				Size = UDim2.new(0.55, 0, 0, 26),
				TextSize = 22,
				ZIndex = 23,
				Parent = row,
			})
			UI.label(t, {
				Text = def.desc,
				Position = UDim2.fromOffset(16, 36),
				Size = UDim2.new(0.6, 0, 0, 28),
				TextSize = 14,
				TextColor3 = UI.rgb(t.ui.sub),
				Font = Enum.Font.Gotham,
				ZIndex = 23,
				Parent = row,
			})
			UI.label(t, {
				Text = string.format(s.level, info.level, info.max),
				Position = UDim2.new(0.6, 0, 0, 8),
				Size = UDim2.fromOffset(110, 24),
				TextSize = 16,
				TextXAlignment = Enum.TextXAlignment.Center,
				ZIndex = 23,
				Parent = row,
			})
			local cost = info.cost
			local btn = UI.button(t, {
				Text = cost and ("🪙 " .. Format.number(cost)) or s.maxed,
				Size = UDim2.fromOffset(130, 42),
				Position = UDim2.new(1, -146, 0.5, -21),
				ZIndex = 23,
				Parent = row,
			}, function()
				say(ctx, ctx.invoke("buy", { id = def.id }), nil)
			end)
			UI.setEnabled(t, btn, cost ~= nil and snap.coins >= cost)
		end
	end
end

-- ───────────────────────────────────────────────────────────── huevos
local function buildHatchery(ctx, win)
	local c, s, t = ctx.content, ctx.strings, ctx.theme
	return function(snap)
		UI.clear(win.body)
		for i, egg in c.eggs do
			local zone = snap.zones[egg.zone]
			local accent = ctx.theme.zones[egg.zone].accent
			local row = card(ctx, win.body, 244, accent)
			row.LayoutOrder = i
			UI.label(t, {
				Text = egg.name,
				Position = UDim2.fromOffset(16, 8),
				Size = UDim2.new(0.6, 0, 0, 30),
				TextSize = 24,
				TextColor3 = UI.rgb(accent),
				ZIndex = 23,
				Parent = row,
			})
			local total = 0
			for _, e in egg.pool do
				total += e.weight
			end
			local lines = {}
			for _, e in egg.pool do
				local def = Util.find(c.wisps, "id", e.wisp)
				table.insert(
					lines,
					string.format("%s  %s%%", def.name, tostring(math.floor(e.weight / total * 1000 + 0.5) / 10))
				)
			end
			UI.label(t, {
				Text = table.concat(lines, "\n"),
				Position = UDim2.fromOffset(16, 40),
				Size = UDim2.new(0.55, 0, 0, 132),
				TextSize = 13,
				Font = Enum.Font.Gotham,
				TextYAlignment = Enum.TextYAlignment.Top,
				TextColor3 = UI.rgb(t.ui.sub),
				ZIndex = 23,
				Parent = row,
			})
			local pity = snap.pity[egg.id] or 0
			local bar = UI.bar(
				t,
				{ Position = UDim2.new(0, 16, 1, -62), Size = UDim2.new(0.5, 0, 0, 20), ZIndex = 23, Parent = row },
				accent
			)
			bar.set(pity / egg.pityAt, string.format(s.pity, pity, egg.pityAt))
			local paysGems = egg.cost.gems ~= nil
			for k, n in { 1, 3, 10 } do
				local cost = (paysGems and egg.cost.gems or egg.cost.coins or 0) * n
				local btn = UI.button(t, {
					Text = string.format("x%d  %s %s", n, paysGems and "💎" or "🪙", Format.number(cost)),
					Size = UDim2.fromOffset(160, 40),
					Position = UDim2.new(1, -176, 0, 8 + (k - 1) * 48),
					ZIndex = 23,
					Parent = row,
				}, function()
					local reply = ctx.invoke("hatch", { egg = egg.id, count = n })
					if reply and reply.ok then
						ctx.hatch(reply.results)
					else
						say(ctx, reply, nil)
					end
				end)
				local free = not paysGems and n == 1 and snap.tickets > 0 and egg.zone == c.zones[1].id
				local funds = paysGems and snap.gems or snap.coins
				UI.setEnabled(t, btn, zone and zone.owned and (free or funds >= cost))
			end
			if not (zone and zone.owned) then
				UI.label(t, {
					Text = "🔒 " .. s.zoneLocked,
					Position = UDim2.new(0, 16, 1, -34),
					Size = UDim2.new(0.6, 0, 0, 24),
					TextSize = 15,
					TextColor3 = UI.rgb(t.ui.bad),
					ZIndex = 23,
					Parent = row,
				})
			elseif not paysGems and snap.tickets > 0 and egg.zone == c.zones[1].id then
				UI.label(t, {
					Text = "🎟 " .. string.format(s.tickets, snap.tickets),
					Position = UDim2.new(0, 16, 1, -34),
					Size = UDim2.new(0.6, 0, 0, 24),
					TextSize = 15,
					TextColor3 = UI.rgb(t.ui.good),
					ZIndex = 23,
					Parent = row,
				})
			end
		end
	end
end

-- ───────────────────────────────────────────────────────────── compañeros
local function buildWisps(ctx, win)
	local c, s, t = ctx.content, ctx.strings, ctx.theme
	local lastSig
	return function(snap)
		local sig = {}
		for id, w in snap.wisps do
			table.insert(sig, id .. w.kind .. w.tier .. (w.equipped and "e" or "u"))
		end
		table.sort(sig)
		local signature = table.concat(sig, "|") .. "#" .. snap.slots
		if signature == lastSig then
			return
		end
		lastSig = signature
		UI.clear(win.body)
		local head = card(ctx, win.body, 64)
		head.LayoutOrder = 0
		UI.label(t, {
			Text = string.format(s.equipped, #snap.equipped, snap.slots)
				.. "   ·   "
				.. string.format(s.multiplier, snap.mult.wisps),
			Position = UDim2.fromOffset(16, 0),
			Size = UDim2.new(0.5, 0, 1, 0),
			TextSize = 18,
			ZIndex = 23,
			Parent = head,
		})
		UI.button(t, {
			Text = s.autoEquip,
			Size = UDim2.fromOffset(120, 40),
			Position = UDim2.new(1, -270, 0.5, -20),
			ZIndex = 23,
			Parent = head,
		}, function()
			say(ctx, ctx.invoke("autoequip", {}), nil)
		end, "secondary")
		UI.button(t, {
			Text = s.fuseAll,
			Size = UDim2.fromOffset(130, 40),
			Position = UDim2.new(1, -140, 0.5, -20),
			ZIndex = 23,
			Parent = head,
		}, function()
			local did = 0
			-- Por nivel (los de nivel 1 que se fusionan pueden dar copias de nivel 2 para la pasada siguiente); solo pide fusiones que sí se pueden hacer,
			-- y si el servidor frena por frecuencia espera un poco y sigue.
			for tier = 1, c.fusion.maxTier - 1 do
				local current = ctx.snap()
				local counts = {}
				for _, w in current.wisps do
					if w.tier == tier then
						counts[w.kind] = (counts[w.kind] or 0) + 1
					end
				end
				for kind, n in counts do
					local pending = n // c.fusion.need
					while pending > 0 do
						local reply = ctx.invoke("fuse", { kind = kind, tier = tier })
						if reply.ok then
							did += 1
							pending -= 1
						elseif reply.err == "rate_limited" then
							task.wait(0.15)
						else
							break
						end
					end
				end
			end
			ctx.toast(did > 0 and string.format(s.fused, did) or s.nothingToFuse, did > 0 and "good" or "bad")
		end)
		-- agrupar por especie y nivel
		local groups, order = {}, {}
		for id, w in snap.wisps do
			local key = w.kind .. ":" .. w.tier
			local g = groups[key]
			if not g then
				g = { kind = w.kind, tier = w.tier, ids = {}, equipped = {} }
				groups[key] = g
				table.insert(order, g)
			end
			table.insert(w.equipped and g.equipped or g.ids, id)
		end
		table.sort(order, function(a, b)
			local da, db = Util.find(c.wisps, "id", a.kind), Util.find(c.wisps, "id", b.kind)
			local ma, mb = da.mult * c.fusion.tierMult[a.tier], db.mult * c.fusion.tierMult[b.tier]
			if ma ~= mb then
				return ma > mb
			end
			return a.kind < b.kind
		end)
		local grid = UI.make("Frame", {
			Name = "Grid",
			Size = UDim2.new(1, -8, 0, 0),
			AutomaticSize = Enum.AutomaticSize.Y,
			BackgroundTransparency = 1,
			LayoutOrder = 1,
			ZIndex = 22,
			Parent = win.body,
		}, {
			UI.make("UIGridLayout", {
				CellSize = UDim2.fromOffset(176, 214),
				CellPadding = UDim2.fromOffset(10, 10),
				SortOrder = Enum.SortOrder.LayoutOrder,
			}),
		})
		for i, g in order do
			local def = Util.find(c.wisps, "id", g.kind)
			local col = rarityColor(c, def.rarity)
			local cell = UI.make(
				"Frame",
				{ LayoutOrder = i, BackgroundColor3 = UI.rgb(t.ui.panel2), ZIndex = 22, Parent = grid },
				{ UI.corner(12), UI.stroke(col, 2, 0.1) }
			)
			preview(ctx, def, g.tier, UDim2.new(1, 0, 0, 100)).Parent = cell
			UI.label(t, {
				Text = def.name,
				Position = UDim2.fromOffset(8, 100),
				Size = UDim2.new(1, -16, 0, 22),
				TextSize = 16,
				TextXAlignment = Enum.TextXAlignment.Center,
				ZIndex = 23,
				Parent = cell,
			})
			UI.label(t, {
				Text = string.rep("★", g.tier) .. "  ×" .. (#g.ids + #g.equipped),
				Position = UDim2.fromOffset(8, 122),
				Size = UDim2.new(1, -16, 0, 18),
				TextSize = 14,
				TextXAlignment = Enum.TextXAlignment.Center,
				TextColor3 = UI.rgb(col),
				ZIndex = 23,
				Parent = cell,
			})
			UI.label(t, {
				Text = string.format(
					"x%s  ·  🪙 %s/s",
					Format.number(def.mult * c.fusion.tierMult[g.tier]),
					Format.number(def.passive * c.fusion.tierMult[g.tier])
				),
				Position = UDim2.fromOffset(8, 140),
				Size = UDim2.new(1, -16, 0, 18),
				TextSize = 12,
				Font = Enum.Font.Gotham,
				TextXAlignment = Enum.TextXAlignment.Center,
				TextColor3 = UI.rgb(t.ui.sub),
				ZIndex = 23,
				Parent = cell,
			})
			local isOn = #g.equipped > 0
			UI.button(t, {
				Text = isOn and s.unequip or s.equip,
				Size = UDim2.new(1, -16, 0, 34),
				Position = UDim2.new(0, 8, 1, -42),
				TextSize = 15,
				ZIndex = 23,
				Parent = cell,
			}, function()
				if isOn then
					say(ctx, ctx.invoke("unequip", { id = g.equipped[1] }), nil)
				else
					say(ctx, ctx.invoke("equip", { id = g.ids[1] }), nil)
				end
			end, isOn and "secondary" or "primary")
		end
	end
end

-- ───────────────────────────────────────────────────────────── misiones y premio diario
local function buildQuests(ctx, win)
	local c, s, t = ctx.content, ctx.strings, ctx.theme
	return function(snap)
		UI.clear(win.body)
		local d = snap.daily
		local head = card(ctx, win.body, 150, t.ui.accent2)
		head.LayoutOrder = 0
		UI.label(t, {
			Text = s.dailyTitle,
			Position = UDim2.fromOffset(16, 8),
			Size = UDim2.new(0.6, 0, 0, 28),
			TextSize = 22,
			ZIndex = 23,
			Parent = head,
		})
		for i, r in c.daily.rewards do
			local doneUpTo = d.available and (d.next - 1) or d.next
			local isNext = d.available and i == d.next
			local chip = UI.make("Frame", {
				Position = UDim2.new(0, 16 + (i - 1) * 74, 0, 44),
				Size = UDim2.fromOffset(66, 54),
				BackgroundColor3 = UI.rgb(isNext and t.ui.accent or (i <= doneUpTo and t.ui.good or t.ui.bg)),
				ZIndex = 23,
				Parent = head,
			}, { UI.corner(10), UI.stroke(t.ui.stroke, 1.5, 0.4) })
			UI.label(t, {
				Text = tostring(i),
				Size = UDim2.new(1, 0, 0, 20),
				TextSize = 14,
				TextXAlignment = Enum.TextXAlignment.Center,
				ZIndex = 24,
				Parent = chip,
			})
			local text = r.coins and ("🪙" .. Format.number(r.coins))
				or r.gems and ("💎" .. r.gems)
				or "🎟" .. tostring(r.tickets)
			UI.label(t, {
				Text = text,
				Position = UDim2.fromOffset(0, 24),
				Size = UDim2.new(1, 0, 0, 26),
				TextSize = 14,
				TextXAlignment = Enum.TextXAlignment.Center,
				ZIndex = 24,
				Parent = chip,
			})
		end
		local claim = UI.button(t, {
			Text = d.available and s.claim or Format.duration(d.secondsLeft),
			Size = UDim2.fromOffset(200, 38),
			Position = UDim2.fromOffset(16, 104),
			ZIndex = 23,
			Parent = head,
		}, function()
			local reply = ctx.invoke("daily", {})
			say(ctx, reply, reply.ok and s.dailyClaimed or nil)
		end)
		UI.setEnabled(t, claim, d.available)
		for i, q in snap.quests do
			local row = card(ctx, win.body, 82)
			row.LayoutOrder = i
			UI.label(t, {
				Text = string.format(s.quest[q.kind], Format.number(q.target)),
				Position = UDim2.fromOffset(16, 6),
				Size = UDim2.new(0.62, 0, 0, 26),
				TextSize = 18,
				ZIndex = 23,
				Parent = row,
			})
			local bar = UI.bar(
				t,
				{ Position = UDim2.new(0, 16, 0, 44), Size = UDim2.new(0.6, 0, 0, 22), ZIndex = 23, Parent = row }
			)
			bar.set(q.progress / q.target, Format.number(q.progress) .. " / " .. Format.number(q.target))
			local reward = q.reward.coins and ("🪙 " .. Format.number(q.reward.coins))
				or q.reward.gems and ("💎 " .. q.reward.gems)
				or ("🎟 " .. tostring(q.reward.tickets or 1))
			local btn = UI.button(t, {
				Text = q.claimed and "✔" or reward,
				Size = UDim2.fromOffset(130, 42),
				Position = UDim2.new(1, -146, 0.5, -21),
				ZIndex = 23,
				Parent = row,
			}, function()
				say(ctx, ctx.invoke("quest", { index = i }), s.questClaimed)
			end)
			UI.setEnabled(t, btn, not q.claimed and q.progress >= q.target)
		end
	end
end

-- ───────────────────────────────────────────────────────────── amanecer y zonas
local function buildRebirth(ctx, win)
	local c, s, t = ctx.content, ctx.strings, ctx.theme
	return function(snap)
		UI.clear(win.body)
		local rb = snap.rebirth
		local head = card(ctx, win.body, 196, t.ui.accent)
		head.LayoutOrder = 0
		UI.label(t, {
			Text = string.format(s.rebirthTitle, rb.count),
			Position = UDim2.fromOffset(16, 8),
			Size = UDim2.new(1, -32, 0, 30),
			TextSize = 24,
			ZIndex = 23,
			Parent = head,
		})
		UI.label(t, {
			Text = s.rebirthInfo,
			Position = UDim2.fromOffset(16, 40),
			Size = UDim2.new(1, -32, 0, 40),
			TextSize = 14,
			Font = Enum.Font.Gotham,
			TextWrapped = true,
			TextYAlignment = Enum.TextYAlignment.Top,
			TextColor3 = UI.rgb(t.ui.sub),
			ZIndex = 23,
			Parent = head,
		})
		UI.label(t, {
			Text = string.format(s.rebirthMult, rb.mult, 1 + c.rebirth.multPer * (rb.count + 1)),
			Position = UDim2.fromOffset(16, 84),
			Size = UDim2.new(1, -32, 0, 24),
			TextSize = 18,
			TextColor3 = UI.rgb(t.ui.good),
			ZIndex = 23,
			Parent = head,
		})
		local bar = UI.bar(
			t,
			{ Position = UDim2.new(0, 16, 0, 116), Size = UDim2.new(1, -32, 0, 24), ZIndex = 23, Parent = head },
			t.ui.accent
		)
		bar.set(rb.earned / rb.need, Format.number(rb.earned) .. " / " .. Format.number(rb.need))
		local btn = UI.button(t, {
			Text = s.rebirthButton,
			Size = UDim2.new(1, -32, 0, 40),
			Position = UDim2.new(0, 16, 1, -48),
			ZIndex = 23,
			Parent = head,
		}, function()
			say(ctx, ctx.invoke("rebirth", {}), nil)
		end)
		UI.setEnabled(t, btn, rb.ready)
		for i, zone in c.zones do
			local z = snap.zones[zone.id]
			local row = card(ctx, win.body, 72, ctx.theme.zones[zone.id].accent)
			row.LayoutOrder = i
			UI.label(t, {
				Text = zone.name,
				Position = UDim2.fromOffset(16, 6),
				Size = UDim2.new(0.55, 0, 0, 28),
				TextSize = 20,
				TextColor3 = UI.rgb(ctx.theme.zones[zone.id].accent),
				ZIndex = 23,
				Parent = row,
			})
			UI.label(t, {
				Text = string.format(s.zoneValue, zone.valueMult)
					.. (z.needRebirths > 0 and ("  ·  " .. string.format(s.zoneNeed, z.needRebirths)) or ""),
				Position = UDim2.fromOffset(16, 36),
				Size = UDim2.new(0.65, 0, 0, 24),
				TextSize = 14,
				Font = Enum.Font.Gotham,
				TextColor3 = UI.rgb(t.ui.sub),
				ZIndex = 23,
				Parent = row,
			})
			local owned = z.owned
			local zb = UI.button(t, {
				Text = owned and "✔" or ("🪙 " .. Format.number(z.cost)),
				Size = UDim2.fromOffset(130, 42),
				Position = UDim2.new(1, -146, 0.5, -21),
				ZIndex = 23,
				Parent = row,
			}, function()
				say(ctx, ctx.invoke("zone", { id = zone.id }), s.zoneBought)
			end)
			UI.setEnabled(t, zb, not owned and z.rebirthsOk and snap.coins >= z.cost)
		end
	end
end

-- ───────────────────────────────────────────────────────────── códigos
local function buildCodes(ctx, win)
	local s, t = ctx.strings, ctx.theme
	local built = false
	return function(_snap)
		if built then
			return
		end
		built = true
		local row = card(ctx, win.body, 150, t.ui.accent2)
		UI.label(t, {
			Text = s.codeTitle,
			Position = UDim2.fromOffset(16, 8),
			Size = UDim2.new(1, -32, 0, 28),
			TextSize = 22,
			ZIndex = 23,
			Parent = row,
		})
		local box = UI.make("TextBox", {
			PlaceholderText = s.codePlaceholder,
			Text = "",
			ClearTextOnFocus = false,
			Font = Enum.Font.GothamBold,
			TextSize = 20,
			TextColor3 = UI.rgb(t.ui.text),
			BackgroundColor3 = UI.rgb(t.ui.bg),
			Position = UDim2.fromOffset(16, 50),
			Size = UDim2.new(1, -32, 0, 44),
			ZIndex = 23,
			Parent = row,
		}, { UI.corner(10), UI.stroke(t.ui.stroke, 1.5, 0.3) })
		UI.button(t, {
			Text = s.redeem,
			Size = UDim2.new(1, -32, 0, 40),
			Position = UDim2.new(0, 16, 0, 100),
			ZIndex = 23,
			Parent = row,
		}, function()
			local reply = ctx.invoke("code", { code = box.Text })
			say(ctx, reply, reply and reply.ok and s.codeOk or nil)
			if reply and reply.ok then
				box.Text = ""
			end
		end)
	end
end

-- ───────────────────────────────────────────────────────────── tabla de líderes
local function buildBoard(ctx, win)
	local s, t = ctx.strings, ctx.theme
	return function(_snap)
		UI.clear(win.body)
		local rows = ctx.board()
		if #rows == 0 then
			UI.label(t, {
				Text = s.boardEmpty,
				Size = UDim2.new(1, 0, 0, 40),
				TextSize = 16,
				TextColor3 = UI.rgb(t.ui.sub),
				Parent = win.body,
			})
			return
		end
		for i, r in rows do
			local row = card(ctx, win.body, 46, i == 1 and t.ui.accent or nil)
			row.LayoutOrder = i
			UI.label(t, {
				Text = "#" .. r.rank,
				Position = UDim2.fromOffset(14, 0),
				Size = UDim2.fromOffset(50, 46),
				TextSize = 18,
				ZIndex = 23,
				Parent = row,
			})
			UI.label(t, {
				Text = r.name,
				Position = UDim2.fromOffset(70, 0),
				Size = UDim2.new(0.5, 0, 1, 0),
				TextSize = 18,
				ZIndex = 23,
				Parent = row,
			})
			UI.label(t, {
				Text = Format.number(r.value),
				Position = UDim2.new(0.6, 0, 0, 0),
				Size = UDim2.new(0.4, -14, 1, 0),
				TextSize = 18,
				TextXAlignment = Enum.TextXAlignment.Right,
				ZIndex = 23,
				Parent = row,
			})
		end
	end
end

-- Crea todas las ventanas. Devuelve { open(nombre), close(), refresh(snap), names }.
function Panels.new(ctx, parent)
	local s, t = ctx.strings, ctx.theme
	local specs = {
		{ name = "upgrades", title = s.panelUpgrades, build = buildUpgrades },
		{ name = "hatchery", title = s.panelHatchery, build = buildHatchery },
		{ name = "wisps", title = s.panelWisps, build = buildWisps, size = UDim2.fromOffset(640, 520) },
		{ name = "quests", title = s.panelQuests, build = buildQuests },
		{ name = "rebirth", title = s.panelRebirth, build = buildRebirth },
		{ name = "codes", title = s.panelCodes, build = buildCodes, size = UDim2.fromOffset(520, 260) },
		{ name = "board", title = s.panelBoard, build = buildBoard },
	}
	local out = { windows = {}, refreshers = {}, current = nil }
	for _, spec in specs do
		local win = UI.window(t, parent, spec.title, spec.size)
		out.windows[spec.name] = win
		out.refreshers[spec.name] = spec.build(ctx, win)
	end
	function out.refresh(snap)
		if out.current then
			out.refreshers[out.current](snap)
		end
	end
	function out.open(name)
		if out.current and out.current ~= name then
			out.windows[out.current].hide()
		end
		out.current = name
		out.windows[name].show()
		local snap = ctx.snap()
		if snap then
			out.refreshers[name](snap)
		end
	end
	function out.close()
		if out.current then
			out.windows[out.current].hide()
			out.current = nil
		end
	end
	return out
end

return Panels
