# Kernel: continuación 3 (01/01/2027). Leé esto primero

Rama `claude/exciting-hamilton-ib6z2g`. Sin PR. Commits intermedios `[skip ci]`; el push sin eso publica el pre-release **`kernel-0.5`** desde esta rama (`kernel-latest` es de la rama 0.4; no se pisa). El APK una sola vez, al final, con CI verde y huella comprobada. Español rioplatense. Antes de trabajar: `git pull`.

Leé, en este orden: este archivo → `kernel/docs/especificaciones/16_PEDIDO_2027-01-01c.md` (el pedido textual, manda) → `traspaso/GLOSARIO_ARTE.md` → `traspaso/KERNEL_0.6_ESTADO.md` → `kernel/docs/referencias/` → `demo/kernel-0.6/`.

## Cómo trabajar (pedido explícito)
1. **Modo plan. Un solo permiso.** Una sola tanda de preguntas (solo si hace falta) y un solo plan a aprobar. Después trabajá sin volver a pedir nada: juntá todos los hosts de red en **una** tarjeta dentro del plan y todo lo que necesite aprobación, ahí. (Los avisos de permisos dependen de cómo se abrió la sesión: Claude no los puede apagar, sí evitar provocarlos de más.)
2. **Usá la aplicación, no scripts sueltos.** Arrancá `kernel serve` y pedile las cosas por su interfaz o su API, como la persona. El código se corrige en el repo; lo que se crea, se crea con la app. (Es en este contenedor: es la única máquina que tenés; lo que se pide es no rehacer a mano lo que hace la app.) Si la app no puede hacer algo, esa es la mejora que falta: agregala a la app.
3. **Lo que mejora es la aplicación**, no vos. Toda técnica, herramienta o palabra que encuentres tiene que quedar dentro de Kernel (recetario `kernel_ai/lengua/tecnicas/`, dibujante, juego, academia), con efecto medible y probada.
4. **Kernel no pide permiso** para mejorarse: busca, prueba y adopta solo lo que mide mejor, todo el tiempo (`academia/mejora.py` hoy solo ajusta números: ampliarlo). Se mantiene: código pegado o hallado no se ejecuta sin revisarlo, no se borran datos de la persona, licencias registradas.
5. **No parar hasta el 100 % de parecido** y **no inventar nada**: cada cifra sale de una medida, con control negativo; lo que todavía no iguala se dice con qué difiere y se sigue.

## Qué se pide
- **Personaje**: protagonista propia con nombre, historia y personalidad (la actual es muy genérica); mujer **adulta**, de aspecto joven; ojos claros y vivos, expresiones, piel húmeda, más detalle en todo. Crear el modelo y crear desde cero una imagen como la referencia.
- **Referencias**: la calidad de Resident Evil Requiem o de la vida real, para personas, criaturas y estructuras. Se estudia la técnica; no se copia el personaje de nadie ni a una persona real identificable, ni se suben al repo imágenes ajenas.
- **Juego**: supervivencia con disparos, historia propia (inspirada en la trama de un juego que te guste, que no sea Resident Evil). Enemigos: caninos de todo tipo (salvajes, parasitados, zombis, monstruosos) y herbívoros infectados que pueden transformarse y atacar. Armas ficticias propias, con mecanismos, sonidos y aspecto propios (de videojuego, como armar un juguete), no réplicas de armas reales. Explicar todo.
- **Diseño**: buscar técnicas, sistemas y herramientas (GitHub y otras plataformas, licencia verificada) de 2D, 3D y 2D+3D, realista y cartoon. Referencias que vengan con sus términos técnicos. Hacé mucho más de lo pedido.

## Dónde quedó (medido)
| Qué | Resultado |
|---|---|
| Retrato contra la referencia | 76,9 en las medidas propias (`kernel_ai/dibujo/calidad.py`). Cara poco fina y sin expresión, mechones y tela con menos detalle, fondo sin objetos |
| Cinco pasos sobre la referencia del usuario | solo nivel 1: 90,88 % y 91,35 %, no pasa. Puertas en rojo en la vuelta 1: color por región, LPIPS, SSIM (píxeles idénticos 24,6 %). Cada vuelta ≈ 5 min |
| Cinco pasos sobre un personaje de píxeles propio | 100 % en los cinco (125 s) |
| Poses nuevas desde un solo dibujo | falla: se despega el brazo, huecos; por eso no hay animación |
| Personaje en el juego | más lejos que el retrato; velo claro en el pelo sobre la frente; abrigo rígido |
| Mundo | recursos CC0 + vegetación propia; rendimiento sin medir en placa real |
| Pruebas locales | 1315 bien y 4 fallas (ya corregidas); `engine verify --only kernel` 3/3 |
| CI de la 0.6.0 | **en verde** (corrida 53226617559, commit `081d8a8`), APK 0.6.0 verificado (SHA-256 `64f723c11b2b…`) y publicado en `kernel-0.5`. Antes rompió por: certificado ajeno en `wordnetcode.princeton.edu` (respaldo de Ubuntu con huella); dibujar y Academia necesitaban OpenCV (`dibujo/contornos.py`); copia de solo lectura en Windows; pruebas desactualizadas y una con carrera en el emulador |
| Sin probar | teléfono real, PC de una persona. El APK no trae Blender, Godot ni PyTorch |

## Aprendido en esta tanda
- Antes de empujar, corré las pruebas sin las bibliotecas opcionales: `sys.modules['cv2'] = None` (ver `tests/test_contornos.py`).
- Antes de empujar: entorno limpio como CI (`kernel/CLAUDE_DEV.md`, final de la sección de pruebas); el contenedor con el motor instalado esconde fallas.
- `engine verify --only kernel` corre la suite entera (≈ 40 min): en segundo plano con límite de 2 h. La suite se mide sin editar archivos mientras corre.
- La prueba de humo del ejecutable es `slow` y no corre en la suite rápida: `pytest tests/test_ui_smoke_remoto.py -m slow`.
