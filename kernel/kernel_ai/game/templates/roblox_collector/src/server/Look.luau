--!nonstrict
-- Aplica la iluminación del tema al servicio Lighting: propiedades base más Atmosphere, Bloom, ColorCorrection y SunRays.
local Look = {}

local function rgb(c)
	return Color3.fromRGB(c[1], c[2], c[3])
end

-- Crea (o reutiliza) un efecto hijo de Lighting y le asigna las propiedades indicadas.
local function effect(lighting, className: string, props)
	local inst = lighting:FindFirstChildOfClass(className)
	if not inst then
		inst = Instance.new(className)
		inst.Parent = lighting
	end
	for key, value in props do
		if type(value) == "table" then
			inst[key] = rgb(value)
		else
			inst[key] = value
		end
	end
	return inst
end

function Look.apply(lighting, theme)
	local l = theme.lighting
	lighting.ClockTime = l.ClockTime
	lighting.Brightness = l.Brightness
	lighting.Ambient = rgb(l.Ambient)
	lighting.OutdoorAmbient = rgb(l.OutdoorAmbient)
	lighting.ColorShift_Top = rgb(l.ColorShift_Top)
	lighting.ExposureCompensation = l.ExposureCompensation
	lighting.EnvironmentDiffuseScale = l.EnvironmentDiffuseScale
	lighting.EnvironmentSpecularScale = l.EnvironmentSpecularScale
	lighting.GlobalShadows = true
	effect(lighting, "Atmosphere", l.Atmosphere)
	effect(lighting, "BloomEffect", l.Bloom)
	effect(lighting, "ColorCorrectionEffect", l.ColorCorrection)
	effect(lighting, "SunRaysEffect", l.SunRays)
end

return Look
