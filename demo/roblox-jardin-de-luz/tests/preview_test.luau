--!nocheck
-- El volcado del mundo (tests/lib/dump.luau) alimenta las vistas previas: tiene que ser completo, finito y serializable.
local serde = require("@lune/serde")
local Test = require("./lib/test")
local Boot = require("./lib/boot")
local Dump = require("./lib/dump")

local function finite(n)
	return type(n) == "number" and n == n and n ~= math.huge and n ~= -math.huge
end

Test.case(
	"Volcado del mundo: piezas finitas con giro ortonormal, colores 0–255, luces y una galería con todos los compañeros",
	function()
		local b = Boot.new({})
		Dump.gallery(b)
		local d = Dump.world(b)
		Test.eq(d.format, "kernel-world-dump/1", "formato")
		Test.eq(d.game, b.Content.title, "título del juego")
		Test.truthy(#d.parts > 300, "el volcado no está vacío (" .. #d.parts .. " piezas)")
		Test.truthy(#d.lights >= 6, "luces: farol, cristales y compañeros (" .. #d.lights .. ")")
		local shapes = { Block = 0, Ball = 0, Cylinder = 0 }
		for _, p in d.parts do
			Test.truthy(shapes[p.s] ~= nil, "forma conocida: " .. tostring(p.s) .. " en " .. p.p)
			shapes[p.s] += 1
			for _, v in { p.z[1], p.z[2], p.z[3], p.t[1], p.t[2], p.t[3], p.a } do
				Test.truthy(finite(v), "número finito en " .. p.p)
			end
			for _, v in p.c do
				Test.truthy(finite(v) and v >= 0 and v <= 255 and v == math.floor(v), "color 0–255 entero en " .. p.p)
			end
			Test.eq(#p.r, 9, "matriz de giro de 9 números en " .. p.p)
			-- las filas de una matriz de rotación miden 1 y son perpendiculares entre sí
			for i = 0, 2 do
				local row = { p.r[i * 3 + 1], p.r[i * 3 + 2], p.r[i * 3 + 3] }
				Test.near(row[1] ^ 2 + row[2] ^ 2 + row[3] ^ 2, 1, 0.01, "fila " .. i .. " unitaria en " .. p.p)
			end
			Test.near(
				p.r[1] * p.r[4] + p.r[2] * p.r[5] + p.r[3] * p.r[6],
				0,
				0.01,
				"filas 1 y 2 perpendiculares en " .. p.p
			)
		end
		Test.truthy(shapes.Block > 0 and shapes.Ball > 0 and shapes.Cylinder > 0, "hay bloques, bolas y cilindros")
		-- galería: un modelo por compañero (todos distintos) y la fila de niveles
		local seen, models = {}, 0
		for _, p in d.parts do
			local id = p.p:match("^Gallery%.([^%.]+)%.")
			if id and not seen[id] then
				seen[id] = true
				models += 1
			end
		end
		Test.eq(models, #b.Content.wisps, "un modelo por compañero en la galería")
		local tiers = 0
		for _, p in d.parts do
			if p.p:match("^GalleryTiers%.[^%.]+%.Halo2?$") then
				tiers += 1
			end
		end
		Test.eq(tiers, 3, "el nivel 2 tiene un halo y el nivel 3 tiene dos")
		-- serializable: sin NaN ni infinitos (serde los convertiría en null y la vista previa quedaría rota)
		local text = serde.encode("json", d)
		local back = serde.decode("json", text)
		Test.eq(#back.parts, #d.parts, "ida y vuelta por JSON")
	end
)

-- Los ojos tienen que asomar del cuerpo: el centro de cada ojo queda sobre la superficie del elipsoide del cuerpo o afuera (antes, con un cuerpo grande la cara quedaba enterrada).
Test.case("Compañeros: la cara asoma del cuerpo en todos los tamaños y el modelo crece parejo", function()
	local b = Boot.new({ server = false })
	local CFrame = b.world.globals.CFrame
	local WispModel = b.L.shared("WispModel")
	local sizes = {}
	for _, def in b.Content.wisps do
		local model = WispModel.build(def, 1, CFrame.new(0, 0, 0), b.world.workspace)
		local body = model:FindFirstChild("Body")
		local a, h, c = body.Size.X / 2, body.Size.Y / 2, body.Size.Z / 2
		for i = 1, 2 do
			local eye = model:FindFirstChild("Eye" .. i)
			local p = eye.Position - body.Position
			local inside = (p.X / a) ^ 2 + (p.Y / h) ^ 2 + (p.Z / c) ^ 2
			Test.truthy(
				inside >= 0.8,
				string.format(
					"el ojo %d de %s está enterrado (%.2f del radio, tamaño %.2f)",
					i,
					def.id,
					inside,
					def.genome.size
				)
			)
		end
		sizes[#sizes + 1] = def.genome.size
		-- el ojo crece junto con el cuerpo
		local eye = model:FindFirstChild("Eye1")
		Test.near(eye.Size.Y / body.Size.Y, 0.34 / (0.92 * 1.6 * 0.9), 0.02, "proporción del ojo en " .. def.id)
		model:Destroy()
	end
	table.sort(sizes)
	Test.truthy(
		sizes[#sizes] - sizes[1] > 0.15,
		"control: hay compañeros de tamaños bien distintos (si todos midieran igual esta prueba no distinguiría nada)"
	)
end)
