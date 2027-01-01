# Herramientas externas de 0.6

Cada una se revisa de a una: licencia (código y contenido por separado), qué aporta medido, y si queda.

| Herramienta | Licencia verificada | Estado | Por qué |
|---|---|---|---|
| [mypaint/mypaint-brushes](https://github.com/mypaint/mypaint-brushes) @ `08da4a4` | ajustes de pinceles: CC0 1.0 (`Licenses.dep5`); el resto del repo, GPL-2+ | **adoptada**: 7 `.myb` de `brushes/classic` en `kernel_ai/artistic/pinceles/` | dan cinco medios (óleo, acuarela, carbonilla, lápiz, tinta) que antes no existían; prueba `tests/test_medios.py`. Traducción aproximada: no se reproducen las dinámicas de presión y velocidad. No se copió código. |
| [mypaint/libmypaint](https://github.com/mypaint/libmypaint) | ISC (según el listado; sin revisar el archivo) | no adoptada | es C: habría que compilarla para Windows, Linux, macOS y Android; la traducción de ajustes alcanza por ahora. |
