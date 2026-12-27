"""Mecánicas de juegos desde wikis MediaWiki / Wikipedia, leyendo SOLO el texto introductorio en memoria (no se guarda el texto):
de él salen etiquetas de diseño con su evidencia (`mechanics.extract`). Las wikis tras un desafío anti-bots (p. ej. Fandom con Cloudflare)
quedan fuera: el cliente cortés no las lee si su robots.txt no se puede obtener."""
from __future__ import annotations

import urllib.parse as up

from . import mechanics
from .http import Polite


def mediawiki_extract(client: Polite, api_url: str, title: str, chars: int = 4000) -> str:
    """Texto plano de una página (extensión TextExtracts; en Wikipedia, Fandom y wiki.gg)."""
    q = up.urlencode({"action": "query", "prop": "extracts", "explaintext": 1, "titles": title, "redirects": 1, "exchars": chars, "format": "json", "formatversion": 2})
    pages = (client.get(f"{api_url}?{q}", accept=("application/json",)).json().get("query") or {}).get("pages", [])
    return (pages[0].get("extract") or "") if pages else ""


def wikipedia_summary(client: Polite, title: str, lang: str = "en") -> str:
    d = client.get(f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{up.quote(title.replace(' ', '_'), safe='')}", accept=("application/json",)).json()
    return d.get("extract") or ""


def game_mechanics(client: Polite, game: str, *, api_url: str | None = None, title: str | None = None, lang: str = "en") -> dict:
    """-> {'source', 'mechanics', 'chars_read', 'text_stored': False}"""
    if api_url:
        text, where = mediawiki_extract(client, api_url, title or game), api_url
    else:
        text, where = wikipedia_summary(client, title or game, lang), f"https://{lang}.wikipedia.org"
    return {"game": game, "source": {"wiki": where, "title": title or game}, "mechanics": mechanics.extract(game, text), "chars_read": len(text), "text_stored": False}
