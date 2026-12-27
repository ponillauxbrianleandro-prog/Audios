--!nocheck
-- Equilibrio de la economía: un jugador-robot juega la partida REAL (servidor, mundo y reglas, dentro del runtime simulado) con tres estilos de compra
-- y se comprueba el ritmo: primeros minutos, duración de cada partida entre renacimientos, cuándo se abre cada zona y que los compañeros importen.
--
-- ES UN MODELO, NO UNA MEDICIÓN CON PERSONAS. El robot no duda ni se distrae (una persona real tarda más), no usa misiones, códigos ni regalo diario,
-- y su forma de comprar es una suposición; por eso se miden tres estilos y los límites son anchos. Sirve para detectar economías rotas (colapsos,
-- muros, tiempos muertos, zonas que nunca se usan), no para prometer cuántos minutos jugará alguien.
local Test = require("./lib/test")
local Bot = require("./lib/bot")

local MIN = 60

-- Tres estilos de jugador: «planificador» (compra lo que antes se paga solo según un modelo de ingresos), «ansioso» (gasta apenas puede)
-- y «ahorrador» (junta para la próxima zona antes de gastar en lo chico).
local STYLES = {
	planner = { planner = true, minutes = 240, rebirths = 3 },
	eager = { eager = true, saveFrac = 0.35, minutes = 300, rebirths = 5 },
	saver = { eager = false, upShare = 0.04, hatchCap = 8, saveFrac = 0.15, minutes = 300, rebirths = 4 },
}
local ORDER = { "planner", "eager", "saver" }

local cache = {}
local function play(name)
	if not cache[name] then
		cache[name] = Bot.play(STYLES[name])
	end
	return cache[name]
end

local function fmt(seconds)
	return string.format("%.1f min", seconds / MIN)
end

-- ───────────────────────────────────────────────────────────── comprobaciones (funciones puras sobre un resultado; devuelven la lista de problemas)
-- limits: { maxHatch2 (s), maxGap25 (s) }
local function earlyProblems(res, limits)
	local out = {}
	local t = res.t
	if not t.firstSale or t.firstSale > 45 then
		table.insert(out, "la primera venta tarda " .. tostring(t.firstSale) .. " s (máximo 45)")
	end
	if not t.firstUpgrade or t.firstUpgrade > 90 then
		table.insert(out, "la primera mejora tarda " .. tostring(t.firstUpgrade) .. " s (máximo 90)")
	end
	if not t.hatch1 or t.hatch1 > 20 then
		table.insert(out, "el primer huevo (el boleto de bienvenida) tarda " .. tostring(t.hatch1) .. " s (máximo 20)")
	end
	if not t.hatch2 or t.hatch2 > limits.maxHatch2 then
		table.insert(
			out,
			"el primer huevo pagado tarda " .. tostring(t.hatch2) .. " s (máximo " .. limits.maxHatch2 .. ")"
		)
	end
	local gap, at = Bot.maxGap(res, 0, 25 * MIN)
	if gap > limits.maxGap25 then
		table.insert(
			out,
			string.format(
				"%d s sin comprar nada en los primeros 25 min (a los %d s; máximo %d)",
				gap,
				at,
				limits.maxGap25
			)
		)
	end
	return out
end

local function runProblems(res, wanted)
	local out = {}
	local lengths = Bot.runLengths(res)
	if #lengths < wanted then
		table.insert(out, `solo se llegó a {#lengths} renacimientos de {wanted} dentro del tiempo simulado`)
	end
	for i, len in lengths do
		local lo, hi = i == 1 and 15 or 10, i == 1 and 50 or 90
		if len < lo * MIN or len > hi * MIN then
			table.insert(out, `la partida {i} dura {fmt(len)} (esperado entre {lo} y {hi} min)`)
		end
		if i > 1 then
			local ratio = len / lengths[i - 1]
			if ratio < 0.4 then
				table.insert(out, `colapso: la partida {i} dura {string.format("%.0f", ratio * 100)} % de la anterior`)
			elseif ratio > 3 then
				table.insert(out, `muro: la partida {i} dura {string.format("%.1f", ratio)} veces la anterior`)
			end
		end
	end
	return out
end

local function zoneProblems(res)
	local out = {}
	local ends = {}
	for _, run in res.runs do
		table.insert(ends, run.at)
	end
	local function within(name, from, to, label)
		local t = res.t[name]
		if not t then
			table.insert(out, label .. ": nunca se compró")
		elseif t < from or t > to then
			table.insert(
				out,
				`{label}: se compró a los {fmt(t)}, fuera de la partida esperada ({fmt(from)}–{fmt(to)})`
			)
		end
	end
	if #ends >= 1 then
		within("zone_caves_r0", 0, ends[1], "2.ª zona en la 1.ª partida")
	end
	if #ends >= 2 then
		within("zone_peaks_r1", ends[1], ends[2], "3.ª zona en la 2.ª partida")
	end
	if #ends >= 3 then
		local t = res.t["zone_isles_r2"] or res.t["zone_isles_r3"]
		if not t then
			table.insert(out, "4.ª zona: nunca se compró antes de la 4.ª partida")
		end
	end
	return out
end

local function companionProblems(res)
	local out = {}
	local first, third = res.runs[1], res.runs[3]
	if first and first.wispMult < 2 then
		table.insert(
			out,
			string.format("los compañeros casi no se notan al primer renacimiento (×%.1f)", first.wispMult)
		)
	end
	if third and third.wispMult < 8 then
		table.insert(
			out,
			string.format("los compañeros siguen sin importar al tercer renacimiento (×%.1f)", third.wispMult)
		)
	end
	for _, run in res.runs do
		if run.wispMult > 600 then
			table.insert(
				out,
				string.format("los compañeros se disparan (×%.0f en el renacimiento %d)", run.wispMult, run.n)
			)
		end
	end
	return out
end

local function assertNone(list, label)
	Test.eq(#list, 0, label .. ": " .. table.concat(list, "; "))
end

local LIMITS = {
	planner = { maxHatch2 = 300, maxGap25 = 180 },
	eager = { maxHatch2 = 300, maxGap25 = 180 },
	saver = { maxHatch2 = 900, maxGap25 = 600 },
}

-- ───────────────────────────────────────────────────────────── casos
Test.case(
	"Equilibrio (modelo): los primeros minutos — primera venta, primera mejora, boleto de bienvenida, primer huevo pagado y sin tiempos muertos",
	function()
		for _, name in ORDER do
			local res = play(name)
			local t = res.t
			print(
				string.format(
					"  [%s] 1.ª venta %ds · 1.ª mejora %ds · huevo gratis %ds · 1.er huevo pagado %ds · mayor espera entre compras (25 min) %ds",
					name,
					t.firstSale or -1,
					t.firstUpgrade or -1,
					t.hatch1 or -1,
					t.hatch2 or -1,
					(Bot.maxGap(res, 0, 25 * MIN))
				)
			)
			assertNone(earlyProblems(res, LIMITS[name]), name)
		end
	end
)

Test.case(
	"Equilibrio (modelo): ritmo de renacimientos — cada partida dura lo esperado, sin colapso ni muro",
	function()
		for _, name in ORDER do
			local res = play(name)
			local parts = {}
			for _, len in Bot.runLengths(res) do
				table.insert(parts, fmt(len))
			end
			print(string.format("  [%s] partidas: %s", name, table.concat(parts, " · ")))
			assertNone(runProblems(res, STYLES[name].rebirths), name)
		end
	end
)

Test.case(
	"Equilibrio (modelo): las zonas se abren cuando corresponde (2.ª en la 1.ª partida, 3.ª en la 2.ª, 4.ª antes de la 4.ª)",
	function()
		for _, name in ORDER do
			local res = play(name)
			local parts = {}
			for key, t in res.t do
				if string.sub(key, 1, 5) == "zone_" then
					table.insert(parts, { key = key, t = t })
				end
			end
			table.sort(parts, function(a, b)
				return a.t < b.t
			end)
			local text = {}
			for i = 1, math.min(#parts, 6) do
				table.insert(text, parts[i].key .. "=" .. fmt(parts[i].t))
			end
			print(string.format("  [%s] zonas: %s", name, table.concat(text, " · ")))
			assertNone(zoneProblems(res), name)
		end
	end
)

Test.case(
	"Equilibrio (modelo): los compañeros importan (se notan en el primer renacimiento) y no se disparan",
	function()
		for _, name in ORDER do
			local res = play(name)
			local parts = {}
			for _, run in res.runs do
				table.insert(parts, string.format("×%.1f", run.wispMult))
			end
			print(
				string.format(
					"  [%s] multiplicador de compañeros al renacer: %s · huevos abiertos %d · fusiones %d",
					name,
					table.concat(parts, " · "),
					res.hatched,
					res.fused
				)
			)
			assertNone(companionProblems(res), name)
		end
	end
)

Test.case(
	"Equilibrio (modelo): sensibilidad — arrancar la partida en otro punto del ciclo de eventos no cambia el ritmo más de un tercio",
	function()
		local base = Bot.runLengths(play("eager"))[1]
		for _, shift in { 300, 700, 1100 } do
			local res =
				Bot.play({ eager = true, saveFrac = 0.35, minutes = 120, rebirths = 1, epoch = 1_700_000_000 + shift })
			local len = Bot.runLengths(res)[1]
			Test.truthy(len, "terminó la primera partida con el reloj desplazado " .. shift .. " s")
			local ratio = len / base
			print(
				string.format(
					"  [eager, reloj +%ds] 1.ª partida %s (%.0f %% de la base)",
					shift,
					fmt(len),
					ratio * 100
				)
			)
			Test.truthy(
				ratio > 0.67 and ratio < 1.5,
				`la partida cambia demasiado con el reloj: {fmt(len)} contra {fmt(base)}`
			)
		end
	end
)

Test.case(
	"Equilibrio (modelo): variantes — con otro boleto inicial y sin boleto el ritmo es de la misma magnitud",
	function()
		local base = Bot.runLengths(play("eager"))[1]
		for _, tickets in { 0, 3 } do
			local res = Bot.play({
				eager = true,
				saveFrac = 0.35,
				minutes = 120,
				rebirths = 1,
				profile = function(p)
					p.tickets = tickets
				end,
			})
			local len = Bot.runLengths(res)[1]
			Test.truthy(len, "terminó la primera partida con " .. tickets .. " boletos")
			print(string.format("  [eager, %d boletos] 1.ª partida %s", tickets, fmt(len)))
			Test.truthy(
				len / base > 0.6 and len / base < 1.6,
				`{tickets} boletos cambian demasiado el ritmo: {fmt(len)} contra {fmt(base)}`
			)
		end
	end
)

-- Controles negativos: un medidor que no puede fallar no prueba nada.
Test.case(
	"Equilibrio (control negativo): un jugador parado no progresa y una economía regalada o rota sí es detectada por las mismas comprobaciones",
	function()
		local idle = Bot.play({ idle = true, minutes = 10 })
		Test.eq(idle.final.lifetime, 0, "un jugador parado no gana monedas")
		Test.eq(idle.t.firstSale, nil, "un jugador parado no vende")
		Test.truthy(#earlyProblems(idle, LIMITS.eager) > 0, "las comprobaciones de arranque detectan al jugador parado")

		-- economía regalada: empieza con muchísimas monedas → el primer renacimiento llega en minutos y rompe el ritmo
		local rich = Bot.play({
			eager = true,
			saveFrac = 0.35,
			minutes = 60,
			rebirths = 2,
			profile = function(p)
				p.coins = 5e8
			end,
		})
		local problems = runProblems(rich, 2)
		Test.truthy(
			#problems > 0,
			"las comprobaciones de ritmo detectan una economía regalada (partidas: "
				.. table.concat(
					(function()
						local t = {}
						for _, len in Bot.runLengths(rich) do
							table.insert(t, fmt(len))
						end
						return t
					end)(),
					", "
				)
				.. ")"
		)
		print("  (control) con 500 M de regalo: " .. table.concat(problems, "; "))

		-- compañeros que no importan: un resultado inventado con multiplicador 1 tiene que ser rechazado
		local fake = { runs = { { wispMult = 1.0, n = 1 }, { wispMult = 1.0, n = 2 }, { wispMult = 1.0, n = 3 } } }
		Test.truthy(
			#companionProblems(fake) >= 2,
			"las comprobaciones de compañeros detectan multiplicadores que no se notan"
		)
		local huge = { runs = { { wispMult = 5000, n = 1 } } }
		Test.truthy(#companionProblems(huge) >= 1, "…y los que se disparan")
		-- zonas que nunca se usan
		Test.truthy(
			#zoneProblems({ t = {}, runs = { { at = 600 }, { at = 1200 }, { at = 1800 } } }) >= 3,
			"las comprobaciones de zonas detectan zonas que nunca se compran"
		)
	end
)
