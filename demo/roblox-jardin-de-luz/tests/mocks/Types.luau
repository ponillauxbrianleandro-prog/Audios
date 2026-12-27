--!nocheck
-- Tipos de datos de Roblox simulados (Vector2/3, CFrame, Color3, UDim/UDim2, secuencias, TweenInfo, Random) y enumeraciones.
-- Cubre lo que usan las plantillas; todo lo demás falla en voz alta (mejor que devolver nil en silencio).
local Types = {}

local function tagged(name)
	return { __tname = name }
end

function Types.typeName(v)
	local t = type(v)
	if t == "table" then
		local mt = getmetatable(v)
		if mt and mt.__tname then
			return mt.__tname
		end
		if rawget(v, "_isInstance") then
			return "Instance"
		end
	end
	return t
end

local function num(v, what)
	if type(v) ~= "number" then
		error(`{what}: se esperaba un número y llegó {Types.typeName(v)}`, 3)
	end
	return v
end

-- ───────────────────────────────────────────────────────────── Vector2 / Vector3
local V2 = tagged("Vector2")
V2.__index = function(self, k)
	if k == "Magnitude" then
		return math.sqrt(self.X ^ 2 + self.Y ^ 2)
	end
	error(`{k} no es un miembro válido de Vector2`, 2)
end
V2.__add = function(a, b)
	return Types.Vector2.new(a.X + b.X, a.Y + b.Y)
end
V2.__sub = function(a, b)
	return Types.Vector2.new(a.X - b.X, a.Y - b.Y)
end
V2.__mul = function(a, b)
	if type(a) == "number" then
		return Types.Vector2.new(a * b.X, a * b.Y)
	elseif type(b) == "number" then
		return Types.Vector2.new(a.X * b, a.Y * b)
	end
	return Types.Vector2.new(a.X * b.X, a.Y * b.Y)
end
V2.__eq = function(a, b)
	return a.X == b.X and a.Y == b.Y
end
Types.Vector2 = {
	new = function(x, y)
		return setmetatable({ X = num(x or 0, "Vector2.X"), Y = num(y or 0, "Vector2.Y") }, V2)
	end,
}
Types.Vector2.zero = Types.Vector2.new(0, 0)

local V3 = tagged("Vector3")
local v3methods = {}
V3.__index = function(self, k)
	if k == "Magnitude" then
		return math.sqrt(self.X ^ 2 + self.Y ^ 2 + self.Z ^ 2)
	elseif k == "Unit" then
		local m = math.sqrt(self.X ^ 2 + self.Y ^ 2 + self.Z ^ 2)
		if m == 0 then
			return self
		end
		return Types.Vector3.new(self.X / m, self.Y / m, self.Z / m)
	end
	local m = v3methods[k]
	if m then
		return m
	end
	error(`{k} no es un miembro válido de Vector3`, 2)
end
function v3methods.Dot(a, b)
	return a.X * b.X + a.Y * b.Y + a.Z * b.Z
end
function v3methods.Cross(a, b)
	return Types.Vector3.new(a.Y * b.Z - a.Z * b.Y, a.Z * b.X - a.X * b.Z, a.X * b.Y - a.Y * b.X)
end
function v3methods.Lerp(a, b, t)
	return Types.Vector3.new(a.X + (b.X - a.X) * t, a.Y + (b.Y - a.Y) * t, a.Z + (b.Z - a.Z) * t)
end
V3.__add = function(a, b)
	return Types.Vector3.new(a.X + b.X, a.Y + b.Y, a.Z + b.Z)
end
V3.__sub = function(a, b)
	return Types.Vector3.new(a.X - b.X, a.Y - b.Y, a.Z - b.Z)
end
V3.__mul = function(a, b)
	if type(a) == "number" then
		return Types.Vector3.new(a * b.X, a * b.Y, a * b.Z)
	elseif type(b) == "number" then
		return Types.Vector3.new(a.X * b, a.Y * b, a.Z * b)
	end
	return Types.Vector3.new(a.X * b.X, a.Y * b.Y, a.Z * b.Z)
end
V3.__div = function(a, b)
	if type(b) == "number" then
		return Types.Vector3.new(a.X / b, a.Y / b, a.Z / b)
	end
	return Types.Vector3.new(a.X / b.X, a.Y / b.Y, a.Z / b.Z)
end
V3.__unm = function(a)
	return Types.Vector3.new(-a.X, -a.Y, -a.Z)
end
V3.__eq = function(a, b)
	return a.X == b.X and a.Y == b.Y and a.Z == b.Z
end
Types.Vector3 = {
	new = function(x, y, z)
		return setmetatable(
			{ X = num(x or 0, "Vector3.X"), Y = num(y or 0, "Vector3.Y"), Z = num(z or 0, "Vector3.Z") },
			V3
		)
	end,
}
Types.Vector3.zero = Types.Vector3.new(0, 0, 0)
Types.Vector3.one = Types.Vector3.new(1, 1, 1)
Types.Vector3.yAxis = Types.Vector3.new(0, 1, 0)

-- ───────────────────────────────────────────────────────────── CFrame (posición + matriz de rotación 3×3 por filas)
local CF = tagged("CFrame")
local cfmethods = {}
local function cf(x, y, z, r)
	return setmetatable({ _x = x, _y = y, _z = z, _r = r }, CF)
end
local IDENT = { 1, 0, 0, 0, 1, 0, 0, 0, 1 }
local function matmul(a, b)
	local out = {}
	for i = 0, 2 do
		for j = 0, 2 do
			out[i * 3 + j + 1] = a[i * 3 + 1] * b[j + 1] + a[i * 3 + 2] * b[j + 4] + a[i * 3 + 3] * b[j + 7]
		end
	end
	return out
end
CF.__index = function(self, k)
	if k == "Position" then
		return Types.Vector3.new(self._x, self._y, self._z)
	elseif k == "X" then
		return self._x
	elseif k == "Y" then
		return self._y
	elseif k == "Z" then
		return self._z
	elseif k == "LookVector" then
		return Types.Vector3.new(-self._r[3], -self._r[6], -self._r[9])
	elseif k == "RightVector" then
		return Types.Vector3.new(self._r[1], self._r[4], self._r[7])
	elseif k == "UpVector" then
		return Types.Vector3.new(self._r[2], self._r[5], self._r[8])
	end
	local m = cfmethods[k]
	if m then
		return m
	end
	error(`{k} no es un miembro válido de CFrame`, 2)
end
CF.__mul = function(a, b)
	local tb = Types.typeName(b)
	if tb == "CFrame" then
		local r = matmul(a._r, b._r)
		local px = a._r[1] * b._x + a._r[2] * b._y + a._r[3] * b._z + a._x
		local py = a._r[4] * b._x + a._r[5] * b._y + a._r[6] * b._z + a._y
		local pz = a._r[7] * b._x + a._r[8] * b._y + a._r[9] * b._z + a._z
		return cf(px, py, pz, r)
	elseif tb == "Vector3" then
		return Types.Vector3.new(
			a._r[1] * b.X + a._r[2] * b.Y + a._r[3] * b.Z + a._x,
			a._r[4] * b.X + a._r[5] * b.Y + a._r[6] * b.Z + a._y,
			a._r[7] * b.X + a._r[8] * b.Y + a._r[9] * b.Z + a._z
		)
	end
	error(`CFrame * {tb} no es válido`, 2)
end
CF.__add = function(a, b)
	return cf(a._x + b.X, a._y + b.Y, a._z + b.Z, a._r)
end
CF.__sub = function(a, b)
	return cf(a._x - b.X, a._y - b.Y, a._z - b.Z, a._r)
end
CF.__eq = function(a, b)
	return a._x == b._x and a._y == b._y and a._z == b._z
end
function cfmethods.Lerp(a, b, t)
	-- Interpolación de posición; la rotación se toma de `b` cuando t ≥ 0.5 (suficiente para probar que el código corre).
	return cf(a._x + (b._x - a._x) * t, a._y + (b._y - a._y) * t, a._z + (b._z - a._z) * t, t < 0.5 and a._r or b._r)
end
function cfmethods.Inverse(a)
	local r = a._r
	local t = { r[1], r[4], r[7], r[2], r[5], r[8], r[3], r[6], r[9] }
	return cf(
		-(t[1] * a._x + t[2] * a._y + t[3] * a._z),
		-(t[4] * a._x + t[5] * a._y + t[6] * a._z),
		-(t[7] * a._x + t[8] * a._y + t[9] * a._z),
		t
	)
end
function cfmethods.PointToWorldSpace(a, v)
	return a * v
end
Types.CFrame = {
	new = function(x, y, z)
		if x == nil then
			return cf(0, 0, 0, IDENT)
		end
		if Types.typeName(x) == "Vector3" then
			if y ~= nil and Types.typeName(y) == "Vector3" then
				return Types.CFrame.lookAt(x, y)
			end
			return cf(x.X, x.Y, x.Z, IDENT)
		end
		return cf(num(x, "CFrame.X"), num(y, "CFrame.Y"), num(z, "CFrame.Z"), IDENT)
	end,
	Angles = function(rx, ry, rz)
		local cx, sx, cy, sy, cz, sz =
			math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry), math.cos(rz), math.sin(rz)
		local mx = { 1, 0, 0, 0, cx, -sx, 0, sx, cx }
		local my = { cy, 0, sy, 0, 1, 0, -sy, 0, cy }
		local mz = { cz, -sz, 0, sz, cz, 0, 0, 0, 1 }
		return cf(0, 0, 0, matmul(matmul(mx, my), mz))
	end,
	lookAt = function(at, target, up)
		up = up or Types.Vector3.yAxis
		local look = (target - at).Unit
		local right = look:Cross(up)
		if right.Magnitude < 1e-6 then
			right = Types.Vector3.new(1, 0, 0)
		end
		right = right.Unit
		local u = right:Cross(look)
		return cf(at.X, at.Y, at.Z, { right.X, u.X, -look.X, right.Y, u.Y, -look.Y, right.Z, u.Z, -look.Z })
	end,
}
Types.CFrame.identity = Types.CFrame.new()

-- ───────────────────────────────────────────────────────────── Color3
local C3 = tagged("Color3")
local c3methods = {}
C3.__index = function(_, k)
	local m = c3methods[k]
	if m then
		return m
	end
	error(`{k} no es un miembro válido de Color3`, 2)
end
function c3methods.Lerp(a, b, t)
	return Types.Color3.new(a.R + (b.R - a.R) * t, a.G + (b.G - a.G) * t, a.B + (b.B - a.B) * t)
end
C3.__eq = function(a, b)
	return a.R == b.R and a.G == b.G and a.B == b.B
end
Types.Color3 = {
	new = function(r, g, b)
		return setmetatable(
			{ R = num(r or 0, "Color3.R"), G = num(g or 0, "Color3.G"), B = num(b or 0, "Color3.B") },
			C3
		)
	end,
	fromRGB = function(r, g, b)
		return Types.Color3.new(
			num(r or 0, "Color3.R") / 255,
			num(g or 0, "Color3.G") / 255,
			num(b or 0, "Color3.B") / 255
		)
	end,
	fromHSV = function(h, s, v)
		local i = math.floor(h * 6)
		local f = h * 6 - i
		local p, q, t = v * (1 - s), v * (1 - f * s), v * (1 - (1 - f) * s)
		local r, g, b = v, t, p
		i = i % 6
		if i == 1 then
			r, g, b = q, v, p
		elseif i == 2 then
			r, g, b = p, v, t
		elseif i == 3 then
			r, g, b = p, q, v
		elseif i == 4 then
			r, g, b = t, p, v
		elseif i == 5 then
			r, g, b = v, p, q
		end
		return Types.Color3.new(r, g, b)
	end,
}

-- ───────────────────────────────────────────────────────────── UDim / UDim2
local UD = tagged("UDim")
UD.__index = function(_, k)
	error(`{k} no es un miembro válido de UDim`, 2)
end
UD.__add = function(a, b)
	return Types.UDim.new(a.Scale + b.Scale, a.Offset + b.Offset)
end
UD.__sub = function(a, b)
	return Types.UDim.new(a.Scale - b.Scale, a.Offset - b.Offset)
end
UD.__eq = function(a, b)
	return a.Scale == b.Scale and a.Offset == b.Offset
end
Types.UDim = {
	new = function(s, o)
		return setmetatable({ Scale = num(s or 0, "UDim.Scale"), Offset = num(o or 0, "UDim.Offset") }, UD)
	end,
}

local U2 = tagged("UDim2")
U2.__index = function(self, k)
	if k == "Width" then
		return rawget(self, "X")
	elseif k == "Height" then
		return rawget(self, "Y")
	end
	error(`{k} no es un miembro válido de UDim2`, 2)
end
U2.__add = function(a, b)
	return Types.UDim2.new(
		a.X.Scale + b.X.Scale,
		a.X.Offset + b.X.Offset,
		a.Y.Scale + b.Y.Scale,
		a.Y.Offset + b.Y.Offset
	)
end
U2.__sub = function(a, b)
	return Types.UDim2.new(
		a.X.Scale - b.X.Scale,
		a.X.Offset - b.X.Offset,
		a.Y.Scale - b.Y.Scale,
		a.Y.Offset - b.Y.Offset
	)
end
U2.__eq = function(a, b)
	return a.X == b.X and a.Y == b.Y
end
Types.UDim2 = {
	new = function(xs, xo, ys, yo)
		if Types.typeName(xs) == "UDim" then
			return setmetatable({ X = xs, Y = xo }, U2)
		end
		return setmetatable({ X = Types.UDim.new(xs, xo), Y = Types.UDim.new(ys, yo) }, U2)
	end,
	fromScale = function(x, y)
		return Types.UDim2.new(x, 0, y, 0)
	end,
	fromOffset = function(x, y)
		return Types.UDim2.new(0, x, 0, y)
	end,
}

-- ───────────────────────────────────────────────────────────── rangos y secuencias
local plain = function(name)
	local mt = tagged(name)
	mt.__index = function(_, k)
		error(`{k} no es un miembro válido de {name}`, 2)
	end
	return mt
end
local NR, NS, CS, TI = plain("NumberRange"), plain("NumberSequence"), plain("ColorSequence"), plain("TweenInfo")
Types.NumberRange = {
	new = function(a, b)
		return setmetatable({ Min = num(a, "NumberRange.Min"), Max = num(b or a, "NumberRange.Max") }, NR)
	end,
}
Types.NumberSequence = {
	new = function(a, b)
		if type(a) == "number" then
			return setmetatable({ Keypoints = { { Time = 0, Value = a }, { Time = 1, Value = b or a } } }, NS)
		end
		return setmetatable({ Keypoints = a }, NS)
	end,
}
Types.ColorSequence = {
	new = function(a, b)
		if Types.typeName(a) == "Color3" then
			return setmetatable({ Keypoints = { { Time = 0, Value = a }, { Time = 1, Value = b or a } } }, CS)
		end
		return setmetatable({ Keypoints = a }, CS)
	end,
}
Types.TweenInfo = {
	new = function(time, style, dir)
		return setmetatable({ Time = time or 1, EasingStyle = style, EasingDirection = dir }, TI)
	end,
}

-- ───────────────────────────────────────────────────────────── Random (xorshift32, determinista)
Types.Random = {
	new = function(seed)
		local s = bit32.bor(math.floor(seed or 1) % 4294967296, 1)
		local self = {}
		local function step()
			s = bit32.bxor(s, bit32.lshift(s, 13))
			s = bit32.bxor(s, bit32.rshift(s, 17))
			s = bit32.bxor(s, bit32.lshift(s, 5))
			return s / 4294967296
		end
		function self.NextNumber(_, a, b)
			local r = step()
			if a then
				return a + r * ((b or a) - a)
			end
			return r
		end
		function self.NextInteger(_, a, b)
			return a + math.floor(step() * (b - a + 1))
		end
		return self
	end,
}

-- ───────────────────────────────────────────────────────────── enumeraciones: solo los nombres válidos de Roblox que usa el código
local ENUM_LISTS = {
	Material = "Plastic SmoothPlastic Neon Wood WoodPlanks Slate Concrete Granite Brick Cobblestone Metal Foil Grass Sand Marble Glass ForceField Ice Rock Fabric Pebble Basalt Ground Mud Snow Salt LeafyGrass Limestone Pavement CrackedLava Asphalt Sandstone CorrodedMetal DiamondPlate Air Water",
	PartType = "Ball Block Cylinder Wedge CornerWedge",
	MeshType = "Head Torso Wedge Sphere Cylinder FileMesh Brick Prism Pyramid ParallelRamp RightAngleRamp CornerWedge",
	Font = "Legacy Arial ArialBold SourceSans SourceSansBold SourceSansSemibold SourceSansLight SourceSansItalic Bodoni Garamond Cartoon Code Highway SciFi Arcade Fantasy Antique Gotham GothamMedium GothamSemibold GothamBold GothamBlack Ubuntu Michroma Balthazar RobotoMono Roboto SpecialElite FredokaOne Merriweather Nunito Oswald PatrickHand PermanentMarker Sarpanch TitilliumWeb Bangers Creepster DenkOne Fondamento GrenzeGotisch IndieFlower JosefinSans Jura Kalam LuckiestGuy",
	TextXAlignment = "Left Center Right",
	TextYAlignment = "Top Center Bottom",
	FillDirection = "Horizontal Vertical",
	HorizontalAlignment = "Left Center Right",
	VerticalAlignment = "Top Center Bottom",
	SortOrder = "Name Custom LayoutOrder",
	EasingStyle = "Linear Sine Back Quad Quart Quint Bounce Elastic Exponential Circular Cubic",
	EasingDirection = "In Out InOut",
	AutomaticSize = "None X Y XY",
	ZIndexBehavior = "Global Sibling",
	ApplyStrokeMode = "Contextual Border",
	ScaleType = "Stretch Slice Tile Fit Crop",
	SurfaceType = "Smooth Glue Weld Studs Inlet Universal Hinge Motor SteppingMotor SmoothNoOutlines",
	KeyCode = "E F Q R Unknown ButtonX",
	CameraType = "Fixed Watch Attach Track Follow Custom Scriptable Orbital",
	ProximityPromptExclusivity = "OnePerButton OneGlobally AlwaysShow",
	ScrollingDirection = "X Y XY",
	ResamplerMode = "Default Pixelated",
}
Types.Enum = {}
for name, list in ENUM_LISTS do
	local items = {}
	for item in string.gmatch(list, "%S+") do
		items[item] = setmetatable({ Name = item, EnumType = name }, tagged("EnumItem"))
	end
	Types.Enum[name] = setmetatable({}, {
		__tname = "Enum." .. name,
		__index = function(_, k)
			return items[k] or error(`Enum.{name}.{tostring(k)} no existe en Roblox`, 2)
		end,
	})
end
setmetatable(Types.Enum, {
	__index = function(_, k)
		error(`Enum.{tostring(k)} no está simulada (agregala a ENUM_LISTS si existe en Roblox)`, 2)
	end,
})

return Types
