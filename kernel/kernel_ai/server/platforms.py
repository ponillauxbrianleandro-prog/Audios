"""Cuestionario de plataforma: de las respuestas del usuario (dónde publicar, 2D/3D/híbrido, idioma…) a un PLAN claro:
qué exportador usa Kernel, qué entrega, qué hace Kernel y qué le toca al usuario (cuentas, firmas, tarifas) — sin prometer lo que no se verificó.

El plan es solo datos: la interfaz lo muestra, la línea de comandos lo imprime y el exportador lo lee. Cada afirmación sobre lo que Kernel hace
corresponde a un exportador que existe; lo demás se declara como pendiente o como tarea de la persona."""
from __future__ import annotations

PLATFORMS = ("roblox", "steam", "play_store", "other")
DIMENSIONS = ("2d", "3d", "hybrid")
OTHER_TARGETS = ("web", "desktop", "itch")
ARCHETYPES = {"roblox": ("collector",), "steam": ("platformer2d", "explore3d"), "play_store": ("platformer2d", "explore3d"), "other": ("platformer2d", "explore3d")}

# Sin estas respuestas no hay plan posible: la interfaz no pide el plan hasta tenerlas (así no manda pedidos que sabe que el servidor va a rechazar).
REQUIRED = ("platform", "dimension", "target")

QUESTIONS = [
    {"id": "platform", "es": "¿Dónde querés publicar el juego?", "en": "Where do you want to publish the game?", "options": [
        {"value": "roblox", "es": "Roblox (proyecto Rojo)", "en": "Roblox (Rojo project)"},
        {"value": "steam", "es": "Steam (PC)", "en": "Steam (PC)"},
        {"value": "play_store", "es": "Google Play Store (Android)", "en": "Google Play Store (Android)"},
        {"value": "other", "es": "Otra (web, itch.io, escritorio)", "en": "Other (web, itch.io, desktop)"}]},
    {"id": "dimension", "es": "¿2D, 3D o híbrido? (híbrido = base 3D gris simple + pintura a mano encima)", "en": "2D, 3D or hybrid? (hybrid = simple gray 3D base + hand-painted look)", "options": [
        {"value": "2d", "es": "2D", "en": "2D"}, {"value": "3d", "es": "3D", "en": "3D"}, {"value": "hybrid", "es": "Híbrido", "en": "Hybrid"}],
     "only_for": ("steam", "play_store", "other")},
    {"id": "target", "es": "¿Qué formato de entrega?", "en": "Which delivery format?", "options": [
        {"value": "web", "es": "Web (HTML5)", "en": "Web (HTML5)"}, {"value": "desktop", "es": "Escritorio (Windows/Linux/macOS)", "en": "Desktop (Windows/Linux/macOS)"},
        {"value": "itch", "es": "itch.io (zip por plataforma)", "en": "itch.io (zip per platform)"}], "only_for": ("other",)},
    {"id": "lang", "es": "¿Idioma del juego?", "en": "Game language?", "options": [{"value": "es", "es": "Español", "en": "Spanish"}, {"value": "en", "es": "Inglés", "en": "English"}]},
    {"id": "has_account", "es": "¿Ya tenés la cuenta de desarrollador de esa tienda?", "en": "Do you already have that store's developer account?", "options": [
        {"value": "yes", "es": "Sí", "en": "Yes"}, {"value": "no", "es": "Todavía no", "en": "Not yet"}]},
]

# Qué hace cada exportador hoy. `status`: verified (probado acá con herramientas reales), prepared (generado pero no verificable en esta máquina), planned (todavía no existe).
EXPORTERS = {
    "roblox_rojo": {"status": "verified", "es": "Proyecto Rojo (Luau): lógica, servidor, interfaz y mundo generados y probados con Lune sobre un runtime simulado.",
                    "en": "Rojo project (Luau): logic, server, interface and world generated and tested with Lune on a simulated runtime."},
    "godot_project": {"status": "planned", "es": "Proyecto de Godot con el arte pintado por Kernel y presets de exportación.", "en": "Godot project with Kernel-painted art and export presets."},
}

PLAN_DATA = {
    "roblox": {
        "exporter": "roblox_rojo", "targets": ["rbxl"],
        "kernel_does": {"es": ["Genera el proyecto Rojo completo (zonas, compañeros, huevos, mejoras, renacer, misiones, códigos, interfaz).", "Lo verifica: construye el lugar, corre 80 pruebas Luau, formato y lint.",
                               "Escribe README.md y DESIGN.md (qué se investigó y qué se implementó)."],
                        "en": ["Generates the full Rojo project (zones, companions, eggs, upgrades, rebirth, quests, codes, interface).", "Verifies it: builds the place, runs 80 Luau tests, format and lint.",
                               "Writes README.md and DESIGN.md (what was researched and what was implemented)."]},
        "you_do": {"es": ["Abrir el proyecto en Roblox Studio (con Rojo) y jugarlo: Kernel no puede correr Studio en Linux.", "Cambiar los códigos y textos de ejemplo antes de publicar.",
                          "Publicar desde el Creator Hub, completar el cuestionario de la experiencia y subir ícono y miniaturas.", "Decidir si hay compras (pases, productos): Kernel no crea ninguna."],
                   "en": ["Open the project in Roblox Studio (with Rojo) and play it: Kernel cannot run Studio on Linux.", "Change the sample codes and texts before publishing.",
                          "Publish from the Creator Hub, fill in the experience questionnaire and upload icon and thumbnails.", "Decide whether there are purchases (passes, products): Kernel creates none."]},
        "limits": {"es": ["El equilibrio está modelado con un jugador-robot, no medido con personas.", "La interfaz se probó sin errores, pero no se vio dentro de Studio."],
                   "en": ["Balance is modeled with a robot player, not measured with people.", "The interface was tested for errors but not seen inside Studio."]},
    },
    "steam": {
        "exporter": "godot_project", "targets": ["windows", "linux", "macos"],
        "kernel_does": {"es": ["Genera un proyecto de Godot (2D, 3D o híbrido) con arte pintado en tu estilo.", "Prepara los presets de exportación de escritorio."],
                        "en": ["Generates a Godot project (2D, 3D or hybrid) with art painted in your style.", "Prepares the desktop export presets."]},
        "you_do": {"es": ["Crear la cuenta de Steamworks y pagar la tarifa de la aplicación.", "Preparar la página de la tienda (imágenes de cápsula con los tamaños que pide Steam) y la clasificación por edad.",
                          "Subir las compilaciones con steamcmd (la integración con el SDK de Steam no viene incluida)."],
                   "en": ["Create the Steamworks account and pay the app fee.", "Prepare the store page (capsule images in Steam's required sizes) and the age rating.",
                          "Upload builds with steamcmd (Steam SDK integration is not included)."]},
        "limits": {"es": ["Solo se verifica la exportación de Linux en esta máquina; Windows y macOS quedan preparados sin verificar."], "en": ["Only the Linux export is verified on this machine; Windows and macOS are prepared but unverified."]},
    },
    "play_store": {
        "exporter": "godot_project", "targets": ["android_aab"],
        "kernel_does": {"es": ["Genera un proyecto de Godot (2D, 3D o híbrido) con arte pintado en tu estilo.", "Prepara el preset de exportación para Android."],
                        "en": ["Generates a Godot project (2D, 3D or hybrid) with art painted in your style.", "Prepares the Android export preset."]},
        "you_do": {"es": ["Aceptar tú mismo las licencias del SDK de Android e instalar el SDK y el JDK donde vayas a compilar el AAB.", "Crear tu llave de firma (keystore) y guardarla: sin ella no podés actualizar la app.",
                          "Crear la cuenta de Google Play Console, completar clasificación de contenido, política de privacidad y seguridad de los datos, y probar en una pista interna."],
                   "en": ["Accept the Android SDK licenses yourself and install the SDK and JDK where you will build the AAB.", "Create your signing key (keystore) and keep it: without it you cannot update the app.",
                          "Create the Google Play Console account, complete content rating, privacy policy and data safety, and test on an internal track."]},
        "limits": {"es": ["El AAB no se compila ni se prueba en esta máquina: queda preparado y sin verificar."], "en": ["The AAB is neither built nor tested on this machine: prepared but unverified."]},
    },
    "other": {
        "exporter": "godot_project", "targets": ["web", "desktop", "itch"],
        "kernel_does": {"es": ["Genera un proyecto de Godot (2D, 3D o híbrido) con arte pintado en tu estilo.", "Prepara los presets de exportación según el formato elegido."],
                        "en": ["Generates a Godot project (2D, 3D or hybrid) with art painted in your style.", "Prepares export presets for the chosen format."]},
        "you_do": {"es": ["Subir el resultado al sitio que elijas (itch.io, tu web).", "Probar el juego en los navegadores o sistemas donde lo vayas a publicar."],
                   "en": ["Upload the result to the site you choose (itch.io, your website).", "Test the game on the browsers or systems where you will publish it."]},
        "limits": {"es": ["La exportación web y de Linux se verifican acá; el resto queda preparado."], "en": ["Web and Linux exports are verified here; the rest is prepared."]},
    },
}


def questions(lang: str = "es", answers: dict | None = None) -> list[dict]:
    """Preguntas aplicables a las respuestas dadas (algunas solo tienen sentido para ciertas plataformas)."""
    lang = lang if lang in ("es", "en") else "es"
    platform = (answers or {}).get("platform")
    out = []
    for q in QUESTIONS:
        if q.get("only_for") and platform not in q["only_for"]:
            continue
        out.append({"id": q["id"], "text": q[lang], "required": q["id"] in REQUIRED, "options": [{"value": o["value"], "label": o[lang]} for o in q["options"]]})
    return out


def validate(answers: dict) -> list[str]:
    errs = []
    if not isinstance(answers, dict):
        return ["las respuestas tienen que ser un objeto"]
    platform = answers.get("platform")
    if platform not in PLATFORMS:
        errs.append(f"platform: tiene que ser uno de {', '.join(PLATFORMS)}")
        return errs
    for q in QUESTIONS:
        if q.get("only_for") and platform not in q["only_for"]:
            continue
        v = answers.get(q["id"])
        if v is not None and v not in [o["value"] for o in q["options"]]:
            errs.append(f"{q['id']}: valor inválido {v!r}")
    if platform != "roblox" and answers.get("dimension") is None:
        errs.append("dimension: falta elegir 2D, 3D o híbrido")
    if platform == "other" and answers.get("target") is None:
        errs.append("target: falta elegir el formato de entrega")
    return errs


def plan(answers: dict, lang: str = "es") -> dict:
    """Plan de entrega para las respuestas dadas. Lanza ValueError si faltan o son inválidas."""
    errs = validate(answers)
    if errs:
        raise ValueError("; ".join(errs))
    lang = lang if lang in ("es", "en") else "es"
    p = answers["platform"]
    data = PLAN_DATA[p]
    exporter = EXPORTERS[data["exporter"]]
    dimension = answers.get("dimension") or "3d"
    targets = list(data["targets"])
    if p == "other":
        targets = {"web": ["web"], "desktop": ["windows", "linux", "macos"], "itch": ["web", "windows", "linux", "macos"]}[answers["target"]]
    you_do = list(data["you_do"][lang])
    if answers.get("has_account") == "no" and p != "roblox":
        you_do.insert(0, "Todavía no tenés la cuenta de la tienda: es lo primero que hay que hacer (Kernel no puede crearla por vos)." if lang == "es"
                      else "You do not have the store account yet: it is the first thing to do (Kernel cannot create it for you).")
    archetypes = list(ARCHETYPES[p])
    return {"platform": p, "dimension": None if p == "roblox" else dimension, "lang": answers.get("lang") or lang, "exporter": data["exporter"], "exporter_status": exporter["status"],
            "exporter_note": exporter[lang], "archetypes": archetypes, "targets": targets, "kernel_does": data["kernel_does"][lang], "you_do": you_do, "limits": data["limits"][lang],
            "ready": exporter["status"] in ("verified", "prepared")}
