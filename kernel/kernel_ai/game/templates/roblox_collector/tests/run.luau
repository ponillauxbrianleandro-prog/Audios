--!nocheck
local fs = require("@lune/fs")
local process = require("@lune/process")
local Test = require("./lib/test")

require("./logic_test")
require("./game_test")

-- Las pruebas del juego generado necesitan Content/Theme/Strings (los escribe el exportador de Kernel). En la plantilla sin exportar se omiten, y se dice.
if fs.isFile("src/shared/Content.luau") then
	require("./content_test")
	require("./server_test")
	require("./client_test")
	require("./balance_test")
	require("./preview_test")
else
	print("NOTA: plantilla sin exportar; se omiten content/server/client/balance (necesitan el contenido generado)")
end

local _, failed = Test.run()
if failed > 0 then
	process.exit(1)
end
