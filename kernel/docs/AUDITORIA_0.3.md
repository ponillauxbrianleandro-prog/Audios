# Auditoría de Kernel 0.3

Qué hace cada parte de la aplicación, si anda de verdad (y con qué evidencia), y qué se hizo con ella en 0.3: se deja, se cambia o se saca.
Se escribió leyendo el código (113 archivos de Python, ≈ 31 000 líneas, más la interfaz web y la app de Android), corriendo las tres imágenes del pedido que
disparó esta versión y corriendo la batería de pruebas (≈ 900 rápidas). Todo lo que dice «medido» salió de una corrida real; lo que no se pudo medir está dicho.

## 1. Qué estaba mal en 0.2 (reproducido con las tres imágenes)

| Imagen | Lo que hacía 0.2 |
|---|---|
| Vaquera pixel art | «Desde cero» = copia al 97,6 % de parecido (20 003 pinceladas sobre TU imagen). «Otra pose» = piezas recortadas de tus píxeles; la animación eran esas piezas girando rígidas. |
| Mujer realista con revolver | «Desde cero» = copia al 95,4 % **incluido el baño**; el recorte se llevó el lavatorio; esqueleto mal puesto; «agacharse» la descuartizaba; avisaba «el fondo tiene mucho detalle: revisá el recorte» (se lee como rechazo). |
| Soldado + logo | Lo clasificó como **escenario** (no personaje): trató el «29» y los íconos como paisaje y devolvió una versión nocturna; no hizo pose ni animación. |

Causas de raíz: (1) `character/puppet.py` mueve píxeles de tu imagen; (2) `reconstruct.py` mira tu imagen en cada trazo y su nota es el «% de parecido», o sea premia copiar;
(3) `cutout.py` + `library.classify` dejaban entrar al logo y al lavatorio y mandaban a «escenario» si el fondo no era liso; (4) poses solo 2D en pantalla, sin apoyo de pies;
(5) la interfaz cambiaba la cara por defecto y «contaba» cambios que no se veían.

## 2. Cómo es 0.3 por dentro

```
imagen(es) → seeing/parsing (separa personaje de logos, números, íconos, fondo; lo parte en cuerpo/ropa/pelo/objeto)
          → fit (MIDE colores, prendas, proporciones, qué mira) → FICHA DE DISEÑO (≤ 8 KB, sin píxeles)
          → planner (qué hacer, con o sin pedido) → mannequin.render(ficha, pose, vista)  ← el generador NO recibe la imagen
          → estilizador (pixel art / pintado) → obra con todas sus pinceladas guardadas → animación → variantes / personaje nuevo
```

**Garantía anti-recorte por construcción** (no por detector de parecido, que probé y no sirve: el recorte movido puntúa MÁS bajo que una pintura independiente):
`kernel_ai/character/mannequin/guard.py` + `tests/test_mannequin.py` + `tests/test_atelier.py` prueban tres cosas, cada una con un control negativo que tiene que fallar:
1. análisis del código (AST): el que dibuja no importa ni llama nada que lea imágenes;
2. «imagen envenenada»: se cambia la imagen original entre corridas y la salida es idéntica byte a byte;
3. instrumentación: se registran los argumentos con los que se llama al generador y solo hay ficha, pose y vista.

## 3. Inventario por área

Estado: **anda** = lo probé con pruebas o con una corrida real; **en mejora** = anda y lo que todavía no iguala está dicho con su próxima mejora; **pendiente** = no está hecho.

### Ver y entender una imagen
| Módulo | Qué hace | Estado | Decisión 0.3 |
|---|---|---|---|
| `character/seeing.py`, `parsing.py` | Aísla al personaje (descarta logos, números, íconos, fondo) y lo parte en cuerpo, ropa, pelo, objeto | anda: soldado+logo → personaje (el «29», el logo y los íconos quedan fuera y se muestran como «no es del personaje») | **nuevo** |
| `character/fit.py` | Mide colores por pieza, prendas, equipo, proporciones, hacia dónde mira → ficha | anda; límite: el tono del sombrero blanco con sombra gris sale gris (mide el grupo de color más alto, no el más claro) | **nuevo** |
| `character/cutout.py`, `rig.py`, `vision/*`, `nn/*` | Recorte con red + color, esqueleto de 15 puntos, análisis de color/línea/textura, U²-Netp y MoveNet en NumPy | anda | se deja; `cutout` ya no deja entrar objetos sueltos |
| `character/library.py` | Biblioteca de personajes, imágenes, correcciones, corridas | anda; migra datos a `schema_version` 2 con copia previa | se cambia (ver §5) |

### Dibujar desde cero
| Módulo | Qué hace | Estado | Decisión 0.3 |
|---|---|---|---|
| `character/mannequin/*` | Maniquí 3D (esqueleto con IK, ropa, pelo, sombreros, armas, cara) con ficha + pose + vista; sphere tracing ortográfico en NumPy | anda | **nuevo** |
| `mannequin/style.py` | Pixel art con rampas por pieza, bandas por luz cruda, contorno, pista de profundidad; pintado suave | anda | **nuevo** |
| `mannequin/face.py` | Ojos (esclerótica, iris, pupila, brillo, párpado), cejas, nariz, boca, pecas; hebras de pelo en el pintado | anda; límite: cara tipo «muñeco 3D», no fotorrealista | **nuevo** |
| `character/atelier.py` | Corrida «Obra nueva»: ver → estilo → plan → obra por etapas → animaciones → variantes / personaje nuevo → informe | anda (3 imágenes × 2 corridas) | **nuevo**, es lo que hace la app por defecto |
| `artistic/*` (pinceles, pintor, pixel art, NPR, cápsulas) | Motor de pinceladas y estilos | anda | se deja |
| `character/reconstruct.py`, `trainer.py` | Repintan TU imagen mirándola y miden el parecido | anda | **solo en modo «Estudio»** (se elige a propósito; es copiar, y dice cuánto copió) |
| `character/puppet.py`, `animate.py`, `poses.py` (2D) | Muñeco 2D de piezas recortadas de tus píxeles | anda | **fuera de «Obra nueva»**; quedan solo para «Estudio» y para leer corridas viejas |
| `character/mesh3d.py`, `body3d.py`, `gltf.py` | 3D inflado desde la silueta, con tu arte de textura | anda con límites | se deja en «Estudio»; **no** es la salida por defecto |
| `render/builders.py::humanoid` | Muñecos paramétricos (cápsulas y elipses) para el arte de juegos | anda, pero se ve de muñeco | **pendiente**: `game/art.py` todavía no usa el maniquí |

### Mover y animar
| Módulo | Qué hace | Estado |
|---|---|---|
| `mannequin/poses.py`, `skeleton.py` | Poses y ciclos (caminar, correr, saltar, agacharse, apuntar, disparar, saludar, festejar, bailar, golpear, recibir golpe, sentarse, vuelta completa) con IK, largo de hueso constante, el arma sigue a la mano | anda: largo de huesos varía 0,0 %, el pie de apoyo se desliza ≈ 0,5 % de la altura (medido en cada corrida) |
| `mannequin/secondary.py` | Pelo largo con resortes, parpadeo, fogonazo | anda |
| `mannequin/audit.py` | Mide el dibujo terminado: largo de huesos, piezas sueltas, deslizamiento del pie, legibilidad | anda; con controles positivos y negativos |
| «movimiento desde un video tuyo» | Pasar un video a poses | **pendiente** (la app lo dice en «Qué sabe hacer Kernel») |

### Cambiar e inventar
| Módulo | Qué hace | Estado |
|---|---|---|
| `mannequin/invent.py` | Pedidos con palabras, variantes del mismo personaje (la cara y el cuerpo no cambian), personaje nuevo con guardas de novedad | anda |
| `agent/planner.py` | Decide qué hacer con o sin pedido; explica cada decisión | anda |

### Autopiloto y conocimiento
| Módulo | Qué hace | Estado |
|---|---|---|
| `agent/capabilities.py` | Registro de lo que Kernel sabe hacer, con sondas reales por máquina (¿hay Blender? ¿ffmpeg? ¿se cargan las redes?) y una bitácora por corrida: qué usó, qué planeó y no usó y por qué | anda; pantalla «Qué sabe hacer Kernel», `kernel capabilities`, herramienta MCP |
| `research/*` | Buscador con identificación honesta, respeto de robots.txt, un reintento cortés, y **salud por fuente** | ver §4 |
| `research/video.py` | Cuadros repartidos de un video o animación que **vos compartís**, sin repetidos ni vacíos | anda: GIF/WebP animado en todos lados; MP4/MOV/WebM/MKV/AVI con ffmpeg (PC) |

### Juegos, 3D y plataformas
`game/*` (Godot 2D/3D/híbrido, Roblox con Rojo, niveles con simulador, sonido procedural), `pro3d/blender.py` (render realista en PC con Blender): **anda**, verificado por `engine verify`;
se dejan sin cambios salvo el arte de personajes (pendiente, ver arriba).

### Servidor, interfaz, MCP y CLI
| Parte | Estado | Decisión 0.3 |
|---|---|---|
| `server/*` (jobs en SQLite, SSE, API REST) | anda | se agregaron `GET /api/capabilities`, trabajo `research_probe`, subida unificada de imágenes/videos/animaciones, `POST /api/report` |
| `ui/` (Personajes, Producción, Entrenamiento, Investigación, Ajustes, **Qué sabe hacer**) | anda (Playwright) | «Obra nueva» por defecto, «Estudio» aparte; chip «versión anterior» en corridas viejas; sin «% de parecido» como titular de «Obra nueva» |
| `mcp/server.py` | anda | + `kernel_capabilities`, `kernel_research_probe` |
| `cli.py` | anda | + `kernel capabilities`, `kernel research-probe` |
| `report.py` | anda | **nuevo**: «Enviar informe» (zip chico sin tus imágenes originales y sin la clave) |

### Android
| Parte | Decisión 0.3 |
|---|---|
| `AndroidManifest.xml` | **se saca `REQUEST_INSTALL_PACKAGES`** y el instalador interno (`Updater.java`, `InstallReceiver.java`): era el patrón que Play Protect y los escáneres de los celulares marcan como riesgo (causa más probable de que «lo tome como peligroso»; no la pude confirmar sin ver el teléfono) |
| «Buscar actualización» | `UpdateCheck.java` solo consulta la versión y abre la página de descargas en el navegador |
| `packaging/apk_check.py` | falla si vuelve el permiso (con control negativo) |
| Firma | la misma llave pública de depuración de siempre: la nueva versión se instala **encima** y no se pierden datos |

## 4. El buscador, verificado de verdad

Corrida real desde esta máquina (`kernel research-probe`, identificación honesta, sin datos personales):

| Fuente | Resultado |
|---|---|
| Museo de Cleveland (CC0) | **anda** (2 resultados) |
| Instituto de Arte de Chicago (CC0) | **anda** (2 resultados) |
| Openverse | **bloqueada por su propio `robots.txt`** (`Disallow: /v1/images/`): Kernel lo respeta y no lo esquiva |
| Wikimedia Commons | **limita los pedidos** (HTTP 429 desde esta máquina): no se reintenta más que una vez; no pude verificarla acá |

Límites que hay que decir: son fuentes de **museos y archivos abiertos** (retratos, vestimenta, figuras), no de personajes de videojuegos ni de poses de acción;
YouTube, Pinterest y Google **no** son fuentes (sus términos lo prohíben y se defienden de los robots); Kernel **no** se hace pasar por un navegador ni por un teléfono
para esquivarlos, **no** trae descargadores de videos y **no** baja videos por su cuenta. Lo que sí hace: estudiar lo que vos compartís (varias imágenes, un video, una animación)
y estudiar páginas que abrís en el navegador con tu propia sesión.
Otras APIs documentadas que respondieron desde acá y se podrían sumar (no están hechas): Library of Congress (fotos históricas), Wellcome Collection, Internet Archive;
la API del Met pasó a `v1.1` el 1/10/2026.

## 5. Qué se cambió o se sacó, y por qué

| Cambio | Por qué |
|---|---|
| El muñeco recortado de tus píxeles ya no es la salida por defecto | Es lo que hacía parecer «la misma imagen con partes cortadas» |
| El «% de parecido» ya no es el titular de «Obra nueva» | Premiaba copiar; ahora el informe muestra anatomía, apoyo de pies, piezas sueltas, zonas prohibidas y la prueba de construcción |
| «Escenario» ya no se decide solo cuando hay una persona | Mandaba al soldado al paisaje |
| Los avisos que sonaban a «usá otra imagen» | El detalle sube el esfuerzo, no corta; lo que no se pudo representar se lista aparte («No pude representar: …») |
| El permiso de instalar paquetes del APK | Ver Android |
| La cara ya no cambia por defecto al cambiar la pose | Sale de la ficha; cambia solo si lo pedís |

## 6. Lo que NO hace Kernel 0.3 (y no promete)

- **No llega a gráficos de Resident Evil Requiem** en un teléfono: con maniquí y pinceladas el realismo es el de una ilustración 3D estilizada (ver las imágenes de la corrida realista: cara con ojos, cejas y boca, vestido plano, sin texturas finas de tela ni piel). En PC con Blender hay render 3D realista de modelos propios.
- Giros de cámara 2.5D (vuelta completa del maniquí); no inventa vistas traseras de un dibujo fuera de lo que dicta la ficha y las reglas de vestuario (marcado «inferido»).
- **No se probó en un teléfono real ni en una PC de una persona**: CI de GitHub (Linux/Windows/macOS), Termux en un contenedor y el APK en un emulador Android 14 x86_64. La velocidad en un Redmi es desconocida.
- Android no trae PyTorch, Godot, Rojo ni ffmpeg: ahí los MP4/MOV no se leen (sí GIF/WebP animados).
- No instala generadores de imágenes por difusión (ni Local Dream ni otros): solo analizadores que miden, nunca generan píxeles.
- Pendiente: movimiento extraído de un video, arte de juegos con el maniquí, tono iluminado del sombrero blanco, mejor mano (dedos) y ropa con pliegues.

## 7. Cómo comprobar todo

- `cd kernel && python -m pytest -q -m "not slow"` (usar el Python del motor: `/opt/kernel-engine/venv/bin/python`).
- `kernel capabilities` y `kernel research-probe`.
- Corrida de aceptación: `kernel/tools/acceptance.py` (3 imágenes × 2 corridas; ver su `--help`).
- CI: `.github/workflows` (12 trabajos) en la rama; el APK sale al pre-release `kernel-latest`.
