--!nocheck
-- Mini marco de pruebas para Lune: registra casos, los ejecuta con pcall y resume.
local Test = {}

local cases: { { name: string, fn: () -> () } } = {}

function Test.case(name: string, fn: () -> ())
	table.insert(cases, { name = name, fn = fn })
end

function Test.eq(actual: any, expected: any, label: string?)
	if actual ~= expected then
		error(`{label or "eq"}: esperado {tostring(expected)}, obtenido {tostring(actual)}`, 2)
	end
end

function Test.near(actual: number, expected: number, tol: number, label: string?)
	if math.abs(actual - expected) > tol then
		error(`{label or "near"}: esperado {expected} ± {tol}, obtenido {actual}`, 2)
	end
end

function Test.truthy(value: any, label: string?)
	if not value then
		error(`{label or "truthy"}: valor falso`, 2)
	end
end

-- Ejecuta todo; devuelve (pasadas, falladas) e imprime una línea por caso.
function Test.run(): (number, number)
	local passed, failed = 0, 0
	for _, case in cases do
		local ok, err = pcall(case.fn)
		if ok then
			passed += 1
			print(`PASS {case.name}`)
		else
			failed += 1
			print(`FAIL {case.name}: {tostring(err)}`)
		end
	end
	print(`RESULT passed={passed} failed={failed}`)
	return passed, failed
end

return Test
