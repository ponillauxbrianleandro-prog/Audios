# Kernel 0.7.0: qué se hizo, cómo se mide y qué falta

Pedido: `kernel/docs/especificaciones/16_PEDIDO_2027-01-01c.md`. Rama `claude/exciting-hamilton-ib6z2g`, sin PR.

## Hecho
| Cosa | Dónde | Medida |
|---|---|---|
| Vara de parecido más exigente (color, estructura, percepción, rasgos, silueta) con controles negativos | `dibujo/calidad.parecido` | el mismo retrato que con la vara vieja daba 74,4 con esta da 60,7 |
| Ajuste de la cara por puntos medidos y unidades FACS | `dibujo/{ajuste,facs}.py` | error de cara 0,183 → 0,02 |
| Pelo por peinado, raíz oscura, reflejo de ojos, pecas suaves, fondo de taller | `dibujo/{pelo,render,render.bpy,calidad}.py` | retrato 60,7 → **73,3** |
| Mejora propia desde la app (sola y continua), que prueba también las técnicas del recetario | `dibujo/{mejorar,estudio}.py`, `academia/mejora.py` | 38 parámetros probados desde la mejor ficha: ninguno sube de 73,3 |
| Técnicas de retrato con su efecto medido | `lengua/tecnicas/{retrato.txt,medidas.json}` | casi todas ±0,1; raíz oscura −1,3; pelos sueltos −1,0 |
| Lena Ibarra, personaje propio | `data/personajes/lena.json` | — |
| Juego «La Raíz»: 3 días, 7 especies, 3 armas, sonido sintetizado, guardado, robot | `juegos/supervivencia.py`, `juegos/godot_supervivencia/`, `dibujo/criaturas.py` | con la casa del molino corregida, el robot ganó 9 de 10 corridas (1 muerte contra el jefe, 0 trabadas); sin balas pierde |

Pedirlo desde la app: un juego cuyo texto hable de supervivencia, disparos, zombis, infectados o parásitos (`juegos/crear.py`).
Fotos: `-- --captura=DIR`. Clip: `--write-movie x.avi --fixed-fps 24 -- --clip=14` (≈ 2 s por cuadro sin placa de video).

## Lo que NO está
- **100 % de parecido:** no. 73,3. La vara casi no ve los ojos (ocupan poco cuadro): además del número hay que mirar la imagen.
- **Poses desde un solo dibujo** (se despega el brazo, huecos) y **cinco niveles sobre la referencia:** no se tocaron en 0.7. Lo último medido es de 0.6: nivel 1 con 90,88 % y 91,35 %, no pasa.
- Las poses y la animación entregadas salen del modelo 3D con esqueleto.
- Dentro del juego Lena tiene mucho menos detalle que en el retrato. Las casas son cajas con techo.
- Nada probado en un teléfono ni en una PC con placa de video. El APK no trae Godot ni Blender.

## Para seguir
1. Ojos y piel: sumar a la vara una medida recortada de ojos y boca.
2. Pose de un solo dibujo.
3. Casas y vegetación del juego con más detalle; animaciones de las criaturas revisadas en movimiento.

## Cierre
- `engine verify --only kernel pytorch`: 4 de 4, sin omisiones.
- CI de `4fa3782` (corrida 53263540449): todo en verde; Termux falló una vez por el espejo de paquetes sincronizando y pasó en el reintento.
- Publicado en el pre-release `kernel-0.5` (`kernel-latest` no se tocó). APK `kernel-android.apk`, SHA-256 `a836338e8c9c4a8c75bba2beb8ffa0b90dfa1d8c86501bb9f39df1198bc92742`.
- La batería «como en el APK» (Python 3.10 sin OpenCV) tardó 78 min de un tope de 120 (antes 31): conviene mirar qué la alargó.
