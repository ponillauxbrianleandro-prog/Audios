# Kernel 0.5: dónde quedó (leer esto para retomar)

**Rama de trabajo de 0.5: `claude/exciting-hamilton-ib6z2g`** (parte de `claude/sweet-knuth-32qz5u` en `1744d3c`; esa rama no se tocó). Sin PR. Abrir el chat en el entorno `audios-motor-kernel` y sobre esta rama.

## Pedido y reglas acordadas (además de `CLAUDE.md`)
- Mejorar toda la app (búsqueda, creación, modelos y entrenamiento) según las dos especificaciones del usuario; plan aprobado en `kernel-0.5/PLAN_APROBADO.md`.
- APK solo al final, completo y **solo con coincidencia del 100 %** con las tres imágenes. Esa puerta **no está cumplida**: el APK no se mandó.
- Método de entrenamiento pedido: mirar mucho la referencia, después cada vez menos, hasta no necesitarla.
- «Seguí perfeccionando» (último pedido de trabajo): se trabajó cara, pelo, revólver y haz de luz.

## Estado
- Informe de brechas y cifras buenas y malas: `kernel/docs/PLAN_0.5.md`. Demostración: `demo/escena/`.
- Realista contra la referencia: diferencia media 17,7/255 (antes 23,7), 30,3 % de píxeles a ≤ 8 niveles, 0,16 % idénticos.
- Suite rápida: 1183 pasan, 1 omitida (internet). `engine verify --only kernel`: 3/3.
- CI sobre `0fd6b9f` (corrida 52199328168): todo en verde salvo el ejecutable de macOS, cancelado (la corrida figura «failure» por eso).

## La aplicación
- El código con las mejoras está en `kernel/` (versión 0.5.0).
- Los programas armados (APK, Linux, Windows, rueda, Termux) están en el pre-release **`kernel-0.5`** del repo, armados desde `0fd6b9f`:
  https://github.com/ponillauxbrianleandro-prog/Audios/releases/tag/kernel-0.5
  No están commiteados en git (regla: nada de archivos > 25 MB). APK: 90 746 665 bytes, sha256 `7a8c06dfef84d2eec6de72d8151feceb950f468f6227b8fc4122ff0cac4759fe`, firma verificada, 39/39 comprobaciones internas. macOS no se publicó.
- `kernel/tools/padre/verify_apk.sh` mira `kernel-latest` (0.4); para 0.5 reemplazar esa etiqueta por `kernel-0.5`.
- Un push que toque `kernel/**` o los flujos republica `kernel-0.5`.

## Preguntas abiertas para el usuario
1. Pixel art: el «100 %» de vaquera y soldado es contra la versión limpia (sin ruido JPEG), no contra el original (`demo/replica/img1_vaquera_comparacion.png`). ¿Se acepta la limpia como referencia?
2. ¿Quiere el APK como está o que se siga con la cara, la ropa y la mano antes?

## Lo que sigue (por impacto visual)
1. Cara: rasgos locales y textura de piel pintada (UV); ojos más grandes y vivos.
2. Vestido desde sus contornos y pliegues observados; mano cerrada sobre las cachas; mechón y brillo del pelo; grano de la imagen.
3. Godot: llevar la pintura de pared y la luz (el GLB no lleva esos materiales).
4. Deudas de 0.4: poses pintadas a ±18°, 3D de la caballera, bordes y espectro pintado, perfil 3D por defecto.

## Cómo se usa
- Render: `kernel escena render` · entrenar: `python tools/entrenar_realista.py ESCENA.json REFERENCIA.jpg SALIDA` (≈ 1 h; correr sobre una copia del código en segundo plano con límite de 2 h).
- Escena aprendida: `kernel/kernel_ai/pro3d/escenas/bano_realista.json`. Lo observado a mano: claves `puntos`, `puntos_cara`, `pelo_obs`, `revolver.piezas`, `pintura_pared`. `material_observado` es el ancla de los colores.

## Carpeta `kernel-0.5/`
`entrenamientos/` (aprendido, curva, imagen final y registro de cada ronda; `entreno2` usó colores corridos, no comparar su cifra), `avance/` (comparaciones intermedias), `scripts/` (ayudas descartables de la sesión, tal cual: tienen rutas del scratchpad de esa sesión y las `e*.py` son ediciones **ya aplicadas**, no volver a correrlas), `PLAN_APROBADO.md`.
