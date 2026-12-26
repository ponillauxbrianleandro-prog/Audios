--!nonstrict
-- Contrato de los pedidos del cliente al servidor: nombres, campos y tipos. El servidor NUNCA confía en lo que manda el cliente:
-- cada pedido se limpia contra este esquema (solo campos declarados, números finitos y enteros, textos cortos).
local Util = require(script.Parent.Util)

local Remotes = {}

Remotes.ACTIONS = {
	state = {},
	sell = {},
	buy = { id = "string" },
	hatch = { egg = "string", count = "integer" },
	equip = { id = "string" },
	unequip = { id = "string" },
	autoequip = {},
	fuse = { kind = "string", tier = "integer" },
	rebirth = {},
	zone = { id = "string" },
	daily = {},
	quest = { index = "integer" },
	code = { code = "string" },
}

local MAX_TEXT = 48

function Remotes.validate(action: any, args: any): ({ [string]: any }?, string?)
	if type(action) ~= "string" then
		return nil, "bad_action"
	end
	local schema = Remotes.ACTIONS[action]
	if not schema then
		return nil, "unknown_action"
	end
	if args ~= nil and type(args) ~= "table" then
		return nil, "bad_args"
	end
	args = args or {}
	local clean = {}
	for field, kind in schema do
		local v = args[field]
		if kind == "string" then
			if type(v) ~= "string" or #v == 0 or #v > MAX_TEXT then
				return nil, "bad_args"
			end
			clean[field] = v
		else
			if not Util.isFinite(v) or v ~= math.floor(v) or math.abs(v) > 1e6 then
				return nil, "bad_args"
			end
			clean[field] = v
		end
	end
	return clean, nil
end

return Remotes
