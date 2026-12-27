--!nocheck
-- Simulación mínima del runtime de Roblox para probar scripts de servidor fuera de Studio (Lune).
-- No es Roblox: cubre solo lo que usan nuestras plantillas (Instance.new, señales, servicios, task, require).
local luau = require("@lune/luau")
local fs = require("@lune/fs")

local Mock = {}

local Signal = {}
Signal.__index = Signal

function Signal.new()
	return setmetatable({ handlers = {} }, Signal)
end

function Signal:Connect(fn)
	table.insert(self.handlers, fn)
	local signal = self
	local connection = { Connected = true }
	connection.Disconnect = function(conn)
		conn.Connected = false
		local i = table.find(signal.handlers, fn)
		if i then
			table.remove(signal.handlers, i)
		end
	end
	return connection
end

function Signal:Fire(...)
	for _, h in table.clone(self.handlers) do
		h(...)
	end
end

local function newInstance(className)
	local inst = { ClassName = className, Name = className, _children = {}, _parent = false }
	if className == "IntValue" or className == "NumberValue" then
		inst.Value = 0
	end
	if className == "RemoteEvent" then
		inst.OnServerEvent = Signal.new()
		inst.OnClientEvent = Signal.new()
	end
	local methods = {}
	function methods.FindFirstChild(self, name)
		for _, c in self._children do
			if c.Name == name then
				return c
			end
		end
		return nil
	end
	function methods.WaitForChild(self, name)
		return self:FindFirstChild(name)
	end
	function methods.GetChildren(self)
		return table.clone(self._children)
	end
	return setmetatable(inst, {
		__index = function(t, k)
			if methods[k] then
				return methods[k]
			end
			if k == "Parent" then
				return rawget(t, "_parent") or nil
			end
			return methods.FindFirstChild(t, k)
		end,
		__newindex = function(t, k, v)
			if k == "Parent" then
				local old = rawget(t, "_parent")
				if old then
					table.remove(old._children, table.find(old._children, t))
				end
				rawset(t, "_parent", v or false)
				if v then
					table.insert(v._children, t)
				end
			else
				rawset(t, k, v)
			end
		end,
	})
end

-- Crea un entorno de ejecución simulado. `modules`: nombre -> tabla del módulo real (ya cargado con require de Lune).
function Mock.new(modules: { [string]: any })
	local env = { _now = 0, _threads = {}, _modules = {} }

	local Players = newInstance("Players")
	Players.Name = "Players"
	Players.PlayerAdded = Signal.new()
	Players.PlayerRemoving = Signal.new()
	local ReplicatedStorage = newInstance("ReplicatedStorage")
	ReplicatedStorage.Name = "ReplicatedStorage"
	local Shared = newInstance("Folder")
	Shared.Name = "Shared"
	Shared.Parent = ReplicatedStorage
	for name, module in modules do
		local placeholder = newInstance("ModuleScript")
		placeholder.Name = name
		placeholder.Parent = Shared
		env._modules[placeholder] = module
	end
	local services = { Players = Players, ReplicatedStorage = ReplicatedStorage }

	local scheduler = env
	local function resume(thread, ...)
		local ok, waitFor = coroutine.resume(thread, ...)
		if not ok then
			error(waitFor, 0)
		end
		if coroutine.status(thread) == "suspended" then
			table.insert(scheduler._threads, { thread = thread, wakeAt = scheduler._now + (waitFor or 0) })
		end
	end

	env.game = {
		GetService = function(_, name)
			return assert(services[name], `servicio no simulado: {name}`)
		end,
	}
	env.Instance = { new = newInstance }
	env.task = {
		spawn = function(fn, ...)
			resume(coroutine.create(fn), ...)
		end,
		wait = function(seconds)
			return coroutine.yield(seconds or 0)
		end,
	}
	env.require = function(target)
		return assert(env._modules[target], "módulo no simulado")
	end
	env.Players = Players
	env.ReplicatedStorage = ReplicatedStorage

	-- Avanza el reloj simulado `seconds`, despertando los hilos que toquen en orden.
	function env.advance(seconds)
		local target = scheduler._now + seconds
		while true do
			local nextIndex, nextTime = nil, math.huge
			for i, t in scheduler._threads do
				if t.wakeAt <= target and t.wakeAt < nextTime then
					nextIndex, nextTime = i, t.wakeAt
				end
			end
			if not nextIndex then
				break
			end
			local entry = table.remove(scheduler._threads, nextIndex)
			scheduler._now = entry.wakeAt
			resume(entry.thread, 0)
		end
		scheduler._now = target
	end

	function env.addPlayer(name)
		local player = newInstance("Player")
		player.Name = name
		Players.PlayerAdded:Fire(player)
		return player
	end

	function env.removePlayer(player)
		Players.PlayerRemoving:Fire(player)
	end

	function env.fireServer(remote, player, ...)
		remote.OnServerEvent:Fire(player, ...)
	end

	return env
end

-- Carga y ejecuta un script (ruta) dentro del entorno simulado.
function Mock.runScript(path: string, env)
	local chunk = luau.load(fs.readFile(path), { debugName = path, environment = env })
	chunk()
end

return Mock
