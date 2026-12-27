"""De la investigación al diseño: qué se aprendió de los juegos más jugados y qué hizo (o no) el juego generado con eso.

La investigación (`kernel_ai.research.roblox`) devuelve, por familia (género, bucle, economía, social, sesión), qué porcentaje de los juegos más jugados
muestra cada rasgo. Este módulo lo cruza con lo que la plantilla «coleccionista» realmente implementa, y lo deja por escrito:

  · implementado — con el módulo de la plantilla y las pruebas que lo cubren (las pruebas se comprueban contra los archivos reales);
  · parcial / no implementado — con el motivo, sin disimular;
  · fuera del arquetipo — otros géneros (combate, terror, carreras…) que este generador no produce.

No se copia nada de ningún juego: solo se usan convenciones de género (bucles y economías que ningún estudio posee). Nombres, mundo, compañeros,
interfaz, números y código son propios y salen de la especificación (`GameSpec`)."""
from __future__ import annotations

from pathlib import Path

TEMPLATE = Path(__file__).parent / "templates" / "roblox_collector"

# etiqueta de la investigación → (estado, cómo (es), how (en), módulos de src/ que lo implementan, pruebas de tests/ que lo cubren)
IMPLEMENTED: dict[str, tuple] = {
    "genre:simulator": ("implemented", "Bucle de simulador: recoger → vender → mejorar → renacer, con números que crecen de forma exponencial.",
                        "Simulator loop: collect → sell → upgrade → rebirth, with exponentially growing numbers.", ["Economy", "Game"], ["logic_test", "game_test", "balance_test"]),
    "genre:pets_collect": ("implemented", "Compañeros («wisps») de 8 especies × 6 rarezas, dibujados con piezas y distintos en cada juego; se consiguen en huevos y se fusionan.",
                           "Companions (“wisps”) of 8 species × 6 rarities, built from parts and different in each game; hatched from eggs and fused.",
                           ["Collection", "Gacha", "WispModel"], ["logic_test", "content_test"]),
    "loop:collect_items": ("implemented", "Motas de luz que se recogen por cercanía (imán), validado en el servidor; la bolsa tiene tope y se vende en el farol.",
                           "Light motes collected by proximity (magnet), validated on the server; the bag has a cap and is sold at the lantern.", ["Game", "Economy"], ["game_test", "server_test"]),
    "loop:hatch_open": ("implemented", "Cuatro huevos (uno por zona) y uno de gemas, con probabilidades en una tabla, garantía («piedad») y un huevo gratis de bienvenida.",
                        "Four eggs (one per zone) plus a gem egg, with a probability table, pity guarantee and a free welcome egg.", ["Gacha"], ["logic_test", "content_test", "client_test"]),
    "loop:upgrade": ("implemented", "Cinco mejoras (bolsa, velocidad, imán, valor, suerte) con costo creciente y tope.",
                     "Five upgrades (bag, speed, magnet, value, luck) with growing cost and a cap.", ["Economy", "Game"], ["logic_test", "game_test", "client_test"]),
    "loop:rebirth_prestige": ("implemented", "«Amanecer»: renacer reinicia la partida a cambio de un multiplicador permanente, gemas y más casillas de compañeros.",
                              "“Dawn”: rebirth resets the run for a permanent multiplier, gems and more companion slots.", ["Rebirth", "Game"], ["logic_test", "game_test", "balance_test"]),
    "loop:craft": ("implemented", "Fusión: 3 compañeros iguales dan uno de nivel superior.", "Fusion: 3 identical companions make one of a higher tier.", ["Collection"], ["logic_test", "client_test"]),
    "loop:unlock": ("implemented", "Cuatro zonas que se abren con monedas y renacimientos, cada una con más valor por mota.",
                    "Four zones unlocked with coins and rebirths, each with a higher value per mote.", ["Zones", "Game"], ["logic_test", "game_test", "balance_test"]),
    "loop:quests_missions": ("implemented", "Tres misiones por día, generadas por la fecha (todos los servidores generan las mismas).",
                             "Three quests per day, generated from the date (every server generates the same ones).", ["Quests"], ["logic_test", "client_test"]),
    "loop:farm_idle": ("implemented", "Los compañeros equipados producen monedas solos y se cobran ganancias sin conexión (con tope y rendimiento parcial).",
                       "Equipped companions earn coins on their own, and offline earnings are paid (capped, partial efficiency).", ["Economy", "Game"], ["game_test", "server_test"]),
    "loop:compete_rank": ("implemented", "Tablero global de motas recogidas (OrderedDataStore) y panel de posiciones.", "Global leaderboard of motes collected (OrderedDataStore) and a ranking panel.",
                          ["Main", "Panels"], ["server_test", "client_test"]),
    "economy:cash_coins": ("implemented", "Monedas como moneda principal y gemas como moneda premium que se gana jugando.", "Coins as the main currency and gems as a premium currency earned by playing.",
                           ["Economy", "Profile"], ["logic_test", "content_test"]),
    "economy:codes": ("implemented", "Códigos canjeables una vez por jugador, con vencimiento opcional.", "Codes redeemable once per player, with optional expiry.", ["Codes"], ["logic_test", "client_test"]),
    "economy:limited_events": ("implemented", "Evento por reloj (mismo en todos los servidores) con más valor y más motas, y baliza comunitaria.",
                               "Clock-driven event (same on every server) with more value and more motes, plus a community beacon.", ["Events"], ["logic_test", "game_test"]),
    "economy:boosts_luck": ("implemented", "Suerte que sube la probabilidad de rarezas altas: mejora permanente, premio de código y beneficio del servidor.",
                            "Luck that raises the odds of high rarities: permanent upgrade, code reward and a server-wide buff.", ["Economy", "Gacha", "Events"], ["logic_test", "game_test"]),
    "session:daily_rewards": ("implemented", "Premio diario con racha (día UTC): reclamar días seguidos la sube, faltar uno la reinicia.", "Daily reward with a streak (UTC day): consecutive claims raise it, a missed day resets it.",
                              ["Daily"], ["logic_test", "client_test"]),
    "session:offline_progress": ("implemented", "Ganancias sin conexión al volver.", "Offline earnings when the player returns.", ["Economy", "Game"], ["server_test", "game_test"]),
    "social:leaderboards": ("implemented", "Tablero global y «leaderstats» visibles en la lista de jugadores.", "Global leaderboard and leaderstats visible in the player list.", ["Main", "Panels"], ["server_test", "client_test"]),
    "social:friends_coop": ("partial", "Hay cooperación pasiva: lo que recogen todos en el servidor llena una baliza que da suerte a todos. No hay equipos, grupos ni misiones en conjunto.",
                            "Passive cooperation only: what everyone collects on the server fills a beacon that gives everyone luck. There are no teams, parties or group quests.",
                            ["Events", "Game"], ["logic_test", "game_test"]),
}

# etiqueta → motivo (es, en) por el que NO se implementa dentro de este arquetipo
NOT_IMPLEMENTED: dict[str, tuple] = {
    "loop:trade": ("No implementado: el intercambio entre jugadores necesita confirmación doble, límites y defensa contra estafas; es la función con más riesgo de abuso y no se improvisa. Queda para una segunda versión.",
                   "Not implemented: player trading needs double confirmation, limits and scam protection; it is the feature most prone to abuse and is not improvised. Left for a second version."),
    "social:trading_market": ("No implementado (ver intercambio).", "Not implemented (see trading)."),
    "economy:gems_premium": ("Las gemas existen y se ganan jugando, pero no hay compras con Robux ni pases de pago: es una decisión comercial del dueño y se configura en el Creator Hub.",
                             "Gems exist and are earned by playing, but there are no Robux purchases or game passes: that is the owner's commercial decision, configured in the Creator Hub."),
    "loop:build_decorate": ("No implementado: construcción libre o decoración de terrenos no forma parte del arquetipo coleccionista.", "Not implemented: free building or plot decoration is not part of the collector archetype."),
    "genre:building_sandbox": ("No implementado: ver construcción.", "Not implemented: see building."),
    "social:clans_groups": ("No implementado: los clanes necesitan servicios propios (listas, roles, moderación).", "Not implemented: clans need their own services (lists, roles, moderation)."),
}

OUT_OF_SCOPE_ES = "Fuera del arquetipo: este generador produce juegos de recolección y progreso, no de este género."
OUT_OF_SCOPE_EN = "Outside the archetype: this generator makes collection-and-progress games, not this genre."

ORIGINALITY_ES = ("Nada de este juego se copia de otro: nombres, mundo, compañeros, interfaz, números y código salen de la especificación (semilla y paleta) y se generan en "
                  "el proyecto. De la investigación solo se usan convenciones de género —bucles y economías que ningún estudio posee—, nunca textos, imágenes, modelos ni código ajenos.")
ORIGINALITY_EN = ("Nothing in this game is copied from another: names, world, companions, interface, numbers and code come from the specification (seed and palette) and are "
                  "generated into the project. Only genre conventions are taken from the research — loops and economies nobody owns — never anyone's text, images, models or code.")

LIMITS_ES = ["Las etiquetas salen de nombre, descripción y género públicos con un léxico: es una estimación, no el diseño real de cada juego.",
             "La popularidad es una foto del momento de la consulta.",
             "Que un patrón sea frecuente no prueba que haga divertido a un juego: la diversión y la retención solo se miden con jugadores reales.",
             "El equilibrio de la economía está modelado con un jugador-robot (pruebas `balance_test`), no medido con personas."]
LIMITS_EN = ["Tags come from public names, descriptions and genres through a lexicon: an estimate, not each game's real design.",
             "Popularity is a snapshot of the moment of the query.",
             "A pattern being common does not prove it makes a game fun: fun and retention are only measured with real players.",
             "Economy balance is modeled with a robot player (`balance_test`), not measured with people."]

FAMILY_NAMES = {"genre": ("Género", "Genre"), "loop": ("Bucle de juego", "Game loop"), "economy": ("Economía", "Economy"), "social": ("Social", "Social"), "session": ("Sesión", "Session")}
STATUS_NAMES = {"implemented": ("implementado", "implemented"), "partial": ("parcial", "partial"), "not_implemented": ("no implementado", "not implemented"),
                "out_of_scope": ("fuera del arquetipo", "outside the archetype")}


def validate_capabilities(template: Path | None = None) -> list[str]:
    """Comprueba que todo lo que se afirma como implementado apunta a módulos y pruebas que existen en la plantilla."""
    root = Path(template) if template else TEMPLATE
    src = {p.name.split(".")[0] for p in (root / "src").rglob("*.luau")}
    tests = {p.stem for p in (root / "tests").glob("*.luau")}
    errors = []
    for tag, (_status, how_es, how_en, modules, test_names) in IMPLEMENTED.items():
        if not how_es or not how_en:
            errors.append(f"{tag}: falta la explicación")
        errors += [f"{tag}: el módulo «{m}» no existe en src/" for m in modules if m not in src]
        errors += [f"{tag}: la prueba «{t}» no existe en tests/" for t in test_names if t not in tests]
    for tag in NOT_IMPLEMENTED:
        if tag in IMPLEMENTED:
            errors.append(f"{tag}: figura como implementado y como no implementado")
    return errors


def decide(tag: str) -> dict:
    """Decisión para una etiqueta: estado, explicación (es/en), módulos y pruebas."""
    if tag in IMPLEMENTED:
        status, es, en, modules, tests = IMPLEMENTED[tag]
        return {"status": status, "es": es, "en": en, "modules": list(modules), "tests": list(tests)}
    if tag in NOT_IMPLEMENTED:
        es, en = NOT_IMPLEMENTED[tag]
        return {"status": "not_implemented", "es": es, "en": en, "modules": [], "tests": []}
    return {"status": "out_of_scope", "es": OUT_OF_SCOPE_ES, "en": OUT_OF_SCOPE_EN, "modules": [], "tests": []}


def brief(research: dict, min_share: float = 0.03, per_family: int = 8) -> dict:
    """Resumen de diseño a partir de una investigación (`roblox.research(...)`): patrones frecuentes y qué se hizo con cada uno.

    Devuelve solo cifras agregadas (sin nombres de juegos). `coverage` = fracción del peso de los patrones frecuentes que el juego implementa por completo o en parte."""
    agg = research["aggregate"]
    decisions, covered, total = [], 0.0, 0.0
    for fam, rows in agg["patterns"].items():
        for row in rows[:per_family]:
            if row["share"] < min_share:
                continue
            tag = f"{fam}:{row['tag']}"
            d = decide(tag)
            decisions.append({"tag": tag, "family": fam, "share": row["share"], **d})
            total += row["share"]
            if d["status"] in ("implemented", "partial"):
                covered += row["share"] * (1.0 if d["status"] == "implemented" else 0.5)
    decisions.sort(key=lambda d: (-d["share"], d["tag"]))
    return {
        "kind": "estimated",
        "n_games": agg["n_games"],
        "queried_at_utc": research.get("queried_at_utc"),
        "source": research.get("source"),
        "min_share": min_share,
        "decisions": decisions,
        "coverage": round(covered / total, 3) if total else 0.0,
        "top_combos": agg.get("top_combos", [])[:6],
        "limits": {"es": LIMITS_ES, "en": LIMITS_EN},
    }


def markdown(b: dict, game: str, lang: str = "es") -> str:
    """DESIGN.md del proyecto exportado (es o en)."""
    es = lang == "es"
    i = 0 if es else 1
    L = []
    L.append(f"# {game} — {'diseño a partir de la investigación' if es else 'design from research'}\n")
    L.append(("Generado por Kernel. Resume qué se observó en los juegos más jugados de Roblox (solo mecánicas, vía las APIs públicas de lectura) y qué hizo este juego con eso.\n"
              if es else "Generated by Kernel. Summarizes what was observed in Roblox's most played games (mechanics only, through the public read APIs) and what this game did with it.\n"))
    L.append(f"## {'Qué se investigó' if es else 'What was researched'}\n")
    when = b.get("queried_at_utc") or ("sin fecha" if es else "undated")
    L.append(f"- {b['n_games']} {'juegos de los listados «top» (sin anuncios)' if es else 'games from the “top” lists (no ads)'} · {when}")
    L.append(f"- {'Tipo de dato' if es else 'Kind of data'}: **{'estimación' if es else 'estimate'}** ({'etiquetas por léxico sobre nombre, descripción y género públicos' if es else 'lexicon tags over public name, description and genre'})")
    L.append(f"- {'Cobertura del juego sobre los patrones frecuentes' if es else 'Game coverage of the frequent patterns'}: **{round(b['coverage'] * 100)} %** "
             f"({'implementado = 100 %, parcial = 50 %' if es else 'implemented = 100 %, partial = 50 %'})\n")
    L.append(f"## {'Decisiones' if es else 'Decisions'}\n")
    L.append(f"| {'Patrón' if es else 'Pattern'} | {'Frecuencia' if es else 'Share'} | {'Estado' if es else 'Status'} | {'Qué se hizo' if es else 'What was done'} | {'Dónde y qué lo prueba' if es else 'Where and what tests it'} |")
    L.append("|---|---|---|---|---|")
    for d in b["decisions"]:
        where = ""
        if d["modules"] or d["tests"]:
            where = f"`{'`, `'.join(d['modules'])}` · {'pruebas' if es else 'tests'}: `{'`, `'.join(d['tests'])}`"
        L.append(f"| {d['tag']} | {round(d['share'] * 100)} % | {STATUS_NAMES[d['status']][i]} | {(d['es'] if es else d['en']).replace('|', '/')} | {where} |")
    L.append("")
    if b.get("top_combos"):
        L.append(f"## {'Combinaciones frecuentes' if es else 'Frequent combinations'}\n")
        for c in b["top_combos"]:
            L.append(f"- {' + '.join(c['tags'])} — {round(c['share'] * 100)} %")
        L.append("")
    L.append(f"## {'Qué es original' if es else 'What is original'}\n")
    L.append((ORIGINALITY_ES if es else ORIGINALITY_EN) + "\n")
    L.append(f"## {'Límites' if es else 'Limits'}\n")
    for line in b["limits"]["es" if es else "en"]:
        L.append(f"- {line}")
    L.append("")
    return "\n".join(L)
