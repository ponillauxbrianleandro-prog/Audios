--!nocheck
local process = require("@lune/process")
local Test = require("./lib/test")

require("./economy_test")
require("./server_test")

local _, failed = Test.run()
if failed > 0 then
	process.exit(1)
end
