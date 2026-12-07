# Style Bible — "GTA realista en 2D que parece 3D" (todo por código)

## Qué buscamos
La fidelidad y el *arte* de GTA IV (formas tonales grandes y duras, suciedad, grano, bruma, contraste) con realismo de volumen y luz, pero **dibujado en 2D por código**: sin IA de imágenes, sin modelos 3D. Blender/`bpy` solo como barniz final de luz y únicamente si el render por código ya pasa el style gate.

## Reglas (de `CLAUDE.md`, resumidas)
1. **1–3 colores dominantes gobiernan la escena** (la luz se refleja en los colores locales). Vice City/GTA 6 = rosas, violetas, naranja atardecer, acento cian.
2. **Los objetos conservan su color propio** (auto rosa, auto verde azulado, avioneta roja): la luz de la escena solo tiñe luces, bordes y reflejos.
3. **Nada plano**: todo objeto tiene volumen (degradé según la dirección de la luz), textura, mugre y luz de borde (rim).
4. **Firma de transición**: el mundo se apaga (gris azulado) y vira a Vice City (sol blanco, cielo violeta, suelo rosa) mientras la avioneta mantiene sus colores. Onda expansiva desde el sol (`build.py`, `wipe_r`).

## Cómo se logra cada cosa (código)
| Elemento | Técnica | Módulo |
|---|---|---|
| Cielo | Gradiente de 5 tonos **monótono** (¡las paradas deben ir en orden creciente!), glow solar, nubes anisótropas estiradas en X (fBm por FFT), rayos crepusculares | `engine/paintenv.py:sky` |
| Ciudad | 3 capas con bruma hacia el color del horizonte, ventanas emisivas, luz de borde del lado del sol | `engine/paintenv.py:skyline` |
| Suelo mojado | Reflejo volteado con distorsión por ondas, Fresnel, columna de brillo solar, grunge | `paintenv.water`, `scenes/street.py:asphalt_ground` |
| Paredes cercanas | Ladrillo/hormigón con vetas de suciedad, pisos, ventanas pequeñas y variadas, neón | `scenes/street.py:build` |
| Post | Bloom barato (1/4 de resolución), curva S, velo violeta en sombras, aberración cromática, viñeta, grano vivo | `build.py:post` |
| Auto | Carrocería con degradé sombra→luz, **reflejo de horizonte**, suciedad en bajos, motas y rayones, juntas de puertas, manija, espejo, pasarruedas oscuros, ruedas con flanco/rayos dobles/disco/pinza, faros con carcasa; rim light que cambia con las sirenas | `engine/sprites.py:draw_car` |
| Personas | Perfil de 7,5 cabezas, IK de 2 huesos, miembros cónicos con sombreado cilíndrico, luz de borde, lentes que reflejan el atardecer | `engine/sprites.py:draw_person` |
| Avioneta | Fuselaje esbelto con franja, ala en perspectiva, burbuja con piloto, hélice difuminada, estela de humo | `engine/plane.py` |
| UI | Botones PS/Xbox con rebote y anillo de progreso, stick, anillo de aire, candado, tarjetas de capítulo, subtítulos con contorno | `engine/ui.py`, `build.py` |
| Cámara | Zoom/paneo/rotación + temblor "de mano" por ruido; whip-blur y destello en cada corte; DOF por desenfoque del fondo en primeros planos | `build.py:render_frame` |

## Paletas
- **Vice City (cielo/ciudad):** `#1d0f55 #5a2b9e #d0407f #ff5f78 #ff9a58`, sol `#fff1d6`.
- **Noche neón:** `#07031a #1b0c4a #5a1a80 #c2297a #ff4f8e`, acentos `#ff2d95 #35e6ff`.
- **Lote dorado:** `#35205e #b04a8a #ff6f5e #ff9a4a #ffd07a`.
- **Autopista al atardecer:** `#120a3a #3a1a7a #a2307e #e4506a #ff8a58`.
- Colores locales: auto de Lucia `#d94a8c`, auto de Jason `#2fb5c4`, patrulla `#e9e6f2`, avioneta `#f0472a` con franja `#ffd24a`.

## Style gate (`python tools/style_check.py ...`)
Mide por cuadro: cuota de croma en 3 tonos dominantes (≥ 0,55), ΔE a la paleta (≤ 38), pendiente del espectro de potencia radial (−4,2…−1,2: ni plano ni ruido), contraste local (≥ 4) y grano. Si falla, se itera el arte antes de seguir. Revisión visual: hojas de contacto (`build.py sheet`).

## Errores de arte ya resueltos (no repetir)
- Paradas de gradiente **no monótonas** crean un escalón/rectángulo duro en el cielo.
- `fbm(h, w)`: el primer argumento es el alto; para nubes horizontales el alto debe ser el lado *grande* (celdas anchas), no al revés.
- Ventanas grandes y bloques lisos parecen clip-art: usar ventanas chicas, filas apagadas, vetas de suciedad y pisos.
- Fondos horneados **sin grano ni viñeta**; esos efectos se aplican en vivo para que no "se peguen" al fondo cuando se mueve la cámara.
