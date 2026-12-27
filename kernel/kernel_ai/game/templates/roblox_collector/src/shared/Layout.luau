--!nonstrict
-- Trazado del mundo (puro y determinista): centro con la linterna, islas-zona en anillo, puentes, motas y adornos.
-- Las coordenadas son (x, z) en studs; la altura la decide el constructor del mundo.
local Util = require(script.Parent.Util)

local Layout = {}

local HUB_RADIUS = 30
local RING = 150

function Layout.build(content, seed: number)
	local r = Util.rng(seed)
	local n = #content.zones
	local out = { hub = { x = 0, z = 0, radius = HUB_RADIUS }, zones = {}, order = {}, bridges = {} }
	for i, zone in content.zones do
		local angle = (i - 1) / n * math.pi * 2 + math.pi / n
		local radius = 52 + 4 * ((i - 1) % 3)
		local cx, cz = math.cos(angle) * RING, math.sin(angle) * RING
		local z = { id = zone.id, x = cx, z = cz, radius = radius, angle = angle, motes = {}, props = {} }
		local tries = 0
		while #z.motes < content.motes.perZone and tries < 4000 do
			tries += 1
			local a, d = r() * math.pi * 2, math.sqrt(r()) * (radius - 6)
			local x, y = cx + math.cos(a) * d, cz + math.sin(a) * d
			local ok = true
			for _, m in z.motes do
				if (m.x - x) ^ 2 + (m.z - y) ^ 2 < 36 then
					ok = false
					break
				end
			end
			if ok then
				table.insert(z.motes, { id = string.format("%s_%02d", zone.id, #z.motes + 1), x = x, z = y })
			end
		end
		local kinds = content.zones[i].props
		tries = 0
		while #z.props < content.motes.propsPerZone and tries < 4000 do
			tries += 1
			local a, d = r() * math.pi * 2, math.sqrt(r()) * (radius - 4)
			local x, y = cx + math.cos(a) * d, cz + math.sin(a) * d
			local ok = true
			for _, m in z.motes do
				if (m.x - x) ^ 2 + (m.z - y) ^ 2 < 25 then
					ok = false
					break
				end
			end
			for _, q in z.props do
				if (q.x - x) ^ 2 + (q.z - y) ^ 2 < 30 then
					ok = false
					break
				end
			end
			if ok then
				table.insert(z.props, {
					kind = kinds[1 + math.floor(r() * #kinds)],
					x = x,
					z = y,
					scale = 0.8 + r() * 0.9,
					rot = r() * 360,
				})
			end
		end
		out.zones[zone.id] = z
		table.insert(out.order, zone.id)
		table.insert(out.bridges, {
			from = { x = math.cos(angle) * HUB_RADIUS, z = math.sin(angle) * HUB_RADIUS },
			to = { x = math.cos(angle) * (RING - radius), z = math.sin(angle) * (RING - radius) },
		})
	end
	return out
end

function Layout.distance(a, b): number
	return math.sqrt((a.x - b.x) ^ 2 + (a.z - b.z) ^ 2)
end

return Layout
