# Referencias del usuario (capturas de juegos de terceros)

Tres imágenes que la persona dueña del proyecto mandó como **referencia de prueba** de lo que Kernel tiene que poder replicar. **No son de Kernel ni de dominio público**: son capturas de juegos de terceros. Se usan **solo como entradas de las pruebas y de la evidencia** (comparar «original | réplica | diferencia»), nunca como arte de producción, y **no entran en la rueda, el ejecutable ni el APK** (lo revisan `packaging/apk_check.py` y `tests/test_refs_usuario.py`).

La persona dueña del proyecto decidió subirlas a esta rama (el repositorio es público). Se retiran apenas lo pida: alcanza con borrar esta carpeta (las pruebas que las usan se saltean si faltan).

Origen según quien las mandó: la imagen 1 es de *Dead Ahead*, la 2 de *Rule of Rose*; la 3 no está confirmada (lleva un logo «TMF»).

| Archivo | Qué es | Tamaño | SHA-256 |
|---|---|---|---|
| `img1_pixel_vaquera.jpg` | Pixel art de una vaquera: sombrero blanco cuya ala le tapa los ojos con una sombra (**no tiene ojos**), estrella, cinturón con funda y revólver en la mano | 109×283 | `f0333c3b7c5eda75a653bc33b79a16e5f6d540188e0c2d59038bf025be4f8894` |
| `img2_realista_revolver.jpg` | Render 3D realista de una mujer de vestido verde claro con un revólver en las dos manos, en un baño con azulejos y espejo (ojos, piel y ropa muy detallados) | 734×408 | `6af3bbc558282235fe44b4763255b253deccb080c95fd8560f2f165da54cb7ab` |
| `img3_pixel_soldado_logo.jpg` | Pixel art de un soldado con máscara de gas de ojos rojos, casco y fusil, sobre un fondo azul con rayos; interfaz «29», botella e ícono hexagonal «TMF» | 293×469 | `2bff8ad2aadc3cd503ba16f9ee65f71396d62949fbd8fb02986a39c5f686ebdf` |

## Medido (26/12/2026, con el código de esa fecha)

- **Vaquera:** arte en **1:1, sin cuadrícula**; JPEG con 7.498 colores; con 64 colores el 95,5 % de los píxeles queda a ΔE < 3 (97,7 % a ΔE < 5). `vision/pixelgrid.detect` la da por «no es pixel art» (lo confunde el ruido del JPEG).
- **Soldado:** celdas de **6 px** (≈ 49×78), desfase (4, 1); 94,6 % de los píxeles a ΔE < 3 con 48 colores. El «29», la botella y el hexágono «TMF» están fuera de la cuadrícula: son capas de interfaz.
- **Realista:** render 3D con escenario (baño); el personaje y el fondo se replican como capas distintas.
