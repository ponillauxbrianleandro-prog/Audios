# Registro de dependencias (07 §2 C)

Las versiones y huellas del motor están en `engine/versions.lock.json` y `engine/requirements.lock.txt`. «Mantenimiento» no se midió para las que ya estaban.

| Paquete o dato | Origen | Versión | Licencia | Para qué | Compatibilidad / seguridad | Decisión |
|---|---|---|---|---|---|---|
| numpy, pillow, scipy | PyPI | ≥1.26 / ≥10 / ≥1.11 | BSD / MIT-CMU / BSD | núcleo | también Termux y Android | se usa |
| starlette, uvicorn | PyPI | ≥0.37 / ≥0.30 | BSD | servidor local | solo escucha en la máquina | se usa |
| torch | PyPI | ≥2.2 | BSD | entrenar (opcional) | no va en el APK | se usa |
| Godot | godotengine.org | 4.8 | MIT | juegos | huella fija (TOFU) | se usa |
| Blender | blender.org | 4.5.18 LTS | GPL (herramienta aparte, no se enlaza) | 3D | solo PC, huella oficial | se usa |
| Ucupaint | extensions.blender.org | 3.0.2 | GPL | capas de pintura | dentro de Blender | se usa |
| Wikcionario en español (kaikki.org/Wiktextract) | https://kaikki.org/eswiktionary/ | extracto semanal | CC BY-SA 4.0 | diccionario es | la huella queda dentro de la base; atribución en `meta.licencias` | se usa |
| Wikcionario en inglés (ídem) | https://kaikki.org/dictionary/English/ | extracto semanal | CC BY-SA 4.0 | inglés moderno | ídem | se usa |
| WordNet | princeton.edu / paquete Debian `wordnet-base` | 3.0 | WordNet 3.0 | diccionario en | archivo fijo | se usa |
| API de Wiktionary y Wikipedia | *.wiktionary.org, *.wikipedia.org | — | CC BY-SA | buscar palabras nuevas | solo https, sin datos de la persona, una pausa por sitio | se usa |
| Modelos de visión (`kernel_ai/ojos/catalogo.py`, `tools/fetch_models.py`) | ver catálogo | fija | ver catálogo | ver referencias | huella fija; no generan imágenes | se usa |
| llama.cpp + Qwen3-4B | ver abajo | fijada | MIT y Apache-2.0 | partir pedidos en ideas | solo texto, solo 127.0.0.1 | se usa (PC) |
| Diffusers, ControlNet, IP-Adapter, ComfyUI, LoRA de imágenes | — | — | — | IA generativa de imágenes | — | **no se usa, por decisión del usuario** |

## Fase 2: lenguaje local (medido el 2026-12-31 en 4 núcleos, 15 GB, sin GPU)
| Qué | Origen | Versión fijada | Licencia | Medición |
|---|---|---|---|---|
| llama.cpp (`llama-server`) | https://github.com/ggml-org/llama.cpp | commit `43f93ee8f1614e5d9b8af3ffa3be8af5c21d8100` | MIT | compila en ~3 min, 21 MB, estático |
| Qwen3-4B Q4_K_M | https://huggingface.co/Qwen/Qwen3-4B-GGUF (rev. `bc640142`) | SHA-256 `7485fe6f…34fdf5`, 2,5 GB | Apache-2.0 | ~10 tokens/s; 10–21 s por pedido; en 3 pedidos, 0 citas falsas y todo cubierto |

Redactando requisitos libremente el mismo modelo **inventó** mecánicas e imágenes; por eso solo se le permite citar (`lengua/modelo.py`).
