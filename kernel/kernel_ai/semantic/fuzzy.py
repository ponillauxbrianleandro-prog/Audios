"""Tolerancia a errores de tipeo para los pedidos (sin IA externa): distancia de Damerau-Levenshtein contra el vocabulario propio."""
from __future__ import annotations


def distance(a: str, b: str, limit: int) -> int:
    """Cuántos errores de tipeo (cambiar, sobrar, faltar o invertir una letra) separan dos palabras; corta al pasar `limit`."""
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    prev2, prev = None, list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        cur = [i] + [0] * len(b)
        for j in range(1, len(b) + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                cur[j] = min(cur[j], prev2[j - 2] + 1)
        if min(cur) > limit:
            return limit + 1
        prev2, prev = prev, cur
    return prev[-1]


_CONFUSED = {frozenset(p) for p in (("b", "v"), ("s", "z"), ("s", "c"), ("c", "k"), ("g", "j"), ("i", "y"))}     # faltas comunes en español


def _plausible(word: str, key: str) -> bool:
    """¿Parece un error de tipeo y no otra palabra? Cambiar una letra en una palabra corta suele dar OTRA palabra (caballo/cabello)."""
    if len(word) < 8 and len(word) == len(key):
        diff = [(a, b) for a, b in zip(word, key) if a != b]
        if len(diff) == 1:
            return frozenset(diff[0]) in _CONFUSED
    if len(word) == 5:                                # muy corta: solo una letra que faltó (bosqe -> bosque)
        return len(key) == 6 and word[-1] == key[-1]
    return True


def closest(word: str, vocabulary, *, min_len: int = 5, long_len: int = 10, same_initial: bool = True) -> str | None:
    """La palabra conocida más parecida, si es claramente un error de tipeo (1 error; 2 en palabras largas). Si hay empate, ninguna."""
    if len(word) < min_len or not word.isalpha():
        return None
    limit = 2 if len(word) >= long_len else 1
    best, found = limit + 1, set()
    for key in vocabulary:
        if len(key) < 4 or (same_initial and key[0] != word[0]):
            continue
        d = distance(word, key, limit)
        if d > limit or not _plausible(word, key):
            continue
        if d < best:
            best, found = d, {key}
        elif d == best:
            found.add(key)
    if not found:
        return None
    stems = {k.rstrip("s") for k in found}
    return sorted(found, key=len)[0] if len(stems) == 1 else None
