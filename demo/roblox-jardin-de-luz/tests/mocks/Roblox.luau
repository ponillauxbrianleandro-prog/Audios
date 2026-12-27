--!nocheck
-- Simulación del runtime de Roblox para probar scripts de servidor y de cliente fuera de Studio (Lune).
--
-- NO ES ROBLOX. Es un doble de prueba con tres propósitos:
--   1. correr los MISMOS archivos que corren en Roblox (Main.server, World, Hud, Panels…) y comprobar que no lanzan errores;
--   2. fallar en voz alta ante clases, propiedades, tipos de valor, enumeraciones o remotos que Roblox rechazaría (errores de tipeo,
--      pasar una tabla donde va un Color3, mandar por un remoto datos que no se serializan…);
--   3. dar un reloj virtual (task.wait/spawn/delay) y remotos que copian y validan sus argumentos, para probar flujos completos.
-- Lo que NO cubre: física, replicación real, render, entrada del usuario, límites de memoria o de red. La lista de propiedades válidas está
-- escrita a mano a partir de la API de Roblox: si el código usa una propiedad real que falta acá, el fallo dirá cuál (y se agrega).
local serde = require("@lune/serde")
local Types = require("./Types")

local Mock = {}
Mock.Types = Types

-- ═══════════════════════════════════════════════════════════════ programador con tiempo virtual
local function newScheduler()
	local s = { t = 0, queue = {}, errors = {}, seq = 0 }

	local function resume(co, ...)
		local ok, err = coroutine.resume(co, ...)
		if not ok then
			table.insert(s.errors, tostring(err) .. "\n" .. debug.traceback(co))
		end
	end

	function s.spawn(fn, ...)
		local co = coroutine.create(fn)
		resume(co, ...)
		return co
	end

	function s.wait(dt)
		dt = type(dt) == "number" and dt or 0.03
		if not coroutine.isyieldable() then
			error("task.wait fuera de un hilo: en Roblox cada script y cada evento corre en su propio hilo", 2)
		end
		s.seq += 1
		table.insert(s.queue, { t = s.t + dt, seq = s.seq, co = coroutine.running(), dt = dt })
		return coroutine.yield()
	end

	function s.delay(dt, fn, ...)
		local args = table.pack(...)
		return s.spawn(function()
			s.wait(dt)
			fn(table.unpack(args, 1, args.n))
		end)
	end

	function s.defer(fn, ...)
		local args = table.pack(...)
		return s.spawn(function()
			s.wait(0)
			fn(table.unpack(args, 1, args.n))
		end)
	end

	-- Avanza el reloj `dt` segundos virtuales ejecutando en orden todo lo que vence.
	function s.advance(dt)
		local target = s.t + dt
		local steps = 0
		while true do
			steps += 1
			if steps > 2_000_000 then
				error("programador: demasiados pasos (¿bucle con task.wait(0)?)", 2)
			end
			local best, bi
			for i, item in s.queue do
				if item.t <= target and (not best or item.t < best.t or (item.t == best.t and item.seq < best.seq)) then
					best, bi = item, i
				end
			end
			if not best then
				break
			end
			table.remove(s.queue, bi)
			s.t = math.max(s.t, best.t)
			resume(best.co, best.dt)
		end
		s.t = target
	end

	return s
end

-- ═══════════════════════════════════════════════════════════════ señales
local function newSignal(sched)
	local sig = { _handlers = {} }
	function sig:Connect(fn)
		local h = { fn = fn }
		table.insert(self._handlers, h)
		local conn = { Connected = true }
		function conn.Disconnect(c)
			c.Connected = false
			h.dead = true
			local i = table.find(sig._handlers, h)
			if i then
				table.remove(sig._handlers, i)
			end
		end
		return conn
	end
	function sig:Once(fn)
		local conn
		conn = self:Connect(function(...)
			conn:Disconnect()
			fn(...)
		end)
		return conn
	end
	function sig:Fire(...)
		for _, h in table.clone(self._handlers) do
			if not h.dead then
				sched.spawn(h.fn, ...)
			end
		end
	end
	return sig
end

-- ═══════════════════════════════════════════════════════════════ clases: propiedades válidas, señales y herencia
local CLASSES = {}
local function def(name, base, props, signals)
	CLASSES[name] = { base = base, props = props or {}, signals = signals or {} }
end
local function merge(...)
	local out = {}
	for _, t in { ... } do
		for k, v in t do
			out[k] = v
		end
	end
	return out
end

local GUI = {
	Active = "boolean",
	AnchorPoint = "Vector2",
	AutomaticSize = "Enum:AutomaticSize",
	BackgroundColor3 = "Color3",
	BackgroundTransparency = "number",
	BorderColor3 = "Color3",
	BorderSizePixel = "number",
	ClipsDescendants = "boolean",
	LayoutOrder = "number",
	Position = "UDim2",
	Rotation = "number",
	Selectable = "boolean",
	Size = "UDim2",
	Visible = "boolean",
	ZIndex = "number",
}
local TEXT = {
	Text = "string",
	TextColor3 = "Color3",
	TextSize = "number",
	TextScaled = "boolean",
	TextWrapped = "boolean",
	TextXAlignment = "Enum:TextXAlignment",
	TextYAlignment = "Enum:TextYAlignment",
	Font = "Enum:Font",
	TextTransparency = "number",
	TextStrokeTransparency = "number",
	TextStrokeColor3 = "Color3",
	RichText = "boolean",
	LineHeight = "number",
	MaxVisibleGraphemes = "number",
}
local IMG = {
	Image = "string",
	ImageColor3 = "Color3",
	ImageTransparency = "number",
	ScaleType = "Enum:ScaleType",
	ImageRectOffset = "Vector2",
	ImageRectSize = "Vector2",
}

def("Instance", nil, { Name = "string", Parent = "Instance?", Archivable = "boolean" }, {
	"Changed",
	"ChildAdded",
	"ChildRemoved",
	"DescendantAdded",
	"DescendantRemoving",
	"AncestryChanged",
	"Destroying",
})
def("Folder", "Instance")
def("Model", "Instance", { PrimaryPart = "Instance?", WorldPivot = "CFrame" })
def("WorldModel", "Instance")
def("Camera", "Instance", {
	CFrame = "CFrame",
	FieldOfView = "number",
	ViewportSize = "Vector2",
	CameraType = "Enum:CameraType",
	CameraSubject = "any",
})
def("BasePart", "Instance", {
	Anchored = "boolean",
	CanCollide = "boolean",
	CanTouch = "boolean",
	CanQuery = "boolean",
	CastShadow = "boolean",
	CFrame = "CFrame",
	Color = "Color3",
	Material = "Enum:Material",
	Reflectance = "number",
	Size = "Vector3",
	Transparency = "number",
	Massless = "boolean",
	Locked = "boolean",
	TopSurface = "Enum:SurfaceType",
	BottomSurface = "Enum:SurfaceType",
}, { "Touched", "TouchEnded" })
def("Part", "BasePart", { Shape = "Enum:PartType" })
def(
	"SpawnLocation",
	"Part",
	{ Neutral = "boolean", AllowTeamChangeOnTouch = "boolean", Duration = "number", Enabled = "boolean" }
)
def(
	"SpecialMesh",
	"Instance",
	{ MeshType = "Enum:MeshType", Scale = "Vector3", Offset = "Vector3", MeshId = "string", TextureId = "string" }
)
def("Attachment", "Instance", { CFrame = "CFrame" })
def(
	"PointLight",
	"Instance",
	{ Brightness = "number", Color = "Color3", Range = "number", Enabled = "boolean", Shadows = "boolean" }
)
def("ParticleEmitter", "Instance", {
	Texture = "string",
	Color = "ColorSequence",
	Rate = "number",
	Lifetime = "NumberRange",
	Speed = "NumberRange",
	Size = "NumberSequence",
	LightEmission = "number",
	Transparency = "NumberSequence",
	Enabled = "boolean",
	Acceleration = "Vector3",
	SpreadAngle = "Vector2",
	Rotation = "NumberRange",
	RotSpeed = "NumberRange",
	Drag = "number",
	LockedToPart = "boolean",
	EmissionDirection = "any",
	Orientation = "any",
})
def("ProximityPrompt", "Instance", {
	ActionText = "string",
	ObjectText = "string",
	HoldDuration = "number",
	MaxActivationDistance = "number",
	RequiresLineOfSight = "boolean",
	KeyboardKeyCode = "Enum:KeyCode",
	Exclusivity = "Enum:ProximityPromptExclusivity",
	Enabled = "boolean",
	UIOffset = "Vector2",
	GamepadKeyCode = "Enum:KeyCode",
}, { "Triggered", "TriggerEnded", "PromptShown", "PromptHidden" })
def("Humanoid", "Instance", {
	WalkSpeed = "number",
	Health = "number",
	MaxHealth = "number",
	JumpPower = "number",
	JumpHeight = "number",
	DisplayName = "string",
})
for _, v in { "IntValue", "NumberValue", "StringValue", "BoolValue" } do
	def(v, "Instance", { Value = "any" })
end
def("RemoteEvent", "Instance", {}, { "OnServerEvent", "OnClientEvent" })
def("RemoteFunction", "Instance", { OnServerInvoke = "any", OnClientInvoke = "any" })
def("Lighting", "Instance", {
	Ambient = "Color3",
	OutdoorAmbient = "Color3",
	Brightness = "number",
	ColorShift_Top = "Color3",
	ColorShift_Bottom = "Color3",
	ClockTime = "number",
	ExposureCompensation = "number",
	EnvironmentDiffuseScale = "number",
	EnvironmentSpecularScale = "number",
	GlobalShadows = "boolean",
	GeographicLatitude = "number",
	FogColor = "Color3",
	FogEnd = "number",
	FogStart = "number",
	TimeOfDay = "string",
})
def(
	"Atmosphere",
	"Instance",
	{ Density = "number", Offset = "number", Color = "Color3", Decay = "Color3", Glare = "number", Haze = "number" }
)
def("BloomEffect", "Instance", { Intensity = "number", Size = "number", Threshold = "number", Enabled = "boolean" })
def(
	"ColorCorrectionEffect",
	"Instance",
	{ Brightness = "number", Contrast = "number", Saturation = "number", TintColor = "Color3", Enabled = "boolean" }
)
def("SunRaysEffect", "Instance", { Intensity = "number", Spread = "number", Enabled = "boolean" })
def("Workspace", "Instance", { CurrentCamera = "Instance?", Gravity = "number", FallenPartsDestroyHeight = "number" })
for _, v in
	{
		"ReplicatedStorage",
		"ServerScriptService",
		"ServerStorage",
		"StarterGui",
		"StarterPlayer",
		"StarterPlayerScripts",
		"PlayerGui",
		"DataModel",
	}
do
	def(v, "Instance")
end
def("Players", "Instance", { LocalPlayer = "Instance?" }, { "PlayerAdded", "PlayerRemoving" })
def(
	"Player",
	"Instance",
	{ UserId = "number", Character = "Instance?", LocaleId = "string", DisplayName = "string" },
	{ "CharacterAdded", "CharacterRemoving" }
)
def("RunService", "Instance", {}, { "Heartbeat", "RenderStepped", "Stepped" })
def("TweenService", "Instance")
def("DataStoreService", "Instance")
-- Interfaz
def("GuiObject", "Instance", GUI, {
	"InputBegan",
	"InputEnded",
	"InputChanged",
	"MouseEnter",
	"MouseLeave",
	"MouseMoved",
	"MouseWheelForward",
	"MouseWheelBackward",
})
def("Frame", "GuiObject")
def(
	"GuiButton",
	"GuiObject",
	{ AutoButtonColor = "boolean", Modal = "boolean" },
	{ "MouseButton1Click", "MouseButton1Down", "MouseButton1Up", "MouseButton2Click", "Activated", "TouchTap" }
)
def("TextLabel", "GuiObject", TEXT)
def("TextButton", "GuiButton", TEXT)
def(
	"TextBox",
	"GuiObject",
	merge(TEXT, {
		PlaceholderText = "string",
		PlaceholderColor3 = "Color3",
		ClearTextOnFocus = "boolean",
		TextEditable = "boolean",
		MultiLine = "boolean",
	}),
	{ "FocusLost", "Focused" }
)
def("ImageLabel", "GuiObject", IMG)
def("ImageButton", "GuiButton", IMG)
def("ScrollingFrame", "GuiObject", {
	CanvasSize = "UDim2",
	CanvasPosition = "Vector2",
	ScrollBarThickness = "number",
	ScrollBarImageColor3 = "Color3",
	ScrollBarImageTransparency = "number",
	AutomaticCanvasSize = "Enum:AutomaticSize",
	ScrollingDirection = "Enum:ScrollingDirection",
	ScrollingEnabled = "boolean",
})
def("ViewportFrame", "GuiObject", {
	CurrentCamera = "Instance?",
	Ambient = "Color3",
	LightColor = "Color3",
	LightDirection = "Vector3",
	ImageColor3 = "Color3",
	ImageTransparency = "number",
})
def("ScreenGui", "Instance", {
	ResetOnSpawn = "boolean",
	IgnoreGuiInset = "boolean",
	ZIndexBehavior = "Enum:ZIndexBehavior",
	DisplayOrder = "number",
	Enabled = "boolean",
})
def("BillboardGui", "Instance", {
	Adornee = "Instance?",
	Size = "UDim2",
	StudsOffset = "Vector3",
	StudsOffsetWorldSpace = "Vector3",
	AlwaysOnTop = "boolean",
	MaxDistance = "number",
	LightInfluence = "number",
	Active = "boolean",
	Enabled = "boolean",
	ResetOnSpawn = "boolean",
	ZIndexBehavior = "Enum:ZIndexBehavior",
	ClipsDescendants = "boolean",
	Brightness = "number",
})
def("UICorner", "Instance", { CornerRadius = "UDim" })
def("UIStroke", "Instance", {
	Color = "Color3",
	Thickness = "number",
	Transparency = "number",
	ApplyStrokeMode = "Enum:ApplyStrokeMode",
	Enabled = "boolean",
})
def("UIGradient", "Instance", {
	Color = "ColorSequence",
	Rotation = "number",
	Transparency = "NumberSequence",
	Offset = "Vector2",
	Enabled = "boolean",
})
def(
	"UIPadding",
	"Instance",
	{ PaddingTop = "UDim", PaddingBottom = "UDim", PaddingLeft = "UDim", PaddingRight = "UDim" }
)
def("UIScale", "Instance", { Scale = "number" })
def("UIListLayout", "Instance", {
	FillDirection = "Enum:FillDirection",
	HorizontalAlignment = "Enum:HorizontalAlignment",
	VerticalAlignment = "Enum:VerticalAlignment",
	SortOrder = "Enum:SortOrder",
	Padding = "UDim",
})
def("UIGridLayout", "Instance", {
	CellSize = "UDim2",
	CellPadding = "UDim2",
	FillDirection = "Enum:FillDirection",
	HorizontalAlignment = "Enum:HorizontalAlignment",
	VerticalAlignment = "Enum:VerticalAlignment",
	SortOrder = "Enum:SortOrder",
})

local function classInfo(name)
	local c = CLASSES[name]
	if not c then
		error(
			`Instance.new("{name}"): clase no simulada (agregala a CLASSES si existe en Roblox y la usa el código)`,
			3
		)
	end
	return c
end

local function chain(name)
	local out, c = {}, name
	while c do
		table.insert(out, c)
		c = CLASSES[c].base
	end
	return out
end

local function lookupProp(className, key)
	for _, c in chain(className) do
		local spec = CLASSES[c].props[key]
		if spec then
			return spec
		end
	end
	return nil
end

local function hasSignal(className, key)
	for _, c in chain(className) do
		if table.find(CLASSES[c].signals, key) then
			return true
		end
	end
	return false
end

local function isA(className, target)
	return table.find(chain(className), target) ~= nil
end

-- ═══════════════════════════════════════════════════════════════ validación de tipos de valor
local function typeOk(spec, value)
	if spec == "any" then
		return true
	end
	local optional = string.sub(spec, -1) == "?"
	if optional then
		spec = string.sub(spec, 1, -2)
	end
	if value == nil then
		return optional
	end
	local tn = Types.typeName(value)
	if string.sub(spec, 1, 5) == "Enum:" then
		return tn == "EnumItem" and value.EnumType == string.sub(spec, 6)
	end
	if spec == "number" then
		return tn == "number" and value == value
	end
	return tn == spec
end

-- ═══════════════════════════════════════════════════════════════ copia de argumentos de remotos (como Roblox: valida y copia)
local function remoteCopy(v, depth, label)
	depth = depth or 0
	if depth > 20 then
		error(`remoto {label or ""}: tabla demasiado profunda o cíclica`, 0)
	end
	local t = type(v)
	if t == "nil" or t == "boolean" or t == "string" then
		return v
	elseif t == "number" then
		if v ~= v or v == math.huge or v == -math.huge then
			error(`remoto {label or ""}: número no finito`, 0)
		end
		return v
	elseif t == "function" or t == "thread" or t == "userdata" then
		error(`remoto {label or ""}: no se pueden enviar valores de tipo {t}`, 0)
	end
	local mt = getmetatable(v)
	if mt and mt.__tname then
		return v
	end
	if mt then
		error(`remoto {label or ""}: tabla con metatabla`, 0)
	end
	local n, strKeys, intKeys = 0, 0, 0
	for k in v do
		n += 1
		if type(k) == "string" then
			strKeys += 1
		elseif type(k) == "number" and k >= 1 and k == math.floor(k) then
			intKeys += 1
		else
			error(`remoto {label or ""}: clave no válida {tostring(k)}`, 0)
		end
	end
	if strKeys > 0 and intKeys > 0 then
		error(`remoto {label or ""}: tabla mixta (claves de texto y numéricas)`, 0)
	end
	if intKeys > 0 then
		for i = 1, n do
			if v[i] == nil then
				error(`remoto {label or ""}: arreglo con huecos`, 0)
			end
		end
	end
	local out = {}
	for k, x in v do
		out[k] = remoteCopy(x, depth + 1, label)
	end
	return out
end
Mock.remoteCopy = remoteCopy

-- ═══════════════════════════════════════════════════════════════ el mundo simulado
function Mock.new(opts)
	opts = opts or {}
	local world = {
		sched = newScheduler(),
		warnings = {},
		kicked = {},
		closeHandlers = {},
		stores = {},
		epoch = opts.epoch or 1_700_000_000,
		prints = {},
	}
	local sched = world.sched
	world.errors = sched.errors

	local InstanceMT = { __tname = "Instance" }
	local methods = {}
	local newInstance

	local function descendantsOf(inst, out)
		for _, c in inst._children do
			table.insert(out, c)
			descendantsOf(c, out)
		end
		return out
	end

	local function signalOf(inst, key)
		local s = inst._signals[key]
		if not s then
			s = newSignal(sched)
			inst._signals[key] = s
		end
		return s
	end

	local function setParent(inst, parent)
		if parent ~= nil and Types.typeName(parent) ~= "Instance" then
			error(`Parent debe ser una Instance (llegó {Types.typeName(parent)})`, 3)
		end
		if inst._destroyed then
			error(`{inst.Name}: no se puede reparentar una instancia destruida`, 3)
		end
		local old = inst._parent
		if old then
			local i = table.find(old._children, inst)
			if i then
				table.remove(old._children, i)
			end
			signalOf(old, "ChildRemoved"):Fire(inst)
		end
		inst._parent = parent or false
		if parent then
			table.insert(parent._children, inst)
			signalOf(parent, "ChildAdded"):Fire(inst)
		end
		signalOf(inst, "AncestryChanged"):Fire(inst, parent)
	end

	InstanceMT.__index = function(self, key)
		if key == "ClassName" then
			return self._class
		elseif key == "Parent" then
			return self._parent or nil
		end
		if key == "Position" and isA(self._class, "BasePart") then
			return self._props.CFrame.Position
		end
		local spec = lookupProp(self._class, key)
		if spec then
			return self._props[key]
		end
		if hasSignal(self._class, key) then
			return signalOf(self, key)
		end
		local m = methods[key]
		if m then
			return m
		end
		for _, c in self._children do
			if c._props.Name == key then
				return c
			end
		end
		error(`{key} no es un miembro válido de {self._class} "{self._props.Name}"`, 2)
	end

	InstanceMT.__newindex = function(self, key, value)
		-- Roblox permite escribir propiedades de instancias destruidas sin error; lo mismo acá.
		if key == "Parent" then
			setParent(self, value)
			return
		end
		if key == "Position" and isA(self._class, "BasePart") then
			if Types.typeName(value) ~= "Vector3" then
				error(`{self._class}.Position: se esperaba Vector3 y llegó {Types.typeName(value)}`, 2)
			end
			local rotation = self._props.CFrame._r
			local moved = Types.CFrame.new(value.X, value.Y, value.Z)
			moved._r = rotation
			self._props.CFrame = moved
			return
		end
		local spec = lookupProp(self._class, key)
		if not spec then
			error(`{key} no es una propiedad válida de {self._class} (¿error de tipeo?)`, 2)
		end
		if not typeOk(spec, value) then
			error(
				`{self._class}.{key}: se esperaba {spec} y llegó {Types.typeName(value)}{value ~= value and " (NaN)" or ""}`,
				2
			)
		end
		if key == "Size" and isA(self._class, "BasePart") then
			if value.X <= 0 or value.Y <= 0 or value.Z <= 0 then
				error(`{self._class}.Size con una dimensión ≤ 0`, 2)
			end
		end
		local old = self._props[key]
		self._props[key] = value
		if old ~= value then
			if self._signals["_prop_" .. key] then
				self._signals["_prop_" .. key]:Fire()
			end
			if self._signals.Changed then
				self._signals.Changed:Fire(key)
			end
		end
	end

	-- ── métodos comunes
	function methods.FindFirstChild(self, name, recursive)
		for _, c in self._children do
			if c._props.Name == name then
				return c
			end
		end
		if recursive then
			for _, c in descendantsOf(self, {}) do
				if c._props.Name == name then
					return c
				end
			end
		end
		return nil
	end
	function methods.FindFirstChildOfClass(self, className)
		for _, c in self._children do
			if c._class == className then
				return c
			end
		end
		return nil
	end
	function methods.FindFirstChildWhichIsA(self, className)
		for _, c in self._children do
			if isA(c._class, className) then
				return c
			end
		end
		return nil
	end
	function methods.WaitForChild(self, name, timeout)
		local found = methods.FindFirstChild(self, name)
		local shared = rawget(self, "_shared")
		if found or (shared and shared[name]) then
			return found or shared[name]
		end
		if coroutine.isyieldable() then
			for _ = 1, (timeout or 5) * 10 do
				sched.wait(0.1)
				found = methods.FindFirstChild(self, name)
				if found then
					return found
				end
			end
		end
		if timeout then
			return nil
		end
		error(`Infinite yield possible: {self._props.Name}:WaitForChild("{name}") no apareció`, 2)
	end
	function methods.GetChildren(self)
		return table.clone(self._children)
	end
	function methods.GetDescendants(self)
		return descendantsOf(self, {})
	end
	function methods.ClearAllChildren(self)
		for _, c in table.clone(self._children) do
			methods.Destroy(c)
		end
	end
	function methods.Destroy(self)
		if self._destroyed then
			return
		end
		signalOf(self, "Destroying"):Fire()
		for _, c in table.clone(self._children) do
			methods.Destroy(c)
		end
		local old = self._parent
		if old then
			local i = table.find(old._children, self)
			if i then
				table.remove(old._children, i)
			end
			signalOf(old, "ChildRemoved"):Fire(self)
		end
		self._parent = false
		self._destroyed = true
	end
	function methods.Clone(self)
		local copy = newInstance(self._class)
		for k, v in self._props do
			if k ~= "Parent" and k ~= "PrimaryPart" then
				copy._props[k] = v
			end
		end
		for k, v in self._attrs do
			copy._attrs[k] = v
		end
		for _, c in self._children do
			local cc = methods.Clone(c)
			setParent(cc, copy)
		end
		return copy
	end
	function methods.IsA(self, className)
		return isA(self._class, className)
	end
	function methods.IsDescendantOf(self, ancestor)
		local p = self._parent
		while p do
			if p == ancestor then
				return true
			end
			p = p._parent
		end
		return false
	end
	function methods.GetFullName(self)
		local parts, c = {}, self
		while c do
			table.insert(parts, 1, c._props.Name)
			c = c._parent
		end
		return table.concat(parts, ".")
	end
	-- Roblox solo admite estos tipos como atributo (una tabla de Lua NO se puede guardar) y nombres alfanuméricos.
	local ATTRIBUTE_TYPES = {
		string = true,
		boolean = true,
		number = true,
		Color3 = true,
		Vector2 = true,
		Vector3 = true,
		UDim = true,
		UDim2 = true,
		NumberRange = true,
		NumberSequence = true,
		ColorSequence = true,
		BrickColor = true,
		Rect = true,
		Font = true,
	}
	function methods.SetAttribute(self, name, value)
		if
			type(name) ~= "string"
			or not string.match(name, "^[%w_]+$")
			or #name > 100
			or string.sub(name, 1, 3) == "RBX"
		then
			error(`SetAttribute: nombre de atributo no válido {tostring(name)}`, 2)
		end
		local tn = Types.typeName(value)
		if value ~= nil and not ATTRIBUTE_TYPES[tn] then
			error(`SetAttribute("{name}"): Roblox no admite valores de tipo {tn} como atributo`, 2)
		end
		local old = self._attrs[name]
		self._attrs[name] = value
		if old ~= value and self._signals["_attr_" .. name] then
			self._signals["_attr_" .. name]:Fire()
		end
	end
	function methods.GetAttribute(self, name)
		return self._attrs[name]
	end
	function methods.GetAttributeChangedSignal(self, name)
		local key = "_attr_" .. name
		self._signals[key] = self._signals[key] or newSignal(sched)
		return self._signals[key]
	end
	function methods.GetPropertyChangedSignal(self, prop)
		if not lookupProp(self._class, prop) and prop ~= "Parent" then
			error(`GetPropertyChangedSignal("{prop}"): propiedad inexistente en {self._class}`, 2)
		end
		local key = "_prop_" .. prop
		self._signals[key] = self._signals[key] or newSignal(sched)
		return self._signals[key]
	end
	-- Model / BasePart
	function methods.PivotTo(self, cf)
		if Types.typeName(cf) ~= "CFrame" then
			error("PivotTo espera un CFrame", 2)
		end
		if isA(self._class, "BasePart") then
			self._props.CFrame = cf
		else
			self._props.WorldPivot = cf
		end
	end
	function methods.GetPivot(self)
		if isA(self._class, "BasePart") then
			return self._props.CFrame
		end
		return self._props.WorldPivot
	end
	-- remotos
	function methods.FireClient(self, player, ...)
		world.remoteFire(self, player, ...)
	end
	function methods.FireAllClients(self, ...)
		for _, p in world.playersService._children do
			if p._class == "Player" then
				world.remoteFire(self, p, ...)
			end
		end
	end
	function methods.FireServer(self, ...)
		local args = table.pack(...)
		local ok, copied = pcall(function()
			local out = { n = args.n }
			for i = 1, args.n do
				out[i] = remoteCopy(args[i], 0, self._props.Name)
			end
			return out
		end)
		if not ok then
			error(copied, 2)
		end
		signalOf(self, "OnServerEvent"):Fire(world.localPlayer, table.unpack(copied, 1, copied.n))
	end
	function methods.InvokeServer(self, ...)
		local handler = self._props.OnServerInvoke
		if not handler then
			error(`{self._props.Name}.OnServerInvoke no está asignado: en Roblox el cliente quedaría esperando`, 2)
		end
		local args = table.pack(...)
		local copied = { n = args.n }
		for i = 1, args.n do
			copied[i] = remoteCopy(args[i], 0, self._props.Name)
		end
		local result = handler(world.localPlayer, table.unpack(copied, 1, copied.n))
		return remoteCopy(result, 0, self._props.Name)
	end
	-- jugador
	function methods.Kick(self, message)
		table.insert(world.kicked, { player = self, message = message })
		world.removePlayer(self)
	end
	function methods.Emit() end
	function methods.CaptureFocus() end
	function methods.ReleaseFocus() end

	function world.remoteFire(remote, player, ...)
		local args = table.pack(...)
		local copied = { n = args.n }
		for i = 1, args.n do
			copied[i] = remoteCopy(args[i], 0, remote._props.Name)
		end
		if player == world.localPlayer then
			signalOf(remote, "OnClientEvent"):Fire(table.unpack(copied, 1, copied.n))
		end
		world.fired[#world.fired + 1] = { remote = remote._props.Name, player = player, args = copied }
	end
	world.fired = {}

	function newInstance(className)
		classInfo(className)
		local inst = {
			_isInstance = true,
			_class = className,
			_children = {},
			_props = {},
			_attrs = {},
			_signals = {},
			_parent = false,
			_destroyed = false,
		}
		inst._props.Name = className
		inst._props.Archivable = true
		for _, c in chain(className) do
			for key, spec in CLASSES[c].props do
				local tn = string.gsub(spec, "%?$", "")
				if inst._props[key] == nil then
					if tn == "number" then
						inst._props[key] = 0
					elseif tn == "boolean" then
						inst._props[key] = false
					elseif tn == "string" then
						inst._props[key] = ""
					elseif tn == "Vector3" then
						inst._props[key] = Types.Vector3.zero
					elseif tn == "CFrame" then
						inst._props[key] = Types.CFrame.new()
					elseif tn == "Color3" then
						inst._props[key] = Types.Color3.new(0, 0, 0)
					elseif tn == "UDim2" then
						inst._props[key] = Types.UDim2.new(0, 0, 0, 0)
					elseif tn == "UDim" then
						inst._props[key] = Types.UDim.new(0, 0)
					elseif tn == "Vector2" then
						inst._props[key] = Types.Vector2.new(0, 0)
					end
				end
			end
		end
		local p = inst._props
		if isA(className, "GuiObject") then
			p.Visible, p.BackgroundTransparency, p.BackgroundColor3, p.ZIndex = true, 0, Types.Color3.new(1, 1, 1), 1
			p.AutomaticSize = Types.Enum.AutomaticSize.None
		end
		if isA(className, "BasePart") then
			p.Size, p.Anchored, p.CanCollide, p.CanTouch, p.CanQuery, p.CastShadow =
				Types.Vector3.new(4, 1, 2), false, true, true, true, true
			p.Color, p.Material = Types.Color3.new(0.63, 0.63, 0.63), Types.Enum.Material.Plastic
		end
		if className == "Part" then
			p.Shape = Types.Enum.PartType.Block
		end
		if className == "TextLabel" or className == "TextButton" or className == "TextBox" then
			p.TextSize, p.TextColor3, p.Font = 14, Types.Color3.new(0, 0, 0), Types.Enum.Font.SourceSans
			p.TextXAlignment, p.TextYAlignment = Types.Enum.TextXAlignment.Center, Types.Enum.TextYAlignment.Center
		end
		if className == "ProximityPrompt" then
			p.MaxActivationDistance, p.Enabled, p.RequiresLineOfSight = 10, true, true
		end
		if className == "PointLight" then
			p.Brightness, p.Range, p.Enabled = 1, 8, true
		end
		if className == "UIScale" then
			p.Scale = 1
		end
		if className == "Humanoid" then
			p.WalkSpeed, p.Health, p.MaxHealth = 16, 100, 100
		end
		if className == "ParticleEmitter" then
			p.Enabled, p.Rate = true, 20
		end
		if className == "IntValue" or className == "NumberValue" then
			p.Value = 0
		end
		if className == "SpecialMesh" then
			p.Scale = Types.Vector3.one
		end
		if className == "Camera" then
			p.FieldOfView, p.ViewportSize = 70, Types.Vector2.new(1280, 720)
		end
		return setmetatable(inst, InstanceMT)
	end

	local Instance = {
		new = function(className, parent)
			local inst = newInstance(className)
			if parent ~= nil then
				setParent(inst, parent)
			end
			return inst
		end,
	}
	world.Instance = Instance

	-- ── servicios
	local game = newInstance("DataModel")
	game._props.Name = "Game"
	local function service(className, name)
		local s = newInstance(className)
		s._props.Name = name or className
		setParent(s, game)
		return s
	end
	local replicated = service("ReplicatedStorage")
	service("ServerScriptService")
	service("ServerStorage")
	service("StarterGui")
	service("StarterPlayer")
	local lighting = service("Lighting")
	local workspace = service("Workspace")
	local players = service("Players")
	local runService = service("RunService")
	local tweenService = service("TweenService")
	local dataStoreService = service("DataStoreService")
	world.game, world.workspace, world.lighting, world.replicated, world.playersService, world.runService =
		game, workspace, lighting, replicated, players, runService
	workspace.CurrentCamera = Instance.new("Camera", workspace)
	workspace.CurrentCamera.Name = "Camera"

	function world.setShared(proxy)
		rawset(replicated, "_shared", { Shared = proxy })
	end

	local unservices = { UserInputService = true, SoundService = true, HttpService = true }
	local gameMethods = {}
	function gameMethods.GetService(_, name)
		local s = methods.FindFirstChild(game, name)
		if not s then
			error(
				`GetService("{name}"): servicio no simulado{unservices[name] and " (existe en Roblox pero este código no lo usa)" or ""}`,
				2
			)
		end
		return s
	end
	function gameMethods.BindToClose(_, fn)
		table.insert(world.closeHandlers, fn)
	end
	local gameProxy = setmetatable({}, {
		__index = function(_, key)
			if key == "JobId" then
				return opts.jobId or "job-sim"
			elseif key == "PlaceId" then
				return 1
			end
			if gameMethods[key] then
				return gameMethods[key]
			end
			return game[key]
		end,
		__newindex = function(_, key, value)
			game[key] = value
		end,
	})
	world.gameProxy = gameProxy

	-- RunService, TweenService y DataStoreService son instancias con métodos propios: se agregan como campos crudos del objeto
	rawset(runService, "IsStudio", function()
		return opts.isStudio == true
	end)
	rawset(runService, "IsServer", function()
		return true
	end)
	rawset(runService, "IsClient", function()
		return false
	end)

	rawset(tweenService, "Create", function(_, inst, info, goals)
		if Types.typeName(inst) ~= "Instance" then
			error("TweenService:Create espera una Instance", 2)
		end
		if Types.typeName(info) ~= "TweenInfo" then
			error("TweenService:Create espera un TweenInfo", 2)
		end
		for key in goals do
			if not lookupProp(inst._class, key) then
				error(`TweenService:Create: {key} no es una propiedad de {inst._class}`, 2)
			end
		end
		local tween = { Completed = newSignal(sched), PlaybackState = "Begin" }
		function tween:Play()
			for key, value in goals do
				inst[key] = value
			end
			self.PlaybackState = "Completed"
			self.Completed:Fire("Completed")
		end
		function tween:Cancel()
			self.PlaybackState = "Cancelled"
		end
		return tween
	end)

	-- DataStores: guardan JSON como el real (lo vivo no se comparte)
	local function newStore(name)
		local store = { name = name, data = {}, failures = 0, calls = 0, writes = 0, failAlways = false }
		function store:_gate()
			self.calls += 1
			if self.failAlways then
				error("DataStore request was throttled", 0)
			end
			if self.failures > 0 then
				self.failures -= 1
				error("DataStore request was throttled", 0)
			end
		end
		function store:UpdateAsync(key, transform)
			self:_gate()
			local old = self.data[key] and serde.decode("json", self.data[key]) or nil
			local new = transform(old)
			if new ~= nil then
				self.data[key] = serde.encode("json", new)
				self.writes += 1
			end
			return new
		end
		function store:GetAsync(key)
			self:_gate()
			return self.data[key] and serde.decode("json", self.data[key]) or nil
		end
		function store:SetAsync(key, value)
			self:_gate()
			self.data[key] = serde.encode("json", value)
			self.writes += 1
		end
		function store:GetSortedAsync(ascending, pageSize)
			self:_gate()
			local rows = {}
			for k, v in self.data do
				table.insert(rows, { key = k, value = serde.decode("json", v) })
			end
			table.sort(rows, function(a, b)
				if ascending then
					return a.value < b.value
				end
				return a.value > b.value
			end)
			local page = {}
			for i = 1, math.min(pageSize or 50, #rows) do
				page[i] = rows[i]
			end
			return {
				GetCurrentPage = function()
					return page
				end,
			}
		end
		return store
	end
	function world.store(name)
		world.stores[name] = world.stores[name] or newStore(name)
		return world.stores[name]
	end
	rawset(dataStoreService, "GetDataStore", function(_, name)
		return world.store(name)
	end)
	rawset(dataStoreService, "GetOrderedDataStore", function(_, name)
		return world.store("ordered:" .. name)
	end)

	-- Players
	local playerAddedSignal = signalOf(players, "PlayerAdded")
	rawset(players, "GetPlayers", function()
		local out = {}
		for _, c in players._children do
			if c._class == "Player" then
				table.insert(out, c)
			end
		end
		return out
	end)
	rawset(players, "GetNameFromUserIdAsync", function(_, userId)
		if world.names and world.names[userId] then
			return world.names[userId]
		end
		error("HTTP 400 (Bad Request)", 0)
	end)

	function world.addPlayer(userId, name, addOpts)
		addOpts = addOpts or {}
		local player = newInstance("Player")
		player._props.Name = name or ("Player" .. userId)
		player._props.UserId = userId
		player._props.LocaleId = addOpts.locale or "es-ar"
		local gui = newInstance("PlayerGui")
		gui._props.Name = "PlayerGui"
		setParent(gui, player)
		if addOpts.character ~= false then
			local character = newInstance("Model")
			character._props.Name = player._props.Name
			local root = newInstance("Part")
			root._props.Name = "HumanoidRootPart"
			root._props.CFrame = Types.CFrame.new(addOpts.x or 0, addOpts.y or 3, addOpts.z or 0)
			setParent(root, character)
			local hum = newInstance("Humanoid")
			hum._props.Name = "Humanoid"
			setParent(hum, character)
			character._props.PrimaryPart = root
			setParent(character, workspace)
			player._props.Character = character
		end
		setParent(player, players)
		if addOpts.local_ ~= false and not world.localPlayer then
			world.localPlayer = player
			players._props.LocalPlayer = player
		end
		playerAddedSignal:Fire(player)
		if player._props.Character then
			signalOf(player, "CharacterAdded"):Fire(player._props.Character)
		end
		return player
	end

	function world.removePlayer(player)
		if player._parent ~= players then
			return
		end
		signalOf(players, "PlayerRemoving"):Fire(player)
		setParent(player, nil)
		if player._props.Character then
			methods.Destroy(player._props.Character)
			player._props.Character = nil
		end
		if world.localPlayer == player then
			world.localPlayer = nil
			players._props.LocalPlayer = nil
		end
	end

	function world.closeGame()
		for _, fn in world.closeHandlers do
			sched.spawn(fn)
		end
	end

	function world.advance(dt)
		sched.advance(dt)
	end

	function world.now()
		return world.epoch + math.floor(sched.t)
	end

	function world.assertNoErrors(label)
		if #sched.errors > 0 then
			local first = sched.errors[1]
			error(`{label or "hilos simulados"}: {#sched.errors} error(es) no atrapados. Primero:\n{first}`, 2)
		end
	end

	-- ── globales que se inyectan a los módulos cargados
	local osProxy = setmetatable({
		time = function()
			return world.now()
		end,
		clock = function()
			return sched.t
		end,
	}, { __index = os })
	world.globals = {
		game = gameProxy,
		workspace = workspace,
		Instance = Instance,
		Vector2 = Types.Vector2,
		Vector3 = Types.Vector3,
		CFrame = Types.CFrame,
		Color3 = Types.Color3,
		UDim = Types.UDim,
		UDim2 = Types.UDim2,
		NumberRange = Types.NumberRange,
		NumberSequence = Types.NumberSequence,
		ColorSequence = Types.ColorSequence,
		TweenInfo = Types.TweenInfo,
		Random = Types.Random,
		Enum = Types.Enum,
		task = { spawn = sched.spawn, wait = sched.wait, delay = sched.delay, defer = sched.defer },
		os = osProxy,
		typeof = Types.typeName,
		warn = function(...)
			local parts = {}
			for i = 1, select("#", ...) do
				parts[i] = tostring((select(i, ...)))
			end
			table.insert(world.warnings, table.concat(parts, " "))
		end,
		print = function(...)
			local parts = {}
			for i = 1, select("#", ...) do
				parts[i] = tostring((select(i, ...)))
			end
			table.insert(world.prints, table.concat(parts, " "))
		end,
	}
	return world
end

return Mock
