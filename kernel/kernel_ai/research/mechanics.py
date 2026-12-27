"""Mecánicas de juego a partir de texto público (nombre + descripción + género) con un léxico es/en. Es una ESTIMACIÓN: etiqueta
rasgos de diseño (género, bucle, economía, social, sesión) y guarda solo las palabras que sirvieron de evidencia, no el texto."""
from __future__ import annotations

import math
import re
from collections import Counter

FAMILIES = {
    "genre": {
        "simulator": r"simulator|simulador|simulation|\bsim\b", "tycoon": r"tycoon|magnate", "obby": r"\bobby\b|parkour|obstacle|obst[aá]culos",
        "tower_defense": r"tower defen[cs]e|defensa de torres|\btd\b", "survival": r"surviv|sobreviv", "horror": r"horror|scary|terror|jumpscare|haunted",
        "roleplay": r"role-?play|\brp\b|hangout|avatar", "fighting_pvp": r"\bpvp\b|fight|battle|combat|arena|sword|duel|boxing|pelea",
        "shooter": r"shooter|\bfps\b|\bguns?\b|weapons?|sniper|disparos", "racing": r"\brac(e|es|ing)\b|drift|vehicles?|carrera",
        "sports": r"soccer|football|basketball|baseball|golf|sports|f[uú]tbol", "rpg_adventure": r"\brpg\b|quests?|dungeons?|adventure|bosses|boss|raids?|aventura|misi[oó]n",
        "party_minigames": r"mini-?games?|party|rounds?|ronda", "building_sandbox": r"\bbuild|sandbox|creative|construc",
        "pets_collect": r"\bpets?\b|\beggs?\b|hatch|adopt|mascotas?|huevos?", "fashion_social": r"fashion|outfits?|dress|clothing|thrift|boutique|style",
        "cooking_service": r"cook|restaurant|chef|cafe|bakery|pizza|burger", "music_dance": r"music|band|rhythm|dance|piano|sing",
    },
    "loop": {
        "collect_items": r"collect|gather|pick ?up|loot|recolect", "hatch_open": r"hatch|crack|open (eggs?|crates?|cases?|boxes)|gacha|\bspin|\broll\b",
        "upgrade": r"upgrade|level ?up|power ?up|mejora", "rebirth_prestige": r"rebirth|prestige|ascend|renac", "trade": r"\btrad(e|es|ing)\b|swap|marketplace|intercambi",
        "compete_rank": r"compet|leaderboard|\brank|top players|win rounds|clasific", "craft": r"craft|forge|recipes?|combine|fusion",
        "build_decorate": r"\bbuild|decorate|design|customi[sz]e|decor", "defend": r"defend|protect|waves?\b", "escape": r"escape|run away|hide|flee|huir",
        "explore": r"explor|discover|new worlds?|map", "fight_enemies": r"\bkill|defeat|monsters?|zombies?|enem(y|ies)|slay|\bmobs?\b",
        "farm_idle": r"\bfarm|\bidle|\bafk|\bauto|grind|\bmin(e|ing)\b|harvest", "unlock": r"unlock|new areas?|zones?|desbloque", "quests_missions": r"quests?|missions?|tasks?|objectives?",
        "race_speed": r"\bspeed|fastest|\bdash", "win_rounds": r"win (rounds?|matches)|survive (the )?rounds?|last (one )?standing",
    },
    "economy": {
        "cash_coins": r"cash|coins?|money|gold|dinero|monedas", "gems_premium": r"gems?|diamonds?|robux|premium|game ?pass", "boosts_luck": r"luck|boosts?|multipliers?|\bx\d\b|\b\dx\b|double",
        "codes": r"\bcodes?\b|c[oó]digos?", "limited_events": r"limited|events?|seasonal|new update|evento",
    },
    "social": {
        "friends_coop": r"friends?|co-?op|team|party|together|amigos", "clans_groups": r"clans?|guilds?", "leaderboards": r"leaderboards?|\branks?\b",
        "trading_market": r"\btrad(e|es|ing)\b|marketplace", "roleplay_chat": r"chat|role-?play|hangout",
    },
    "session": {
        "rounds": r"rounds?|matches|ronda", "daily_rewards": r"daily|log-?in|streak|diari", "offline_progress": r"offline|\bafk|idle|while you",
        "short_sessions": r"\bquick|\bshort\b|\bfast\b|minutes?",
    },
}
# Etiquetas cuyas palabras casi no tienen otro sentido: una sola mención ya cuenta. Las demás (explore, friends, build, sports…) piden ≥ `min_strength`.
SPECIFIC = {"genre:tycoon", "genre:obby", "genre:tower_defense", "genre:horror", "genre:simulator", "genre:pets_collect", "loop:hatch_open", "loop:rebirth_prestige", "loop:trade",
            "loop:craft", "loop:upgrade", "loop:farm_idle", "economy:codes", "economy:gems_premium", "session:daily_rewards", "session:offline_progress", "social:clans_groups",
            "social:trading_market"}
_RX = {fam: {tag: re.compile(rx, re.I) for tag, rx in d.items()} for fam, d in FAMILIES.items()}


def extract(name: str, description: str = "", genre: str = "") -> dict:
    """-> {familia: {etiqueta: {'evidence': [palabras], 'strength': 1..5}}, kind, method}.
    `strength` = palabras distintas que la respaldan (máx. 3) + 2 si aparece en el nombre o el género oficial: una mención suelta vale poco."""
    text = f"{name}\n{description}\n{genre}"
    head = f"{name}\n{genre}"
    out = {"kind": "estimated", "method": "léxico es/en sobre nombre, descripción y género públicos"}
    for fam, d in _RX.items():
        tags = {}
        for tag, rx in d.items():
            hits = sorted({m.group(0).lower().strip() for m in rx.finditer(text)})
            if hits:
                tags[tag] = {"evidence": hits[:4], "strength": min(len(hits), 3) + (2 if rx.search(head) else 0)}
        out[fam] = tags
    return out


def aggregate(games: list[dict], min_strength: int = 2) -> dict:
    """games: [{'players': int, 'mechanics': extract(...)}] -> frecuencia ponderada por log(jugadores) de cada etiqueta + combinaciones frecuentes.
    Cuentan las etiquetas con `strength >= min_strength` (una mención suelta de una palabra ambigua no basta; las de `SPECIFIC` valen con una)."""
    tot = sum(math.log10(max(g.get("players", 0), 10)) for g in games) or 1.0
    fam_w, pair = {}, Counter()
    for g in games:
        w = math.log10(max(g.get("players", 0), 10))
        tags = []
        for fam in FAMILIES:
            for t, info in g["mechanics"].get(fam, {}).items():
                if info["strength"] >= (1 if f"{fam}:{t}" in SPECIFIC else min_strength):
                    fam_w.setdefault(fam, Counter())[t] += w
                    tags.append(f"{fam}:{t}")
        for i in range(len(tags)):
            for j in range(i + 1, len(tags)):
                pair[(tags[i], tags[j])] += w
    patterns = {fam: [{"tag": t, "share": round(v / tot, 3)} for t, v in c.most_common()] for fam, c in fam_w.items()}
    combos = [{"tags": list(k), "share": round(v / tot, 3)} for k, v in pair.most_common(15)]
    return {"n_games": len(games), "min_strength": min_strength, "patterns": patterns, "top_combos": combos}
