# Kernel 0.8: qué hay que hacer y desde dónde

Rama `claude/exciting-hamilton-ib6z2g`, sin PR. Entorno `audios-motor-kernel`. Lo publicado hoy es 0.7.0 (`traspaso/KERNEL_0.7.md`).

## Qué manda
1. `kernel/docs/especificaciones/17_PEDIDO_2027-01-02.md`: palabras del usuario.
2. `22_ESPECIFICACION_GENERAL_ES.md`: la especificación en español. Gana si contradice a las inglesas.
3. `18` (inteligencia visual), `19` (2D), `20` (3D y 3D con 2D), `21` (Corrector de Arte): los mismos requisitos en inglés técnico.

Son ≈ 32 mil tokens en total y hay que leerlos enteros. Los diarios de `kernel/docs/` no.

## El defecto principal, dicho por el usuario
«Se ve como si fuera plastilina, como si fuera una muñeca.» Ojos, profundidad del ojo, pestañas, forma de la cara, naturalidad y cantidad de expresiones, pelo y animaciones. Mirar `demo/kernel-0.7/lena_retrato.jpg` y `lena_luces_y_gestos.jpg` contra `kernel/docs/referencias/1_modelo_3d.jpg` antes de tocar nada. Leer `kernel/docs/referencias/ESTILO.md`.

## Lo que hay contra lo que se pide (leído en el código, 02/01/2027)
Rutas dentro de `kernel/kernel_ai/`.

| Hoy | Falta | Dónde |
|---|---|---|
| Cinco pasos = mirar cada vez menos (`PASOS_CINCO`) | 1 guiado; 2 a demanda y sin pintar mientras se mira; 3 se abre solo cuando baja el parecido, con aviso de qué, cuándo y cuánto; 4 discrepancias finas por componente; 5 a ciegas, tres pasadas seguidas desde cero | `academia/niveles.py`, `escalera.py`, `visor.py`, `sello.py` |
| El juez, a propósito, no dice dónde está el error | Corrector independiente: qué, dónde, medida de la referencia, medida actual, desvío, confianza, gravedad, objetivo. Orienta, no dibuja | `academia/juez.py` |
| Sin red especializada en prendas ni telas | Separar prendas, vendas, correas y accesorios; grafo de relaciones; «no sé» cuando no se ve | `ojos/`, `character/parsing.py`, `character/solid/observadas.py` |
| 12 unidades FACS, iguales de los dos lados, con caída gaussiana | Más unidades, izquierda y derecha por separado, pliegues, párpado que sigue a la mirada, gestos con transición | `dibujo/facs.py`, `cuerpo.py` |
| La medida de parecido casi no reacciona a los ojos | Recortes propios de ojos, boca, cejas y pelo, con piso por componente | `dibujo/calidad.py` |
| El retrato 3D necesita Blender | El teléfono no lo tiene: hace falta un acabado que corra dentro de la app | `dibujo/render.py`, `pintor.py`, `render/`, `character/mesh3d.py` |
| La mejora automática prueba números de la ficha y está en un techo local (73,3) | Cambios de construcción, no solo de números | `dibujo/mejorar.py`, `academia/mejora.py` |
| Topes fijos | Sacar los creativos (ver abajo) | varios |

Se reutiliza: visor en otro proceso, sello, cuaderno, `dibujo/estudio.py`, modelos de `ojos/catalogo.py` (SAM 2.1, Grounding DINO, DINOv2, LPIPS, DWPose, Depth Anything), recetario (`lengua/tecnicas/`), generador del juego (`juegos/supervivencia.py`).

## Topes
**Creativos, a sacar:** trazos (`character/replica/pintado.py`), instrucciones (`academia/lienzo.py`), cantidad de imágenes para entrenar (`server/ops.py`, `character/library.py`), atlas (`academia/tresde/construir.py`), fichas de saber (`research/aprender.py`), palabras por tanda (`lengua/servicio.py`), archivos mostrados (`server/academia.py`), cuadros de video (`research/video.py`), deformación de rasgos (`pro3d/anatomia.py`: que dependa del estilo). Buscar también los que están escritos en medio del código. Donde haga falta cuidar la memoria se trabaja por tandas o en disco, no recortando el resultado.

**Solo de render:** un perfil por dispositivo (celular, Windows, Linux, Mac; consolas todavía no), con margen respecto del máximo.

**No son topes creativos y se quedan:** defensa contra archivos dañinos o gigantes, cortesía con los sitios (pedidos por segundo), licencias, privacidad, clave del servidor local, personajes adultos y no sexualizados, nada de IA generativa de imágenes.

## Orden
1. Una sola tanda inicial de preguntas y permisos. Después, sin interrumpir.
2. Corrector de Arte y medida por componente, con controles negativos: casos con venda sobre remera, bufanda sobre campera, correas, cara asimétrica, telas parecidas.
3. Los cinco pasos nuevos, con la referencia bloqueada por arquitectura, y las tres pasadas a ciegas.
4. Realismo de Lena: cara, ojos, párpados, pestañas, piel, pelo, gestos, animaciones.
5. Modalidades 2D, 3D y 3D con 2D elegibles desde la app, trabajos 1 a 3 y paso 6.
6. Entrenamiento con una o varias imágenes, eligiendo qué se aprende (estilo, personaje, enemigo, ambiente, objeto), con variantes.
7. Topes y perfiles de render.
8. Informe con los 20 puntos (sección 13 de `22`) y los tres resultados.
9. «La Raíz» 2: historia, protagonista, otros personajes, mecánicas, escenarios, criaturas.
10. Actualizaciones de cada parte del motor, cierre, CI, APK una sola vez.

## Cómo trabajar sin gastar de más
- Lo que se mejora es **el procedimiento de la app**. El entrenamiento largo lo corre la app en el equipo del usuario, con su modo de mejora continua. En la nube, solo lo necesario para probar que cada parte funciona y mide mejor.
- Nada de agentes en paralelo ni repeticiones para juntar cifras. Renders chicos mientras se ajusta; grande una vez al final.
- Comandos largos con `nohup` en segundo plano: los de primer plano de varios minutos ya provocaron reinicios.
- Commits intermedios con `[skip ci]`; un solo empuje sin eso, al final.
- La batería «como en el APK» tardó 78 min de un tope de 120. Las pruebas lentas nuevas van marcadas `slow`.

## Trampas conocidas
- Las herramientas del juego y del retrato que necesitan Godot o Blender no corren en el APK. No decir «funciona en la app» sin aclarar en cuál.
- `gh release download` usa GraphQL y está bloqueado; bajar por REST (`gh api …/releases/assets/ID`).
- No sondear la red ni volcar variables del entorno para ver qué hosts andan: se lee con `get_environment`.
- Termux puede fallar por su espejo de paquetes: mirar el registro y, si dice «Mirror sync in progress», reintentar el trabajo.
- Posibles licencias no comerciales en redes de prendas y de correspondencia corporal (código y pesos por separado): verificarlas antes de adoptar ninguna.
