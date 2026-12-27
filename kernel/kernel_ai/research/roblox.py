"""Investigación de juegos de Roblox con sus APIs PÚBLICAS de lectura (listados «Top», fichas y miniaturas): solo MECÁNICAS y métricas
de popularidad. No se copian textos, imágenes ni código de ningún juego: de cada ficha se conservan etiquetas de diseño y la evidencia
(palabras sueltas). Una ficha por pedido, con pausa entre pedidos; sin cuenta ni cookies."""
from __future__ import annotations

import uuid

from . import mechanics
from .http import FetchError, Polite

EXPLORE = "https://apis.roblox.com/explore-api/v1/get-sorts?sessionId={sid}"
DETAILS = "https://games.roblox.com/v1/games?universeIds={ids}"
ICONS = "https://thumbnails.roblox.com/v1/games/icons?universeIds={ids}&returnPolicy=PlaceHolder&size=256x256&format=Png&isCircular=false"
DEFAULT_SORTS = ("top-playing-now", "top-trending", "up-and-coming", "top-revisited")


def top_games(client: Polite, sorts=DEFAULT_SORTS, n=30) -> list[dict]:
    """Une los listados pedidos, sin repetir juegos. -> [{universe_id, name, players, likes_ratio, genre_l1, sorts}] por jugadores."""
    d = client.get(EXPLORE.format(sid=uuid.uuid4()), accept=("application/json",)).json()
    seen = {}
    for s in d.get("sorts", []):
        if s.get("sortId") not in sorts:
            continue
        for g in s.get("games") or []:
            u = g["universeId"]
            up, dn = g.get("totalUpVotes") or 0, g.get("totalDownVotes") or 0
            e = seen.setdefault(u, {"universe_id": u, "name": g.get("name", ""), "players": 0, "likes_ratio": None, "genre_l1": g.get("genreL1", ""), "sorts": [],
                                    "sponsored": bool(g.get("isSponsored"))})
            e["players"] = max(e["players"], g.get("playerCount") or 0)
            e["likes_ratio"] = round(up / (up + dn), 3) if up + dn >= 100 else e["likes_ratio"]
            e["sorts"].append(s["sortId"])
    games = [g for g in seen.values() if not g["sponsored"]]            # los patrocinados son anuncios, no popularidad orgánica
    return sorted(games, key=lambda g: -g["players"])[:n]


def game_details(client: Polite, universe_ids, batch=20) -> dict:
    """-> {universe_id: {description, genre_l1, max_players, visits, favorites, playing, created, updated}}"""
    out = {}
    ids = list(universe_ids)
    for i in range(0, len(ids), batch):
        try:
            d = client.get(DETAILS.format(ids=",".join(str(x) for x in ids[i:i + batch])), accept=("application/json",)).json()
        except FetchError as e:
            if e.kind in ("rate_limited", "forbidden"):
                break                                                   # no se insiste: se informa lo que se alcanzó a leer
            raise
        for g in d.get("data", []):
            out[g["id"]] = {"description": g.get("description") or "", "genre_l1": g.get("genre_l1") or "", "max_players": g.get("maxPlayers"), "visits": g.get("visits"),
                            "favorites": g.get("favoritedCount"), "playing": g.get("playing"), "created": g.get("created"), "updated": g.get("updated")}
    return out


def icon_urls(client: Polite, universe_ids) -> dict:
    d = client.get(ICONS.format(ids=",".join(str(x) for x in list(universe_ids)[:50])), accept=("application/json",)).json()
    return {x["targetId"]: x["imageUrl"] for x in d.get("data", []) if x.get("state") == "Completed" and x.get("imageUrl")}


def research(client: Polite, n=30, sorts=DEFAULT_SORTS, icons=0) -> dict:
    """Pipeline completo: listados → fichas → mecánicas (+ rasgos visuales de los primeros `icons` íconos, en memoria)."""
    games = top_games(client, sorts, n)
    det = game_details(client, [g["universe_id"] for g in games])
    rows = []
    for g in games:
        d = det.get(g["universe_id"], {})
        mech = mechanics.extract(g["name"], d.get("description", ""), d.get("genre_l1") or g["genre_l1"])
        rows.append({**{k: g[k] for k in ("universe_id", "name", "players", "likes_ratio", "genre_l1", "sorts")}, "visits": d.get("visits"), "favorites": d.get("favorites"),
                     "max_players": d.get("max_players"), "has_description": bool(d.get("description")), "mechanics": mech})
    rep = {"kind": "estimated", "source": "apis públicas de Roblox (explore-api, games, thumbnails)", "n": len(rows), "games": rows,
           "aggregate": mechanics.aggregate([{"players": r["players"], "mechanics": r["mechanics"]} for r in rows]),
           "limits": ["Las etiquetas salen de nombre, descripción y género públicos con un léxico: es una estimación, no el código ni el diseño real del juego.",
                      "La popularidad es un instante (jugadores al momento de consultar)."]}
    if icons:
        from .images import analyze_image_url
        urls = icon_urls(client, [g["universe_id"] for g in games[:icons]])
        vis = []
        for u, url in list(urls.items())[:icons]:
            try:
                vis.append({"universe_id": u, **analyze_image_url(client, url, source={"origin": "roblox-icon"}, compact=True)})
            except FetchError:
                continue
        rep["icons_visual"] = vis
    return rep
