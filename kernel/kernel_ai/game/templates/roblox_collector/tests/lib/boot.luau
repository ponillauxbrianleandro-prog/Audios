--!nocheck
-- Arranca el juego completo (Main.server) dentro del runtime simulado y devuelve todo lo necesario para inspeccionarlo.
local Mock = require("../mocks/Roblox")
local Loader = require("./loader")

local Boot = {}

-- opts: isStudio, epoch, jobId, server (false = no arrancar Main.server)
function Boot.new(opts)
	opts = opts or {}
	local world = Mock.new(opts)
	local L = Loader.new({ shared = "src/shared", server = "src/server", client = "src/client" }, world.globals)
	world.setShared(L.dirs.shared)
	local ctx = { world = world, L = L, Mock = Mock }
	ctx.Content = L.shared("Content")
	ctx.Theme = L.shared("Theme")
	ctx.Strings = L.shared("Strings")
	ctx.strings = ctx.Strings[ctx.Content.lang]
	ctx.layout = L.shared("Layout").build(ctx.Content, ctx.Content.seed)
	ctx.storeName = ctx.Content.id .. "_v" .. ctx.Content.schema
	ctx.scoreName = "ordered:" .. ctx.Content.id .. "_motes_v" .. ctx.Content.schema
	if opts.server ~= false then
		L:load("server", "Main.server")
		ctx.remotes = world.replicated:FindFirstChild("Remotes")
	end

	-- Último estado de tipo `kind` ("full" o "tick") que el servidor le mandó a `player`.
	function ctx.lastState(player, kind)
		for i = #world.fired, 1, -1 do
			local f = world.fired[i]
			if f.remote == "State" and f.player == player and f.args[1] == kind then
				return f.args[2]
			end
		end
		return nil
	end
	function ctx.lastFull(player)
		return ctx.lastState(player, "full")
	end
	-- Avisos (Notify) de un tipo enviados a `player`.
	function ctx.notices(player, kind)
		local out = {}
		for _, f in world.fired do
			if f.remote == "Notify" and f.player == player and f.args[1] == kind then
				table.insert(out, f.args[2])
			end
		end
		return out
	end
	-- Mueve al personaje de `player` a (x, z).
	function ctx.moveTo(player, x, z)
		local root = player.Character:FindFirstChild("HumanoidRootPart")
		root.CFrame = world.globals.CFrame.new(x, 3, z)
	end
	return ctx
end

return Boot
