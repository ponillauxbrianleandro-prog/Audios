def ed(p, a, b, n=1):
    s = open(p, encoding='utf-8').read()
    assert s.count(a) == n, (p, a, s.count(a))
    open(p, 'w', encoding='utf-8').write(s.replace(a, b))
p = 'kernel_ai/research/idiomas.py'
ed(p, '    {"es": "soldado",', '''    {"es": "sombrero vaquero", "en": "cowboy hat", "pt": "chapéu de vaqueiro", "fr": "chapeau de cow-boy", "de": "cowboyhut", "it": "cappello da cowboy", "sr": "kaubojski šešir"},
    {"es": "gorra", "en": "cap", "pt": "boné", "fr": "casquette", "de": "mütze", "it": "berretto", "sr": "kačket"},
    {"es": "capucha", "en": "hood", "pt": "capuz", "fr": "capuche", "de": "kapuze", "it": "cappuccio", "sr": "kapuljača"},
    {"es": "máscara", "en": "mask", "pt": "máscara", "fr": "masque", "de": "maske", "it": "maschera", "sr": "maska"},
    {"es": "pistola", "en": "pistol", "pt": "pistola", "fr": "pistolet", "de": "pistole", "it": "pistola", "sr": "pištolj"},
    {"es": "insignia", "en": "badge", "pt": "distintivo", "fr": "insigne", "de": "abzeichen", "it": "distintivo", "sr": "značka"},
    {"es": "bolsa de cinturón", "en": "pouch", "pt": "bolsa de cinto", "fr": "sacoche", "de": "gürteltasche", "it": "marsupio", "sr": "torbica"},
    {"es": "funda", "en": "holster", "pt": "coldre", "fr": "étui", "de": "holster", "it": "fondina", "sr": "futrola"},
    {"es": "soldado",''')
p = 'kernel_ai/research/investigate.py'
ed(p, '''gear = next((str(g.get("kind")) for''', '''gear = next((str(g.get("kind")).replace("_", " ") for''')
ed('kernel_ai/character/atelier.py', 'by_name=bool(s.get("research_by_name", True))),', 'by_name=bool(s.get("research_by_name", True)), lang=str(s.get("lang") or "es")),')
p = 'kernel_ai/character/replica_research.py'
ed(p, 'name=nombre, by_name=bool(por_nombre))\n', 'name=nombre, by_name=bool(por_nombre), lang=_idioma(_paths.home()))\n')
ed(p, 'def investigar(nombre_o_ruta', '''def _idioma(home) -> str:
    """El idioma configurado en la app (el mismo `settings.json` del servidor); «es» si no hay."""
    from ..core import jsonio
    try:
        return str(jsonio.read_json(Path(home) / "settings.json").get("lang") or "es")
    except (OSError, ValueError, AttributeError):
        return "es"


def investigar(nombre_o_ruta''')
