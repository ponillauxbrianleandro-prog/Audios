<!-- generado por traspaso/herramientas/indice_docs.py: no se edita a mano (se regenera; `--check` falla si quedó viejo) -->
# Índice de documentos largos

Un chat nuevo ya arranca con ≈ 80 mil tokens. **No leas estos documentos enteros**: abrí solo el tramo que necesitás con `Read` (`offset` = primera línea, `limit` = cantidad de líneas; se muestran abajo). Tokens estimados a 2.15 bytes por token. Solo se listan los documentos de 12 KB o más; los demás se leen enteros. Para ir directo a uno: `grep -n '^## ' traspaso/INDICE_DOCS.md` da la línea de cada documento dentro de este índice.

## `kernel/docs/ESTADO_0.4.md` — 80 391 B, 230 líneas, ≈37,4k tokens

Diario del EJECUTOR («Kernel 0.4 Réplica»): tabla de puertas G0–G7 (sección «Puertas») y, por auditoría, las cifras de cada vuelta. Cronológico: lo último vale más que lo primero; el «Informe parcial 0.4, ronda 1» resume la ronda 1.

| Líneas | Tokens | Sección |
|---|---|---|
| 9–23 | ≈2,4k | Puertas |
| 24–30 | ≈700 | Lo que el usuario ya decidió (no se vuelve a preguntar) |
| 31–35 | ≈450 | Medidas de partida (26/12/2026, código de ese día) |
| 36–42 | ≈790 | Qué se reutiliza (y dónde mirar primero) |
| 43–51 | ≈1,1k | Pruebas y empaquetado |
| 52–59 | ≈390 | Pendientes heredados de 0.3 (no bloquean G1) |
| 60–74 | ≈2,7k | Cierre de G0 |
| 75–79 | ≈800 | Auditoría del padre (07:50 UTC) — y lo que se hizo con ella |
| 80–84 | ≈590 | Integración en la app (adelanto de G7, 26/12/2026) |
| 85–87 | ≈360 | G3b — intento de bajar los trazos finos (medido, sin mejora) |
| 88–97 | ≈2,0k | G3 — correcciones de la auditoría del padre (26/12/2026, tarde) |
| 98–100 | ≈420 | test_ui — causa del «flaky» (encontrada y corregida) |
| 101–103 | ≈90 | CI de 818417c (26/12/2026) |
| 104–114 | ≈1,5k | G4 — Resultado 2 (pixel): vaquera re-vestida (26/12/2026) |
| 115–117 | ≈70 | CI de 818417c — resultado final |
| 118–127 | ≈1,3k | G5 — poses y animación por deformación de trazos (26/12/2026) |
| 128–130 | ≈330 | G4 (resto) — estilo pintado medido sobre partes + volumen |
| 131–141 | ≈2,0k | G6 — cuerpo → ropa → pincel sólido (26/12/2026, primera vuelta) |
| 142–147 | ≈600 | G6/G7 — integración en la app (26/12/2026) |
| 148–153 | ≈650 | G7 — versión 0.4.0, migración y pantallas (26/12/2026) |
| 154–162 | ≈1,7k | Auditoría del padre (26/12/2026) — qué queda ABIERTO (no se cierra por números lo que no se v… |
| 163–172 | ≈2,2k | G4 Resultado 2 pixel — segunda vuelta tras la auditoría (26/12/2026, tarde) |
| 173–182 | ≈1,8k | Auditoría del padre 15:57 (26/12/2026) — respuesta |
| 183–188 | ≈1,1k | Resultado 2 con el SOLDADO y con la REALISTA (pedido del padre 17:14) — intento, NO entregable |
| 189–191 | ≈690 | R2 SOLDADO — segunda vía: vestir EN SU LUGAR (padre 17:22) |
| 192–200 | ≈1,8k | Swap (personaje X, estilo Y pintado) — parcial, a nivel de imagen (padre 17:22, punto 3) |
| 201–230 | ≈8,6k | Informe parcial 0.4, ronda 1 (NO es el cierre: se reescribe al final; resumen honesto, el det… |

## `kernel/docs/RONDA2_PADRE.md` — 80 054 B, 401 líneas, ≈37,2k tokens

Diario del PADRE (ronda 2): §1 qué se pidió, §2 módulos nuevos, §3.a–§3.k una sección por paquete de trabajo (con cifras buenas y malas), §4–§7 cierre.

| Líneas | Tokens | Sección |
|---|---|---|
| 7–10 | ≈270 | 1. Por qué existe |
| 11–30 | ≈2,8k | 2. Qué hay (módulos NUEVOS; no se tocó ningún archivo del chat «Réplica» salvo lo de §6) |
| 31–331 | ≈28,3k | 3. Resultado medido (soldado → «explorador»), `demo/replica/resultado2/filas/` |
| 51–68 | ≈1,1k | ↳ 3.b El mismo personaje en 3D: cuerpo → ropa → pincel (`soldado_nuevo_3d_vistas.png`, `soldado… |
| 69–97 | ≈2,5k | ↳ 3.c Prendas OBSERVADAS de los originales (`character/solid/observadas.py`, `demo/replica/soli… |
| 98–129 | ≈2,5k | ↳ 3.d 3D de imágenes PINTADAS: la realista (`character/solid/pintadas.py`, `demo/replica/solido… |
| 130–188 | ≈6,4k | ↳ 3.e R2 de una imagen PINTADA: la realista con ropa y equipo nuevos (`style/ropa_pintada.py`, … |
| 189–193 | ≈540 | ↳ 3.f Repetí el repro de «Mobile oscuro» del chat «Réplica» (`demo/replica/godot/repro_mobile/`) |
| 194–242 | ≈4,3k | ↳ 3.g Verdad de cuerpo: el costado del 3D medido contra una malla humana real (`character/solid… |
| 243–270 | ≈3,5k | ↳ 3.h Medí el perfil antropométrico del hijo y lo que NO se traslada a los dibujos (`verdad.med… |
| 271–282 | ≈1,3k | ↳ 3.i El modo «nuevo» de la app deja de rechazar al soldado (`resultado2_filas.vestir_imagen_fi… |
| 283–292 | ≈1,1k | ↳ 3.j Una carrera real en la prueba de la interfaz (`tests/ui/ui_check.mjs`, el paso de «Réplic… |
| 293–331 | ≈4,1k | ↳ 3.k El Resultado 2 de la VAQUERA por filas: la «caballera» (`style/armario_armadura.py`, `dem… |
| 332–344 | ≈2,0k | 4. Lo que NO está bien (se dice, no se esconde) |
| 345–384 | ≈1,4k | 5. Cómo se usa |
| 385–396 | ≈1,5k | 6. Cambios fuera de los módulos nuevos |
| 397–401 | ≈760 | 7. Qué sigue (paquetes del padre) |

## `kernel/CLAUDE_DEV.md` — 32 897 B, 196 líneas, ≈15,3k tokens

Guía de desarrollo de Kernel: datos del usuario y migraciones (§1), cómo empezar (§2), mapa del código (§3), servidor, MCP, pruebas.

| Líneas | Tokens | Sección |
|---|---|---|
| 8–47 | ≈1,2k | 1. Regla de oro: los datos de la persona no se tocan |
| 38–47 | ≈390 | ↳ Cambiar el formato de los datos (migraciones) |
| 48–62 | ≈540 | 2. Empezar |
| 63–134 | ≈7,2k | 3. Mapa del código (`kernel/kernel_ai/`) |
| 86–103 | ≈1,8k | ↳ 3.1 Juegos de Godot (2D, 3D, híbrido): cómo se arma y cómo se prueba |
| 104–115 | ≈1,0k | ↳ 3.2 «Estudio» (el modo anterior de Mis personajes): entrenar, poses, 3D y escenarios |
| 116–134 | ≈2,3k | ↳ 3.3 «Obra nueva» (0.3): maniquí, taller y la garantía de no copiar |
| 135–149 | ≈630 | 4. Cómo me conecto a Kernel (Claude) |
| 150–164 | ≈1,0k | 5. Invariantes de seguridad (hay pruebas que los rompen a propósito: `tests/test_server.py`) |
| 165–183 | ≈2,1k | 6. Pruebas y evidencia |
| 184–196 | ≈2,3k | 7. Próximas mejoras medidas (lo que todavía no iguala: se dice con números y se sigue mejoran… |

## `kernel/docs/PLAN_0.4_REPLICA.md` — 24 132 B, 145 líneas, ≈11,2k tokens

Plan aprobado por el usuario el 26/12/2026: propósito, procedimiento, puertas. Se lee por sección solo si hay que decidir algo de alcance.

| Líneas | Tokens | Sección |
|---|---|---|
| 7–145 | ≈10,8k | Plan: Kernel 0.4 «Réplica» — que salga idéntico, sin techos, y seguir en un chat nuevo |
| 9–27 | ≈1,2k | 1. Contexto |
| 28–39 | ≈690 | 2. Propósito y reglas (van a `CLAUDE.md`; rigen para `engine/`, `kernel/` y `demo/`) |
| 40–103 | ≈5,9k | 3. Diseño |
| 42–59 | ≈1,4k | ↳ 3.1 Réplica: silueta → partes → volumen → detalle, y entrenar hasta igualar |
| 60–68 | ≈530 | ↳ 3.2 «Idéntico», medido (Resultado 1: mismo personaje, misma pose, mismo todo, desde cero y co… |
| 69–74 | ≈970 | ↳ 3.3 Estilo ≠ personaje ≠ escenario, y Resultado 2 |
| 75–80 | ≈490 | ↳ 3.4 Otras poses y ángulos |
| 81–87 | ≈880 | ↳ 3.5 3D y 3D+2D: Cuerpo → Ropa → Pincel |
| 88–92 | ≈770 | ↳ 3.6 Buscar y aprender sin parar |
| 93–97 | ≈610 | ↳ 3.7 Sin techos: qué se cambia |
| 98–103 | ≈330 | ↳ 3.8 Lo que sigo sin hacer (con motivo) |
| 104–124 | ≈1,4k | 4. Orden de trabajo y puertas (aviso en cada una con imágenes, **sin APK**) |
| 125–129 | ≈510 | 5. Archivos críticos y reutilización |
| 130–137 | ≈510 | 6. Verificación |
| 138–145 | ≈520 | 7. Riesgos honestos (lo que se mide y se sigue mejorando) |

## `engine/docs/KNOWN_ISSUES.md` — 21 988 B, 108 líneas, ≈10,2k tokens

Problemas conocidos del motor (Godot, Blender, audio) y próximas mejoras.

| Líneas | Tokens | Sección |
|---|---|---|
| 3–50 | ≈4,3k | Entorno |
| 51–60 | ≈1,4k | Herramientas |
| 61–70 | ≈710 | Calidad (qué NO se mide) |
| 71–79 | ≈710 | Cinemática T1 («tiempo detenido») |
| 80–91 | ≈1,5k | Juegos de Godot que arma Kernel (2D, 3D, híbrido: `kernel/kernel_ai/game/godot_project.py`) |
| 92–108 | ≈1,5k | La aplicación Kernel: entrega y plataformas (`kernel/packaging/`) |

## `engine/docs/INSTALL_LOG.md` — 18 266 B, 83 líneas, ≈8,5k tokens

Bitácora de instalación del motor (versiones, SHA-256, tiempos).

| Líneas | Tokens | Sección |
|---|---|---|

## `kernel/docs/MUTATIONS.md` — 17 914 B, 142 líneas, ≈8,3k tokens

Mutantes de las pruebas: qué se rompió a propósito y qué prueba lo mató. Solo para agregar pruebas.

| Líneas | Tokens | Sección |
|---|---|---|
| 6–15 | ≈590 | Cómo funciona (`kernel/tools/mutation_check.py`) |
| 16–125 | ≈6,7k | Resultado |
| 20–52 | ≈2,1k | ↳ Servidor: acceso, origen, cabeceras, límites y datos |
| 53–67 | ≈870 | ↳ CLI, actualización, servicio y MCP |
| 68–89 | ≈1,5k | ↳ Traer estilos de una carpeta o de una rama de git |
| 90–110 | ≈1,1k | ↳ Interfaz web (pruebas estáticas) |
| 111–125 | ≈920 | ↳ Núcleo artístico: acentos de paleta y color roto |
| 126–133 | ≈510 | Lo que esto encontró (y lo que arregló) |
| 134–136 | ≈120 | Equivalente declarada |
| 137–142 | ≈270 | Lo que NO cubre |

## `traspaso/PROCEDIMIENTOS.md` — 14 117 B, 46 líneas, ≈6,6k tokens

(sin descripción: agregala en `DESCRIPCION` de indice_docs.py)

| Líneas | Tokens | Sección |
|---|---|---|
| 5–13 | ≈1,5k | 1. CI y empujes |
| 14–21 | ≈1,2k | 2. Pruebas locales |
| 22–28 | ≈890 | 3. Medir y auditar |
| 29–33 | ≈650 | 4. Android |
| 34–36 | ≈260 | 5. El PR y el cuerpo |
| 37–43 | ≈1,5k | 6. Trabajar de a dos chats sin llenar el contexto |
| 44–46 | ≈350 | 7. Lo que les hizo perder tiempo (para no repetirlo) |

## `kernel/docs/AUDITORIA_0.3.md` — 13 264 B, 144 líneas, ≈6,2k tokens

Auditoría de la versión 0.3 (antecedente).

| Líneas | Tokens | Sección |
|---|---|---|
| 7–18 | ≈560 | 1. Qué estaba mal en 0.2 (reproducido con las tres imágenes) |
| 19–33 | ≈560 | 2. Cómo es 0.3 por dentro |
| 34–100 | ≈3,1k | 3. Inventario por área |
| 38–45 | ≈480 | ↳ Ver y entender una imagen |
| 46–58 | ≈810 | ↳ Dibujar desde cero |
| 59–66 | ≈370 | ↳ Mover y animar |
| 67–72 | ≈150 | ↳ Cambiar e inventar |
| 73–79 | ≈330 | ↳ Autopiloto y conocimiento |
| 80–83 | ≈140 | ↳ Juegos, 3D y plataformas |
| 84–92 | ≈370 | ↳ Servidor, interfaz, MCP y CLI |
| 93–100 | ≈320 | ↳ Android |
| 101–118 | ≈630 | 4. El buscador, verificado de verdad |
| 119–129 | ≈390 | 5. Qué se cambió o se sacó, y por qué |
| 130–138 | ≈540 | 6. Lo que NO hace Kernel 0.3 (y no promete) |
| 139–144 | ≈180 | 7. Cómo comprobar todo |

## `engine/docs/QA_REPORT.md` — 12 911 B, 55 líneas, ≈6,0k tokens

Informe de `engine verify` (lo regenera el comando).

| Líneas | Tokens | Sección |
|---|---|---|

## `traspaso/DECISIONES.md` — 12 428 B, 49 líneas, ≈5,8k tokens

(sin descripción: agregala en `DESCRIPCION` de indice_docs.py)

| Líneas | Tokens | Sección |
|---|---|---|
| 9–15 | ≈880 | 1. Sello «repetido sin la imagen» → un solo camino: `kernel_ai/aislado.py` (ya integrado) |
| 16–21 | ≈770 | 2. Resultado 2 en pixel art → «por filas» (padre) como camino por defecto; «en su lugar» (eje… |
| 22–27 | ≈860 | 3. Resultado 2 de la imagen pintada (realista) → `style/ropa_pintada.py` (padre); el swap por… |
| 28–30 | ≈340 | 4. Prendas observadas de los originales → `character/solid/observadas.py` (padre) |
| 31–33 | ≈220 | 5. 3D de imágenes pintadas → `character/solid/pintadas.py` (padre) |
| 34–38 | ≈930 | 6. Perfil 3D por defecto → **ABIERTO** (hoy `capas.construir(perfil="inflado")`) |
| 39–41 | ≈310 | 7. Poses de la imagen pintada → **ABIERTO** (`character/replica/pose.py`) |
| 42–44 | ≈230 | 8. «Mobile oscuro» del GLB → **NO CONFIRMADO** |
| 45–47 | ≈220 | 9. CI, empujes y entrega |
| 48–49 | ≈260 | 10. Scripts de medición sueltos |

## `kernel/docs/TRASPASO_PADRE.md` — 12 190 B, 31 líneas, ≈5,7k tokens

Traspaso del padre: reglas del usuario, CI y empujes, pendientes con su porqué (§3), lo medido del sello en Android (§3.1).

| Líneas | Tokens | Sección |
|---|---|---|
| 5–11 | ≈640 | 1. Reglas del usuario que hay que seguir tal cual |
| 12–17 | ≈750 | 2. CI y empujes (lo que cuesta aprender de nuevo) |
| 18–29 | ≈3,8k | 3. Pendientes, por prioridad |
| 30–31 | ≈140 | 4. Lo que sigue abierto del lado del ejecutor (de su `TRASPASO.md`) |
