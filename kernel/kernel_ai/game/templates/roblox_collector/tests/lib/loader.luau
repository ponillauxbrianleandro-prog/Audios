--!nocheck
-- Carga los módulos del proyecto dentro de Lune con un entorno que imita lo mínimo de Roblox (`script.Parent`, `game:GetService`,
-- `require(<módulo>)`): los MISMOS archivos que corren en Roblox se prueban acá, sin cambiarlos.
local fs = require("@lune/fs")
local luau = require("@lune/luau")

local Loader = { sourceCache = {} }

-- roots: { shared = "src/shared", server = "src/server", client = "src/client" }; extra: globales adicionales (Instance, task, …)
function Loader.new(roots, extra)
	local self = { cache = {}, dirs = {}, extra = extra or {}, services = {}, sources = {} }

	-- Se leen todos los fuentes UNA vez, acá (no dentro de un __index): fs.readFile cede el hilo y no se puede ceder dentro de un metamétodo.
	-- Se guardan en una caché del proceso para no releer ~50 archivos en cada prueba.
	for dirName, path in roots do
		if not Loader.sourceCache[path] then
			local list = {}
			for _, file in fs.readDir(path) do
				local mod = string.match(file, "^(.+)%.luau$")
				if mod and fs.isFile(path .. "/" .. file) then
					list[mod] = { path = path .. "/" .. file, text = fs.readFile(path .. "/" .. file) }
				end
			end
			Loader.sourceCache[path] = list
		end
		self.sources[dirName] = Loader.sourceCache[path]
	end

	local function folder(dirName)
		return setmetatable({}, {
			__index = function(_, name)
				if name == "WaitForChild" or name == "FindFirstChild" then
					return function(_, child)
						return self.dirs[dirName][child]
					end
				end
				return self:load(dirName, name)
			end,
		})
	end
	for name in roots do
		self.dirs[name] = folder(name)
	end

	local replicated = {}
	replicated.Shared = self.dirs.shared
	replicated.WaitForChild = function(_, name)
		return replicated[name]
	end
	replicated.FindFirstChild = replicated.WaitForChild
	self.services.ReplicatedStorage = replicated

	self.game = {
		JobId = "job-test",
		GetService = function(_, name)
			return assert(self.services[name], `servicio no simulado: {name}`)
		end,
	}

	function self.load(_, dirName, modName)
		local key = dirName .. "/" .. modName
		if self.cache[key] ~= nil then
			return self.cache[key]
		end
		local source = self.sources[dirName][modName]
		if not source then
			return nil
		end
		local env = {
			script = { Parent = self.dirs[dirName], Name = modName },
			require = function(x)
				return x
			end,
			game = self.game,
		}
		for k, v in self.extra do
			env[k] = v
		end
		self.cache[key] = luau.load(source.text, { debugName = source.path, environment = env })()
		return self.cache[key]
	end

	function self.shared(name)
		return self:load("shared", name)
	end
	function self.server(name)
		return self:load("server", name)
	end
	return self
end

return Loader
