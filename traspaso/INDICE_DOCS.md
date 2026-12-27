<!-- generado por traspaso/herramientas/indice_docs.py: no se edita a mano (se regenera; `--check` falla si quedó viejo) -->
# Índice de documentos largos

Un chat nuevo ya arranca con ≈ 80 mil tokens. **No leas estos documentos enteros**: abrí solo el tramo que necesitás con `Read` (`offset` = primera línea, `limit` = cantidad de líneas; se muestran abajo). Tokens estimados a 3.6 bytes por token. Solo se listan los documentos de 12 KB o más; los demás se leen enteros. Para ir directo a uno: `grep -n '^## ' traspaso/INDICE_DOCS.md` da la línea de cada documento dentro de este índice.

## `kernel/docs/ESTADO_0.4.md` — 80 391 B, 230 líneas, ≈22,3k tokens

Diario del EJECUTOR («Kernel 0.4 Réplica»): tabla de puertas G0–G7 (sección «Puertas») y, por auditoría, las cifras de cada vuelta. Cronológico: lo último vale más que lo primero; el «Informe parcial 0.4, ronda 1» resume la ronda 1.

| Líneas | Tokens | Sección |
|---|---|---|
| 9–23 | ≈1,4k | Puertas |
| 24–30 | ≈420 | Lo que el usuario ya decidió (no se vuelve a preguntar) |
| 31–35 | ≈270 | Medidas de partida (26/12/2026, código de ese día) |
| 36–42 | ≈470 | Qué se reutiliza (y dónde mirar primero) |
| 43–51 | ≈640 | Pruebas y empaquetado |
| 52–59 | ≈230 | Pendientes heredados de 0.3 (no bloquean G1) |
| 60–74 | ≈1,6k | Cierre de G0 |
| 75–79 | ≈480 | Auditoría del padre (07:50 UTC) — y lo que se hizo con ella |
| 80–84 | ≈350 | Integración en la app (adelanto de G7, 26/12/2026) |
| 85–87 | ≈210 | G3b — intento de bajar los trazos finos (medido, sin mejora) |
| 88–97 | ≈1,2k | G3 — correcciones de la auditoría del padre (26/12/2026, tarde) |
| 98–100 | ≈250 | test_ui — causa del «flaky» (encontrada y corregida) |
| 101–103 | ≈50 | CI de 818417c (26/12/2026) |
| 104–114 | ≈910 | G4 — Resultado 2 (pixel): vaquera re-vestida (26/12/2026) |
| 115–117 | ≈40 | CI de 818417c — resultado final |
| 118–127 | ≈810 | G5 — poses y animación por deformación de trazos (26/12/2026) |
| 128–130 | ≈200 | G4 (resto) — estilo pintado medido sobre partes + volumen |
| 131–141 | ≈1,2k | G6 — cuerpo → ropa → pincel sólido (26/12/2026, primera vuelta) |
| 142–147 | ≈360 | G6/G7 — integración en la app (26/12/2026) |
| 148–153 | ≈390 | G7 — versión 0.4.0, migración y pantallas (26/12/2026) |
| 154–162 | ≈1,0k | Auditoría del padre (26/12/2026) — qué queda ABIERTO (no se cierra por números lo que no se v… |
| 163–172 | ≈1,3k | G4 Resultado 2 pixel — segunda vuelta tras la auditoría (26/12/2026, tarde) |
| 173–182 | ≈1,1k | Auditoría del padre 15:57 (26/12/2026) — respuesta |
| 183–188 | ≈650 | Resultado 2 con el SOLDADO y con la REALISTA (pedido del padre 17:14) — intento, NO entregable |
| 189–191 | ≈410 | R2 SOLDADO — segunda vía: vestir EN SU LUGAR (padre 17:22) |
| 192–200 | ≈1,0k | Swap (personaje X, estilo Y pintado) — parcial, a nivel de imagen (padre 17:22, punto 3) |
| 201–230 | ≈5,1k | Informe parcial 0.4, ronda 1 (NO es el cierre: se reescribe al final; resumen honesto, el det… |

## `kernel/docs/RONDA2_PADRE.md` — 80 054 B, 401 líneas, ≈22,2k tokens

Diario del PADRE (ronda 2): §1 qué se pidió, §2 módulos nuevos, §3.a–§3.k una sección por paquete de trabajo (con cifras buenas y malas), §4–§7 cierre.

| Líneas | Tokens | Sección |
|---|---|---|
| 7–10 | ≈160 | 1. Por qué existe |
| 11–30 | ≈1,7k | 2. Qué hay (módulos NUEVOS; no se tocó ningún archivo del chat «Réplica» salvo lo de §6) |
| 31–331 | ≈16,9k | 3. Resultado medido (soldado → «explorador»), `demo/replica/resultado2/filas/` |
| 51–68 | ≈670 | ↳ 3.b El mismo personaje en 3D: cuerpo → ropa → pincel (`soldado_nuevo_3d_vistas.png`, `soldado… |
| 69–97 | ≈1,5k | ↳ 3.c Prendas OBSERVADAS de los originales (`character/solid/observadas.py`, `demo/replica/soli… |
| 98–129 | ≈1,5k | ↳ 3.d 3D de imágenes PINTADAS: la realista (`character/solid/pintadas.py`, `demo/replica/solido… |
| 130–188 | ≈3,8k | ↳ 3.e R2 de una imagen PINTADA: la realista con ropa y equipo nuevos (`style/ropa_pintada.py`, … |
| 189–193 | ≈330 | ↳ 3.f Repetí el repro de «Mobile oscuro» del chat «Réplica» (`demo/replica/godot/repro_mobile/`) |
| 194–242 | ≈2,6k | ↳ 3.g Verdad de cuerpo: el costado del 3D medido contra una malla humana real (`character/solid… |
| 243–270 | ≈2,1k | ↳ 3.h Medí el perfil antropométrico del hijo y lo que NO se traslada a los dibujos (`verdad.med… |
| 271–282 | ≈800 | ↳ 3.i El modo «nuevo» de la app deja de rechazar al soldado (`resultado2_filas.vestir_imagen_fi… |
| 283–292 | ≈640 | ↳ 3.j Una carrera real en la prueba de la interfaz (`tests/ui/ui_check.mjs`, el paso de «Réplic… |
| 293–331 | ≈2,5k | ↳ 3.k El Resultado 2 de la VAQUERA por filas: la «caballera» (`style/armario_armadura.py`, `dem… |
| 332–344 | ≈1,2k | 4. Lo que NO está bien (se dice, no se esconde) |
| 345–384 | ≈850 | 5. Cómo se usa |
| 385–396 | ≈910 | 6. Cambios fuera de los módulos nuevos |
| 397–401 | ≈450 | 7. Qué sigue (paquetes del padre) |

## `kernel/CLAUDE_DEV.md` — 32 897 B, 196 líneas, ≈9,1k tokens

Guía de desarrollo de Kernel: datos del usuario y migraciones (§1), cómo empezar (§2), mapa del código (§3), servidor, MCP, pruebas.

| Líneas | Tokens | Sección |
|---|---|---|
| 8–47 | ≈740 | 1. Regla de oro: los datos de la persona no se tocan |
| 38–47 | ≈230 | ↳ Cambiar el formato de los datos (migraciones) |
| 48–62 | ≈320 | 2. Empezar |
| 63–134 | ≈4,3k | 3. Mapa del código (`kernel/kernel_ai/`) |
| 86–103 | ≈1,1k | ↳ 3.1 Juegos de Godot (2D, 3D, híbrido): cómo se arma y cómo se prueba |
| 104–115 | ≈600 | ↳ 3.2 «Estudio» (el modo anterior de Mis personajes): entrenar, poses, 3D y escenarios |
| 116–134 | ≈1,4k | ↳ 3.3 «Obra nueva» (0.3): maniquí, taller y la garantía de no copiar |
| 135–149 | ≈370 | 4. Cómo me conecto a Kernel (Claude) |
| 150–164 | ≈620 | 5. Invariantes de seguridad (hay pruebas que los rompen a propósito: `tests/test_server.py`) |
| 165–183 | ≈1,3k | 6. Pruebas y evidencia |
| 184–196 | ≈1,4k | 7. Próximas mejoras medidas (lo que todavía no iguala: se dice con números y se sigue mejoran… |

## `kernel/docs/PLAN_0.4_REPLICA.md` — 24 131 B, 145 líneas, ≈6,7k tokens

Plan aprobado por el usuario el 26/12/2026: propósito, procedimiento, puertas. Se lee por sección solo si hay que decidir algo de alcance.

| Líneas | Tokens | Sección |
|---|---|---|
| 7–145 | ≈6,5k | Plan: Kernel 0.4 «Réplica» — que salga idéntico, sin techos, y seguir en un chat nuevo |
| 9–27 | ≈730 | 1. Contexto |
| 28–39 | ≈410 | 2. Propósito y reglas (van a `CLAUDE.md`; rigen para `engine/`, `kernel/` y `demo/`) |
| 40–103 | ≈3,6k | 3. Diseño |
| 42–59 | ≈810 | ↳ 3.1 Réplica: silueta → partes → volumen → detalle, y entrenar hasta igualar |
| 60–68 | ≈320 | ↳ 3.2 «Idéntico», medido (Resultado 1: mismo personaje, misma pose, mismo todo, desde cero y co… |
| 69–74 | ≈580 | ↳ 3.3 Estilo ≠ personaje ≠ escenario, y Resultado 2 |
| 75–80 | ≈300 | ↳ 3.4 Otras poses y ángulos |
| 81–87 | ≈530 | ↳ 3.5 3D y 3D+2D: Cuerpo → Ropa → Pincel |
| 88–92 | ≈460 | ↳ 3.6 Buscar y aprender sin parar |
| 93–97 | ≈370 | ↳ 3.7 Sin techos: qué se cambia |
| 98–103 | ≈200 | ↳ 3.8 Lo que sigo sin hacer (con motivo) |
| 104–124 | ≈830 | 4. Orden de trabajo y puertas (aviso en cada una con imágenes, **sin APK**) |
| 125–129 | ≈300 | 5. Archivos críticos y reutilización |
| 130–137 | ≈310 | 6. Verificación |
| 138–145 | ≈310 | 7. Riesgos honestos (lo que se mide y se sigue mejorando) |

## `engine/docs/KNOWN_ISSUES.md` — 21 988 B, 108 líneas, ≈6,1k tokens

Problemas conocidos del motor (Godot, Blender, audio) y próximas mejoras.

| Líneas | Tokens | Sección |
|---|---|---|
| 3–50 | ≈2,6k | Entorno |
| 51–60 | ≈810 | Herramientas |
| 61–70 | ≈430 | Calidad (qué NO se mide) |
| 71–79 | ≈420 | Cinemática T1 («tiempo detenido») |
| 80–91 | ≈910 | Juegos de Godot que arma Kernel (2D, 3D, híbrido: `kernel/kernel_ai/game/godot_project.py`) |
| 92–108 | ≈910 | La aplicación Kernel: entrega y plataformas (`kernel/packaging/`) |

## `engine/docs/INSTALL_LOG.md` — 18 266 B, 83 líneas, ≈5,1k tokens

Bitácora de instalación del motor (versiones, SHA-256, tiempos).

| Líneas | Tokens | Sección |
|---|---|---|

## `kernel/docs/MUTATIONS.md` — 17 914 B, 142 líneas, ≈5,0k tokens

Mutantes de las pruebas: qué se rompió a propósito y qué prueba lo mató. Solo para agregar pruebas.

| Líneas | Tokens | Sección |
|---|---|---|
| 6–15 | ≈350 | Cómo funciona (`kernel/tools/mutation_check.py`) |
| 16–125 | ≈4,0k | Resultado |
| 20–52 | ≈1,3k | ↳ Servidor: acceso, origen, cabeceras, límites y datos |
| 53–67 | ≈520 | ↳ CLI, actualización, servicio y MCP |
| 68–89 | ≈910 | ↳ Traer estilos de una carpeta o de una rama de git |
| 90–110 | ≈680 | ↳ Interfaz web (pruebas estáticas) |
| 111–125 | ≈550 | ↳ Núcleo artístico: acentos de paleta y color roto |
| 126–133 | ≈300 | Lo que esto encontró (y lo que arregló) |
| 134–136 | ≈70 | Equivalente declarada |
| 137–142 | ≈160 | Lo que NO cubre |

## `kernel/docs/AUDITORIA_0.3.md` — 13 264 B, 144 líneas, ≈3,7k tokens

Auditoría de la versión 0.3 (antecedente).

| Líneas | Tokens | Sección |
|---|---|---|
| 7–18 | ≈330 | 1. Qué estaba mal en 0.2 (reproducido con las tres imágenes) |
| 19–33 | ≈330 | 2. Cómo es 0.3 por dentro |
| 34–100 | ≈1,8k | 3. Inventario por área |
| 38–45 | ≈280 | ↳ Ver y entender una imagen |
| 46–58 | ≈480 | ↳ Dibujar desde cero |
| 59–66 | ≈220 | ↳ Mover y animar |
| 67–72 | ≈90 | ↳ Cambiar e inventar |
| 73–79 | ≈200 | ↳ Autopiloto y conocimiento |
| 80–83 | ≈80 | ↳ Juegos, 3D y plataformas |
| 84–92 | ≈220 | ↳ Servidor, interfaz, MCP y CLI |
| 93–100 | ≈190 | ↳ Android |
| 101–118 | ≈380 | 4. El buscador, verificado de verdad |
| 119–129 | ≈230 | 5. Qué se cambió o se sacó, y por qué |
| 130–138 | ≈320 | 6. Lo que NO hace Kernel 0.3 (y no promete) |
| 139–144 | ≈110 | 7. Cómo comprobar todo |

## `engine/docs/QA_REPORT.md` — 12 911 B, 55 líneas, ≈3,6k tokens

Informe de `engine verify` (lo regenera el comando).

| Líneas | Tokens | Sección |
|---|---|---|

## `kernel/docs/TRASPASO_PADRE.md` — 12 188 B, 31 líneas, ≈3,4k tokens

Traspaso del padre: reglas del usuario, CI y empujes, pendientes con su porqué (§3), lo medido del sello en Android (§3.1).

| Líneas | Tokens | Sección |
|---|---|---|
| 5–11 | ≈380 | 1. Reglas del usuario que hay que seguir tal cual |
| 12–17 | ≈450 | 2. CI y empujes (lo que cuesta aprender de nuevo) |
| 18–29 | ≈2,3k | 3. Pendientes, por prioridad |
| 30–31 | ≈80 | 4. Lo que sigue abierto del lado del ejecutor (de su `TRASPASO.md`) |
