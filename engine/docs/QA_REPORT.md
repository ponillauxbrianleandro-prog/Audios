# QA_REPORT (acumulado por `engine verify`; una corrida parcial solo actualiza sus filas)

Última corrida: 2026-12-21 10:36:42Z · Godot: 4.8.stable.official.6b1d9928d

Filas: 8 · OK: 8 · fallan: 0

| Herramienta | Comprobación | Resultado | Nota | s | Fecha |
|---|---|---|---|---|---|
| blender | GLB validado con Trimesh (estanco, normales, UV, escala, presupuesto) + control negativo | ✅ | tris=4504 cuerpos=36 estancos=1.00 uv=True huesos=18 walk=1.0417s; controles negativos (caja abierta, caja invertida) detectados=True | 0.4 | 2026-12-21 |
| blender | Godot importa el GLB (18 huesos, animación, medidas iguales) y la animación deforma la malla | ✅ | huesos=18 walk=1.04166662693024 medidas_iguales=True píxeles que cambian con la animación=0.0317 (misma pose=0.00000) cobertura del personaj | 2.5 | 2026-12-21 |
| blender | script headless: personaje modular + clip 'walk' + GLB; un script con error se detecta | ✅ | construido=True (1.15 s); control negativo detectado=True | 1.5 | 2026-12-21 |
| blender | versión 4.5 LTS | ✅ | Blender 4.5.18 LTS | 0.1 | 2026-12-21 |
| cad | build123d: pieza paramétrica con volumen analítico exacto + STL estanco + STEP | ✅ | volumen CAD=7664.071 analítico=7664.071 (err 1.2e-16); STL err 9.7e-06, estanco=True | 0.8 | 2026-12-21 |
| retopo | Quadriflow (Blender): elipsoide de 3072 caras -> ~400 cuadriláteros estancos con el volumen conservado | ✅ | caras 3072 -> 337 (cuadriláteros 337, tris 0), no-manifold=0, Δvolumen=0.021 | 0.7 | 2026-12-21 |
| trimesh | malla analítica: volumen, estanqueidad, escala y exportación GLB/STL ida y vuelta | ✅ | trimesh 5.2.5: volumen esfera error relativo 0.0022 (<1 %), estanca=True, STL ida y vuelta | 0.4 | 2026-12-21 |
| ucupaint | instalado (versión fijada), capas + máscara + horneado headless con UI virtual; control negativo sin máscara | ✅ | instalada 3.0.2=True; rojo/verde con máscara=(0.2344, 0.7635) (círculo esperado 0.235); sin máscara=(0.0, 1.0) | 5.7 | 2026-12-21 |
