# Kernel 0.6.0: estado al cierre (01/01/2027)

Seguí desde acá (antes: `KERNEL_0.6_SIGUE_2.md`). Pedido: `kernel/docs/especificaciones/15_PEDIDO_2027-01-01b.md`.

## Hecho
- Personaje en el juego: piel, tela y pelo con textura, cinturón entero, pelo sin placas (`demo/kernel-0.6/pelo_en_juego_antes_despues.jpg`).
- Mundo: recursos CC0 de Poly Haven bajo demanda, vegetación propia, pasto con viento, agua, cielo, ciclo de luz, pájaros y sonido.
- Entrenamiento con divisiones (personaje / estilo en cinco pasos), memoria técnica, tres resultados y mejora continua sin render.
- Bloques con palabra clave, «qué recuperar», todo en uno (probado con más de 100.000 palabras) y apartado Sistema.
- Arreglado: subir una referencia en la Academia desde la app fallaba siempre.
- `engine verify --only kernel`: 3/3.

## Lo que NO iguala todavía (con medidas)
- Retrato contra la referencia: 76,9 en las medidas propias; cara menos fina y sin expresión, mechones y tela con menos detalle, fondo sin objetos.
- Personaje en el juego: más lejos que el retrato; velo claro en el pelo sobre la frente; el abrigo es más rígido.
- Cinco pasos sobre la referencia del usuario: solo se corrió el nivel 1 (90,88 % y 91,35 %, no pasa). Sobre un personaje de píxeles propio pasó los cinco (100 %).
- Resultado 2 (otras poses desde un solo dibujo): falla las compuertas (se despega el brazo, huecos); por eso no hace la animación.
- Rendimiento del mundo: sin medir en una placa real. Nada probado en un teléfono ni en una PC de una persona.
- El APK no trae Blender, Godot ni PyTorch.

## Próximo
Pose de un solo dibujo (brazos con volumen propio), cara y expresión, velo del pelo, correr los cinco pasos completos sobre la referencia (cada vuelta tarda unos 5 min).
