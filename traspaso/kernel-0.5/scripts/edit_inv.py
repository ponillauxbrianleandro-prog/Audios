import re
p='kernel_ai/research/investigate.py'; s=open(p,encoding='utf-8').read()
def rep(a,b,n=1):
    global s
    assert s.count(a)==n,(a,s.count(a))
    s=s.replace(a,b)
rep('''Reglas: solo fuentes''','''Idiomas (`idiomas.py`): la frase de la persona va PRIMERO, en su idioma y tal cual; los demás idiomas son pasadas aparte y marcadas. Cada consulta anota idioma y fecha, y cada
hallazgo su tipo de fuente y su relevancia (título contra lo pedido y paleta: no verifica que la imagen muestre el objeto). Lo que la persona rechaza no vuelve.

Reglas: solo fuentes''')
rep('''from . import health as H
''','''from .. import jsonio
from . import health as H
from . import idiomas as ID
''')
start=s.index('def queries_for('); end=s.index('def default_client()')
s=s[:start]+'''def _medidas(kind: str, hat: str, gear: str, name: str, lang: str) -> list[tuple]:
    """Las consultas que salen de lo MEDIDO, escritas en `lang` con los términos del glosario."""
    estilo = ID.termino("pixel art" if kind == "pixel" else "painted character", lang)
    pj = ID.termino("character", lang)
    out = [(f"{ID.termino('sprite sheet', lang)} {pj}" if kind == "pixel" else ID.termino("character sheet", lang), "otras vistas y hojas de modelo del estilo")]
    if hat:
        out.append((f"{ID.termino(hat, lang)} {estilo}", f"referencias de la prenda de cabeza que medí ({hat})"))
    if gear:
        out.append((f"{ID.termino(gear, lang)} {estilo}", f"referencias del objeto que lleva ({gear})"))
    if name:
        out.append((f"{name} {pj}", "otras vistas del personaje por el nombre que le pusiste"))
    return out


def queries_for(*, kind: str = "pixel", card: dict | None = None, name: str = "", text: str = "", by_name: bool = True, max_queries: int = 9, lang: str = "es",
                others: tuple | None = None) -> list[dict]:
    """-> [{q, why, lang, pasada, detectado}]: primero la frase y lo medido en el idioma del pedido; después, aparte, los otros idiomas."""
    card = card or {}
    hat = (card.get("hat") or {}).get("kind")
    hat = HAT_WORDS.get(str(hat), "") if hat and hat != "none" else ""
    gear = next((str(g.get("kind")) for g in card.get("gear", []) if isinstance(g, dict) and g.get("kind")), "")
    nm = clean_query(name, 40) if by_name else ""
    t = clean_query(text, 60)
    det = ID.detectar(t, lang) if t else {"lang": lang, "como": "configuración"}
    mine = det["lang"] if det["lang"] in ID.IDIOMAS else "es"
    primera = [(t, "lo que pediste, tal cual", mine)] if t else []
    primera += [(q, why, mine) for q, why in _medidas(kind, hat, gear, nm, mine)]
    segunda = []
    for otro in (ID.OTROS_POR_DEFECTO.get(mine, ("en",)) if others is None else others):
        if t:
            tr = ID.traducir(t, mine, otro)
            if tr["q"]:
                why = f"lo que pediste, en {ID.NOMBRE.get(otro, otro)}" + (f" (sin traducir: {', '.join(tr['sin_traducir'])})" if tr["sin_traducir"] else "")
                segunda.append((tr["q"], why, otro))
        segunda += [(q, why, otro) for q, why in _medidas(kind, hat, gear, "", otro)]       # el nombre propio no se traduce: ya fue en la primera pasada
    out, seen = [], set()
    n_primera = min(len(primera), max(1, max_queries - 3)) if segunda else max_queries
    for grupo, tope, pasada in ((primera, n_primera, "idioma del pedido"), (segunda, max_queries, "otro idioma")):
        for q, why, lg in grupo[:tope if pasada == "idioma del pedido" else None]:
            q = clean_query(q)
            if q and q.lower() not in seen and len(out) < max_queries:
                seen.add(q.lower())
                out.append({"q": q, "why": why, "lang": lg, "pasada": pasada, "detectado": det["como"]})
    return out


SOURCE_TYPE = {"cleveland": "institucional (museo)", "artic": "institucional (museo)", "openverse": "comunidad", "wikimedia": "comunidad"}


def cargar_rechazados(home) -> list:
    p = Path(home) / "research" / "rechazados.json"
    try:
        d = jsonio.read_json(p)
    except (OSError, ValueError):
        return []
    return [u for u in d.get("urls", []) if isinstance(u, str)] if isinstance(d, dict) else []


def rechazar(home, page_url: str) -> list:
    """La persona dice «esto no es»: ese resultado no vuelve a aparecer."""
    urls = cargar_rechazados(home)
    if page_url and page_url not in urls:
        urls.append(page_url)
        p = Path(home) / "research" / "rechazados.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        jsonio.write_json(p, {"urls": urls})
    return urls


def relevancia(title: str, query: str) -> float:
    """Fracción de las palabras de la consulta que aparecen en el título (sin acentos)."""
    words = [w for w in ID.plano(query).split() if len(w) > 2]
    if not words:
        return 0.0
    t = ID.plano(title)
    return round(sum(w in t for w in words) / len(words), 3)


'''+s[end:]
rep('''    ran: list = []
    for q in queries:''','''    ran: list = []
    today = time.strftime("%Y-%m-%d", time.gmtime())
    rejected = set(cargar_rechazados(home))
    skipped = 0
    for q in queries:''')
rep('''ran.append({"q": q["q"], "why": q.get("why", ""), "found": len(cands), "errors": errors})''','''ran.append({"q": q["q"], "why": q.get("why", ""), "found": len(cands), "errors": errors, "lang": q.get("lang", ""), "pasada": q.get("pasada", ""), "accessed": today})''')
rep('''            seen_urls.add(c.page_url or c.image_url)
''','''            seen_urls.add(c.page_url or c.image_url)
            if c.page_url and c.page_url in rejected:
                skipped += 1
                continue
''')
rep('''"kind": classify(c.title), "query": q["q"], "image_url": c.image_url})''','''"kind": classify(c.title), "query": q["q"], "image_url": c.image_url,
                             "query_lang": q.get("lang", ""), "accessed": today, "source_type": SOURCE_TYPE.get(c.source, "sin clasificar"),
                             "relevance": relevancia(c.title, q["q"])})''')
rep('''    findings.sort(key=lambda f: (f["kind"] != "view", f["source"]))''','''    findings.sort(key=lambda f: (-f["relevance"], f["kind"] != "view", f["source"]))''')
rep('''    total_err = sum(''','''    findings.sort(key=lambda f: (-f["relevance"], f["kind"] != "view",                                     # con la paleta ya medida, a igual título gana la más parecida
                                 f.get("palette_distance") if f.get("palette_distance") is not None else 1e9, f["source"]))
    total_err = sum(''')
rep('''f"Busqué «{r['q']}» ({r['why']}): ''','''f"Busqué «{r['q']}»" + (f" en {ID.NOMBRE.get(r['lang'], r['lang'])}" if r["lang"] else "") + f" ({r['why']}): ''')
rep('''"n_findings": len(findings), "lines": lines,''','''"n_findings": len(findings), "lines": lines, "rechazados_omitidos": skipped,''')
open(p,'w',encoding='utf-8').write(s)
