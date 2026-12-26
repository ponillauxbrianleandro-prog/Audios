# Comprobación por mutaciones

Una prueba que no puede fallar no prueba nada. Para saber si las garantías de Kernel (seguridad del servidor, no perder datos, el aprendizaje de paleta y el color roto) están **de verdad**
protegidas por la suite, se las rompe a propósito, una por una, y se mira si alguna prueba se queja.

## Cómo funciona (`kernel/tools/mutation_check.py`)
1. Copia el árbol (`kernel_ai/` y `tests/`) a una carpeta temporal **una sola vez** al empezar: editar el código vivo mientras corre el arnés no lo afecta.
2. Para cada mutación cambia **un** trozo de texto del código (por ejemplo, quita la comprobación del `Host`, cambia `httponly=True` por `False`, o hace que el color roto ignore la máscara).
3. Corre solo la prueba que debería vigilar esa garantía (`pytest -x`). Si falla → la mutación fue **detectada**.
4. **Control**: vuelve a correr *esa misma prueba* sobre el código sin mutar. Si también falla ahí, la mutación no demuestra nada y se marca «NO CONCLUYENTE».
5. Si la mutación **sobrevive** (la prueba pasa igual) hay dos caminos: se escribe la prueba que faltaba, o se demuestra que la mutación es **equivalente** (el comportamiento observable no cambia) y se declara.
6. Si el texto a mutar ya no está en el código, la fila figura como «NO APLICA» y hay que actualizar la tabla (para que no quede una mutación que ya no muta nada).

Uso: `python kernel/tools/mutation_check.py [nombres…] [--list] [--out resultado.json] [--python /opt/kernel-engine/venv/bin/python]` (el Python tiene que tener starlette, uvicorn y pytest).

## Resultado

**79 mutaciones: 78 detectadas, 1 equivalente declarada, 0 sobrevivientes sin explicar.** El resumen sale del arnés, no de una transcripción: la tabla de abajo se genera a partir de sus JSON.

### Servidor: acceso, origen, cabeceras, límites y datos

| Mutación | Qué se rompe | Prueba que la detecta | Estado |
|---|---|---|---|
| `host` | `if not self.lan and host not in LOCAL_HOSTS:` | test_server.py::test_rechaza_hosts_ajenos_y_pedidos_sin_cabecera_o_de_otro_origen | detectada |
| `x-kernel` | `if headers.get("x-kernel") != "1":` | test_server.py::test_rechaza_hosts_ajenos_y_pedidos_sin_cabecera_o_de_otro_origen | detectada |
| `origin` | `if origin and urlsplit(origin).netloc.lower() != headers.get("host", "` | test_server.py::test_rechaza_hosts_ajenos_y_pedidos_sin_cabecera_o_de_otro_origen | detectada |
| `options` | `if method == "OPTIONS": # nunca` | — | **equivalente declarada**: Starlette ya contesta 405 a OPTIONS en estas rutas; la guarda explícita es defensa en profundidad |
| `lan-sin-clave` | `if self.lan: ok, set_cookie` | test_server.py::test_modo_red_local_exige_la_clave | detectada |
| `bearer-cualquiera` | `if auth.lower().startswith("bearer ") and same(auth[7:].strip(), want)` | test_server.py::test_modo_red_local_exige_la_clave | detectada |
| `cookie-cualquiera` | `if k == "kernel_token" and same(v, want):` | test_server.py::test_modo_red_local_exige_la_clave | detectada |
| `token-query-cualquiera` | `if "token" in q and same(q["token"][0], want):` | test_server.py::test_modo_red_local_exige_la_clave | detectada |
| `cookie-sin-httponly` | `httponly=True,` | test_server.py::test_modo_red_local_exige_la_clave | detectada |
| `cookie-sin-samesite` | `samesite="strict",` | test_server.py::test_modo_red_local_exige_la_clave | detectada |
| `csp` | `script-src 'self';` | test_server.py::test_rechaza_hosts_ajenos_y_pedidos_sin_cabecera_o_de_otro_origen | detectada |
| `nosniff` | `(b"x-content-type-options", b"nosniff"),` | test_server.py::test_rechaza_hosts_ajenos_y_pedidos_sin_cabecera_o_de_otro_origen | detectada |
| `json-sin-limite` | `if len(raw) > limit: raise WorkspaceError("el pedido es demasiado gran` | test_server.py::test_json_enorme_o_roto_se_rechaza_con_mensaje | detectada |
| `subida-sin-limite` | `return _err(f"el archivo pesa más de {ws.settings()['max_upload_mb']} ` | test_server.py::test_archivos_que_no_son_imagen_vacios_o_enormes_se_rechazan | detectada |
| `salida-con-ruta` | `if not isinstance(name, str) or name != Path(name).name or name.starts` | test_server.py::test_las_salidas_se_piden_solo_por_nombre_simple | detectada |
| `borrar-de-verdad` | `shutil.move(str(f), str(dst / f"{cid}-{time.strftime('%Y%m%d-%H%M%S')}` | test_server.py::test_exportar_importar_y_mezclar_estilos | detectada |
| `interrumpidos` | `'interrupted'` | test_server.py::test_un_trabajo_que_corria_al_cerrarse_figura_como_interrumpido | detectada |
| `jobs-sin-latido` | `for jid in list(self._running):` | test_server.py::test_dos_procesos_comparten_la_cola_sin_pisarse | detectada |
| `jobs-nunca-interrumpe` | `"WHERE status='running' AND (heartbeat IS NULL OR heartbeat < ?)"` | test_server.py::test_un_trabajo_que_corria_al_cerrarse_figura_como_interrumpido | detectada |
| `jobs-interrumpe-lo-que-late` | `"WHERE status='running' AND (heartbeat IS NULL OR heartbeat < ?)"` | test_server.py::test_el_estilo_aprendido_de_pixel_art_pinta_pixel_art | detectada |
| `restore-pisa-lo-existente` | `if dest.exists(): kept.append(name) continue` | test_cli.py::test_copia_y_restauracion_no_pisan_nada_ni_llevan_la_clave | detectada |
| `restore-acepta-rutas-fuera` | `if home.resolve() not in dest.parents:` | test_cli.py::test_restaurar_rechaza_rutas_peligrosas_y_datos_de_una_version_futura | detectada |
| `restore-acepta-version-futura` | `if int(meta.get("schema_version", 0)) > SCHEMA_VERSION:` | test_cli.py::test_restaurar_rechaza_rutas_peligrosas_y_datos_de_una_version_futura | detectada |
| `backup-incluye-la-clave` | `rel.name in ("token", "server.json") or` | test_cli.py::test_copia_y_restauracion_no_pisan_nada_ni_llevan_la_clave | detectada |
| `backup-incluye-cache` | `skip_dirs = {"cache", "backups", "logs"}` | test_cli.py::test_copia_y_restauracion_no_pisan_nada_ni_llevan_la_clave | detectada |
| `repintar-ignora-el-modo-pixel` | `if cap.mode == "pixel": # pixel art no se pinta con trazos` | test_server.py::test_repintar_con_un_estilo_pixel_da_pixel_art_y_con_uno_pictorico_da_trazos | detectada |
| `referencia-con-ruta-interna` | `d.pop("path", None)` | test_server.py::test_miniatura_edicion_y_borrado_de_referencias | detectada |
| `preguntas-obligatorias` | `REQUIRED = ("platform", "dimension", "target")` | test_server.py::test_las_preguntas_obligatorias_son_exactamente_las_que_el_plan_exige | detectada |

### CLI, actualización, servicio y MCP

| Mutación | Qué se rompe | Prueba que la detecta | Estado |
|---|---|---|---|
| `update-con-cambios-locales` | `if dirty: warn(` | test_cli.py::test_actualizar_el_codigo_con_git_hace_copia_trae_lo_nuevo_y_conserva_los_datos | detectada |
| `update-sin-copia-previa` | `bk = make_backup() say(f"Copia previa de tus datos: {bk}")` | test_cli.py::test_actualizar_el_codigo_con_git_hace_copia_trae_lo_nuevo_y_conserva_los_datos | detectada |
| `update-sin-ff-only` | `run("pull", "--ff-only")` | test_cli.py::test_actualizar_el_codigo_con_git_hace_copia_trae_lo_nuevo_y_conserva_los_datos | detectada |
| `update-sin-pull-igual-actualiza` | `if not a.pull: say(` | test_cli.py::test_actualizar_el_codigo_con_git_hace_copia_trae_lo_nuevo_y_conserva_los_datos | detectada |
| `serve-segunda-copia` | `if _alive(info): say(f"Kernel ya está corriendo` | test_cli.py::test_modo_segundo_plano_arranca_responde_no_se_duplica_y_se_cierra | detectada |
| `servicio-lan-siempre` | `if lan: cmd.append("--lan")` | test_cli.py::test_arranque_automatico_genera_el_texto_de_cada_sistema | detectada |
| `mcp-ofrece-borrar` | `@tool("kernel_cancel_job"` | test_mcp.py::test_catalogo_de_herramientas_es_coherente_y_no_ofrece_borrar | detectada |
| `mcp-sin-validar-argumentos` | `_validate(args if args is not None else {}, t["inputSchema"])` | test_mcp.py::test_argumentos_invalidos_vuelven_como_error_de_la_herramienta | detectada |
| `mcp-stdout-sucio` | `if stdout is None: sys.stdout = sys.stderr # ningún print suelto puede` | test_mcp.py::test_un_print_suelto_dentro_de_una_herramienta_no_ensucia_el_canal_del_protocolo | detectada |
| `mcp-error-de-uso-como-protocolo` | `except UserError as e: return {"content": [_text(str(e))], "isError": ` | test_mcp.py::test_argumentos_invalidos_vuelven_como_error_de_la_herramienta | detectada |

### Traer estilos de una carpeta o de una rama de git

| Mutación | Qué se rompe | Prueba que la detecta | Estado |
|---|---|---|---|
| `git-acepta-http` | `if parts.scheme != "https":` | test_importer.py::test_direcciones_peligrosas_o_raras_se_rechazan_antes_de_llamar_a_git[http://github.com/a/b-https://] | detectada |
| `git-acepta-usuario-y-clave` | `if "@" in parts.netloc or parts.username or parts.password:` | test_importer.py::test_direcciones_peligrosas_o_raras_se_rechazan_antes_de_llamar_a_git[https://usuario:clave@github.com/a/b-usuario ni clave] | detectada |
| `git-acepta-otro-puerto` | `if port not in (None, 443):` | test_importer.py::test_direcciones_peligrosas_o_raras_se_rechazan_antes_de_llamar_a_git[https://github.com:22/a/b-443] | detectada |
| `git-acepta-maquinas-locales` | `def _public_host(host: str) -> None:` | test_importer.py::test_direcciones_peligrosas_o_raras_se_rechazan_antes_de_llamar_a_git[https://localhost/a/b-local] | detectada |
| `git-acepta-nombres-numericos` | `(not es_ip and not _TLD_RX.fullmatch(h.rsplit(".", 1)[-1] if "." in h ` | test_importer.py::test_direcciones_peligrosas_o_raras_se_rechazan_antes_de_llamar_a_git[https://2130706433/a/b-local] | detectada |
| `git-acepta-ramas-raras` | `if not _REF_RX.fullmatch(ref) or ".." in ref or ref.endswith(("/", ".l` | test_importer.py::test_nombres_de_rama_y_de_carpeta | detectada |
| `git-acepta-enlaces-simbolicos` | `mode not in ("100644", "100755")` | test_importer.py::test_importar_una_rama_trae_solo_estilos_y_no_ejecuta_nada | detectada |
| `git-sin-tope-de-tamano` | `elif not size.isdigit() or int(size) > MAX_FILE_BYTES:` | test_importer.py::test_importar_una_rama_trae_solo_estilos_y_no_ejecuta_nada | detectada |
| `git-sin-tope-de-archivos` | `elif len(found) >= MAX_FILES:` | test_importer.py::test_el_tope_de_archivos_y_el_avance | detectada |
| `git-deja-restos` | `shutil.rmtree(tmp, ignore_errors=True)` | test_importer.py::test_importar_una_rama_trae_solo_estilos_y_no_ejecuta_nada | detectada |
| `importa-cualquier-txt` | `FILE_RX = re.compile(r"\.kernel-?style(\.(txt|json))?$", re.I)` | test_importer.py::test_una_carpeta_importa_solo_archivos_de_estilo_y_lista_lo_que_falla | detectada |
| `carpeta-sigue-enlaces` | `if f.is_symlink() or not f.is_file():` | test_importer.py::test_una_carpeta_importa_solo_archivos_de_estilo_y_lista_lo_que_falla | detectada |
| `carpeta-recorre-ocultas` | `if not d.startswith(".") and depth < MAX_DEPTH` | test_importer.py::test_una_carpeta_importa_solo_archivos_de_estilo_y_lista_lo_que_falla | detectada |
| `carpeta-sin-tope-de-profundidad` | `and depth < MAX_DEPTH and not (Path(dirpath) / d).is_symlink()` | test_importer.py::test_una_carpeta_importa_solo_archivos_de_estilo_y_lista_lo_que_falla | detectada |
| `mcp-importa-dos-fuentes-a-la-vez` | `if len(given) != 1:` | test_importer.py::test_la_herramienta_mcp_importa_de_carpeta_y_de_rama | detectada |

Además, a mano y con el navegador real (esa prueba es lenta y no entra en el arnés), se rompió la tarjeta «Traer estilos» de la interfaz de dos maneras: sin dibujar las filas de error y armando el nombre del estilo como HTML. Las dos las detectó el paso «traer estilos de una rama de git…» de `tests/ui/ui_check.mjs`.

### Interfaz web (pruebas estáticas)

| Mutación | Qué se rompe | Prueba que la detecta | Estado |
|---|---|---|---|
| `ui-clave-solo-en-espanol` | `"common.cancel": "Cancel",` | test_ui_static.py::test_los_dos_idiomas_tienen_las_mismas_claves_y_marcadores | detectada |
| `ui-marcador-perdido` | `"tray.n_running": "Jobs: {n} running"` | test_ui_static.py::test_los_dos_idiomas_tienen_las_mismas_claves_y_marcadores | detectada |
| `ui-clave-inexistente` | `t("common.save")` | test_ui_static.py::test_toda_clave_que_usa_el_codigo_existe_y_no_sobran | detectada |
| `ui-clave-sin-uso` | `t("metric.grid")` | test_ui_static.py::test_toda_clave_que_usa_el_codigo_existe_y_no_sobran | detectada |
| `ui-texto-sin-traducir` | `"common.cancel": "Cancel"` | test_ui_static.py::test_los_dos_idiomas_tienen_las_mismas_claves_y_marcadores | detectada |
| `ui-innerhtml` | `else if (k === "text") el.textContent = v;` | test_ui_static.py::test_el_codigo_de_la_interfaz_no_usa_construcciones_peligrosas[HTML armado con texto] | detectada |
| `ui-eval` | `export function toast(` | test_ui_static.py::test_el_codigo_de_la_interfaz_no_usa_construcciones_peligrosas[c\xf3digo armado con texto] | detectada |
| `ui-clave-en-localstorage` | `export function toast(` | test_ui_static.py::test_el_codigo_de_la_interfaz_no_usa_construcciones_peligrosas[guardar claves en el navegador] | detectada |
| `ui-script-en-linea` | `</body>` | test_ui_static.py::test_index_no_trae_scripts_ni_estilos_en_linea_y_referencia_archivos_que_existen | detectada |
| `ui-estilo-en-linea` | `<html lang="es">` | test_ui_static.py::test_el_codigo_de_la_interfaz_no_usa_construcciones_peligrosas[estilo en l\xednea (la CSP lo bloquea)] | detectada |
| `ui-icono-inexistente` | `/ui/icons/icon-192.png` | test_ui_static.py::test_manifiesto_e_iconos | detectada |
| `ui-sin-icono-maskable` | `"purpose": "maskable"` | test_ui_static.py::test_manifiesto_e_iconos | detectada |
| `ui-service-worker-toca-api` | `url.pathname.startsWith("/api/") \|\|` | test_ui_static.py::test_manifiesto_e_iconos | detectada |
| `ui-contraste-claro` | `--muted: #5f594e;` | test_ui_static.py::test_contraste_de_texto_wcag_aa[claro] | detectada |
| `ui-contraste-oscuro` | `--muted: #a8a698;` | test_ui_static.py::test_contraste_de_texto_wcag_aa[oscuro] | detectada |
| `ui-tema-auto-distinto` | `--line: #3a3c47;` | test_ui_static.py::test_el_tema_automatico_oscuro_es_igual_al_oscuro | detectada |

### Núcleo artístico: acentos de paleta y color roto

| Mutación | Qué se rompe | Prueba que la detecta | Estado |
|---|---|---|---|
| `acentos-sin-piso-de-ruido` | `far = d > max(min_de, 2.0 * float(np.percentile(d, 75)))` | test_vision.py::test_palette_accents_do_not_invent_colors_where_there_are_none | detectada |
| `acentos-sin-valor` | `extreme = far & ~vivid & ((lab[:, 0] > hi + value_gap) \| (lab[:, 0] <` | test_vision.py::test_value_accents_catch_the_light_and_dark_notes_the_area_palette_misses | detectada |
| `acentos-definen-el-papel` | `base = [p for p in pal if not p.get("accent")] or pal` | test_vision.py::test_value_accents_catch_the_light_and_dark_notes_the_area_palette_misses | detectada |
| `capsula-pixel-con-acentos` | `if mode == "pixel" and c.get("accent"):` | test_artistic.py::test_accents_stay_out_of_pixel_art_palettes_and_out_of_the_paper_color | detectada |
| `papel-desde-un-acento` | `if p["L"] > 0.85 and not p.get("accent")]` | test_artistic.py::test_paper_color_ignores_accent_lights_but_takes_a_real_light_background | detectada |
| `mezcla-con-acento-de-peso-cero` | `if c.get("accent") and c["weight"] > 0)` | test_artistic.py::test_capsule_blend_interpolates | detectada |
| `color-roto-sin-tope` | `dev *= np.minimum(1.0, (24.0 * amount) / np.maximum(n_de, 1e-6))` | test_artistic.py::test_broken_color_adds_detail_within_a_cap_and_keeps_the_rest_untouched | detectada |
| `color-roto-ignora-la-mascara` | `res = np.where(m, res, img)` | test_artistic.py::test_broken_color_adds_detail_within_a_cap_and_keeps_the_rest_untouched | detectada |
| `color-roto-dos-veces` | `if do_bg and amount_bg > 0 and isinstance(bg, np.ndarray)` | test_artistic.py::test_a_textured_style_paints_a_richer_backdrop_and_a_painted_backdrop_is_not_broken_twice | detectada |
| `riqueza-ignora-el-modo` | `if cap.mode not in ("painterly", "smooth"):` | test_artistic.py::test_texture_richness_comes_from_the_measured_flat_fraction_and_the_mode | detectada |

## Lo que esto encontró (y lo que arregló)
- Una prueba de las preguntas de plataforma **no podía fallar** (afirmaba algo siempre cierto): se reescribió y se comprobó con una mutación.
- La prueba de latido entre procesos era **inestable** (dependía de relojes de pared): se endureció con tiempos explícitos y quedó detectando `jobs-sin-latido` y `jobs-nunca-interrumpe`.
- Un texto de prueba viejo ya no coincidía con el código (la fila figuraba «NO APLICA»): se actualizó.
- **Un error del propio arnés**: el id de una prueba parametrizada puede llevar espacios dentro de los corchetes y se cortaba en el primero; el control fallaba y 4 mutaciones de la interfaz salieron «NO CONCLUYENTE» sin serlo.
  Se corrigió el análisis del id, se volvió a correr y las 4 salieron **detectadas**.
- Mientras se escribían las pruebas del color roto aparecieron **aserciones vacías** mías (`... or True`): se detectaron al revisarlas con la regla «¿puede fallar?» y se reemplazaron por comprobaciones reales (por ejemplo, el orden de profundidad de los árboles y las flores).

## Equivalente declarada
- `options`: la guarda explícita contra el método `OPTIONS` es defensa en profundidad; Starlette ya contesta 405 a `OPTIONS` en estas rutas, así que quitarla no cambia nada observable. No se fuerza una prueba para ese caso.

## Lo que NO cubre
- Son mutaciones **escogidas a mano** (las garantías que más importan); no es un generador automático de todas las mutaciones posibles.
- No incluye mutaciones al nivel del navegador (solo las pruebas estáticas de la interfaz y la corrida real de Playwright, que se mira aparte).
- No mide la **calidad artística** del pintado ni del aprendizaje de estilos: eso se evalúa con las métricas de B0 y T2 (que además muestran las malas).
- Que una mutación se detecte significa que *esa* prueba la vigila; no prueba que no haya errores en el resto del código.

