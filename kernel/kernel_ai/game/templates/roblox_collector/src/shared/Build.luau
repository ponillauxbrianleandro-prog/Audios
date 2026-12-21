--!nonstrict
-- Constructor de piezas decorativas compartido por el mundo y los modelos de compañeros.
local Build = {}

function Build.rgb(c)
	return Color3.fromRGB(c[1], c[2], c[3])
end

-- Pieza anclada y sin colisión por defecto. Una «bola» no uniforme (elipsoide) se hace con una malla esférica sobre un bloque,
-- porque una pieza Ball de Roblox se mantiene esférica.
function Build.part(parent, name, size, cframe, color, material, shape, extra)
	local p = Instance.new("Part")
	p.Name = name
	p.Anchored = true
	p.CanCollide = false
	p.CanTouch = false
	p.CanQuery = false
	p.CastShadow = true
	p.Size = size
	p.CFrame = cframe
	p.Color = Build.rgb(color)
	p.Material = material or Enum.Material.SmoothPlastic
	if shape == Enum.PartType.Ball and (math.abs(size.X - size.Y) > 0.02 or math.abs(size.Y - size.Z) > 0.02) then
		local mesh = Instance.new("SpecialMesh")
		mesh.MeshType = Enum.MeshType.Sphere
		mesh.Parent = p
	elseif shape then
		p.Shape = shape
	end
	if extra then
		for k, v in extra do
			p[k] = v
		end
	end
	p.Parent = parent
	return p
end

return Build
