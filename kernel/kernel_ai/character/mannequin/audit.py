"""Auditorías del maniquí: miden el dibujo terminado, no confían en que «por construcción» alcance.

Cada medida tiene su control: las pruebas (`tests/test_mannequin_audit.py`) las corren sobre cuadros buenos (deben pasar) y sobre cuadros ROTOS a propósito
(un hueso estirado, un pie que patina, una pieza flotando: deben fallar)."""
from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi

BONES = ("upper_l", "fore_l", "upper_r", "fore_r", "thigh_l", "shin_l", "thigh_r", "shin_r")


def bone_deviation(rigs: list) -> float:
    """Cuánto se aparta (en %) el largo de cualquiera de los 8 huesos largos, entre cuadros, del largo que tiene en el primero."""
    L = np.array([[r.bone_lengths()[b] for b in BONES] for r in rigs], np.float64)
    return float(np.max(np.abs(L / L[0] - 1.0)) * 100.0)


def _contiguous(contact: np.ndarray) -> np.ndarray:
    """Índices de los cuadros de apoyo en orden cíclico (si el apoyo cruza el fin del ciclo, los de adelante se corren un ciclo)."""
    n = len(contact)
    idx = np.nonzero(contact)[0]
    if len(idx) == 0 or len(idx) == n:
        return idx.astype(np.float64)
    start = next(i for i in range(n) if not contact[i])           # primer cuadro SIN apoyo: desde ahí se recorre el ciclo
    order = [(start + k) % n for k in range(n)]
    pos = {f: k for k, f in enumerate(order)}
    return np.array(sorted(pos[i] for i in idx), np.float64)


def foot_slide(rigs: list) -> float:
    """Patinaje del pie de apoyo, en % de la altura del cuerpo. Mientras el talón (tobillo) o la punta tocan el suelo, ese punto tiene que avanzar
    en línea recta a velocidad CONSTANTE (la del suelo que pasa por abajo en un ciclo «en el lugar»): se ajusta una recta (x, z) en función del cuadro
    y se mide lo que el punto se aparta de ella (el peor de los puntos y de los pies)."""
    worst = 0.0
    for side in ("l", "r"):
        for key, tol in (("an_", 0.006), ("toe_", 0.006)):
            P = np.array([r.J[key + side] for r in rigs], np.float64)
            y = P[:, 1]
            contact = y <= y.min() + tol
            if contact.sum() < 3:
                continue
            t = _contiguous(contact)
            order = np.nonzero(contact)[0]
            n = len(rigs)
            start = next((i for i in range(n) if not contact[i]), 0)
            seq = sorted(order, key=lambda i: (i - start) % n)
            H = P[seq][:, [0, 2]]
            A = np.stack([t, np.ones_like(t)], 1)
            coef, *_ = np.linalg.lstsq(A, H, rcond=None)
            res = A @ coef - H
            worst = max(worst, 100.0 * float(np.sqrt(np.mean((res ** 2).sum(1)))))
    return worst


def body_mask(r: dict) -> np.ndarray:
    """Máscara del cuerpo sin la luz propia (el fogonazo del arma): una chispa que sale del cañón no es «una pieza suelta» ni parte del esqueleto."""
    m = r["mask"] > 0.5
    roles = list(r.get("roles", []))
    if "flash" in roles:
        m = m & (r["role"] != roles.index("flash"))
    return m


def components(mask: np.ndarray, min_frac: float = 0.002) -> int:
    """Piezas conectadas del dibujo (más de una = algo flota o se cortó)."""
    m = mask > 0.5
    lab, n = ndi.label(m, structure=np.ones((3, 3), bool))
    if n <= 1:
        return n
    sizes = ndi.sum(m, lab, range(1, n + 1))
    return int((sizes >= max(4, min_frac * m.sum())).sum())


def reach_ok(rigs: list) -> bool:
    return all(all(bool(v) for v in getattr(r, "reach_ok", {}).values()) for r in rigs)


def clip_report(name: str, rigs: list, masks: list, card: dict) -> dict:
    return {"clip": name, "frames": len(rigs), "bone_dev_pct": round(bone_deviation(rigs), 3),
            "foot_slide_pct": round(foot_slide(rigs), 3) if name in ("walk", "run") else None,
            "components_max": max(components(m) for m in masks), "reach_ok": reach_ok(rigs)}


LIMITS = {"bone_dev_pct": 3.0, "foot_slide_pct": 2.5, "components_max": 1}


def passes(rep: dict) -> tuple[bool, list]:
    bad = []
    if rep["bone_dev_pct"] > LIMITS["bone_dev_pct"]:
        bad.append(f"el largo de un hueso cambia {rep['bone_dev_pct']} % (máx. {LIMITS['bone_dev_pct']} %)")
    if rep.get("foot_slide_pct") is not None and rep["foot_slide_pct"] > LIMITS["foot_slide_pct"]:
        bad.append(f"el pie de apoyo patina {rep['foot_slide_pct']} % de la altura")
    if rep["components_max"] > LIMITS["components_max"]:
        bad.append(f"el dibujo tiene {rep['components_max']} piezas sueltas")
    if not rep.get("reach_ok", True):
        bad.append("un brazo o una pierna no llegó a donde la pose lo pedía")
    return (not bad), bad


# ------------------------------------------------------------------------------------------------------------------ legibilidad de una pose
# Un crítico del cuadro fijo: ¿se ven la cara, las dos manos, los dos pies y lo que lleva en la mano? Mide áreas del mapa de piezas del render (nada de mirar imágenes del usuario).
READ_PARTS = {"head": ("head",), "hands": ("hand_l", "hand_r"), "feet": ("foot_l", "foot_r"), "arms": ("arm_l", "arm_r"), "legs": ("leg_l", "leg_r")}


def part_areas(r: dict) -> dict:
    """Área visible de cada pieza en el render, como fracción del alto al cuadrado (así no depende del tamaño del cuadro)."""
    m = r["mask"] > 0.5
    H = float(m.shape[0])
    names = list(r["parts"])
    part = r["part"]
    out = {}
    for n in names:
        out[n] = float(((part == names.index(n)) & m).sum()) / (H * H)
    held = 0.0
    for i, role in enumerate(r.get("roles", [])):
        if role.startswith("g") and role[1:2].isdigit():
            held += float(((r["role"] == i) & m).sum()) / (H * H)
    out["_held"] = held
    return out


def readability(r: dict, ref: dict) -> dict:
    """Legibilidad de la pose (0..1) contra las áreas `ref` del mismo personaje de frente, sin pose. Una pieza cuenta como «a la vista» si muestra al menos el 80 %
    de lo que mostraría de frente (hay vistas de costado, donde por definición se ve menos). -> {score, head, hands, feet, arms, legs, held, notes}."""
    a = part_areas(r)

    def vis(group):
        v = []
        for n in READ_PARTS[group]:
            base = ref.get(n, 0.0)
            v.append(1.0 if base <= 1e-6 else min(1.0, a.get(n, 0.0) / (0.8 * base)))
        return float(np.mean(v)) if v else 1.0

    face = r.get("face") or {}
    eyes = int("eye_l" in face) + int("eye_r" in face)
    head = {2: 1.0, 1: 0.8}.get(eyes, 0.15)                                  # de espaldas no se lee la cara; de tres cuartos se ve un ojo y está bien
    out = {"head": head, "hands": vis("hands"), "feet": vis("feet"), "arms": vis("arms"), "legs": vis("legs")}
    hb = ref.get("_held", 0.0)
    out["held"] = 1.0 if hb <= 1e-6 else float(min(1.0, a.get("_held", 0.0) / (0.8 * hb)))
    w = {"head": 0.28, "hands": 0.22, "feet": 0.12, "arms": 0.10, "legs": 0.10, "held": 0.18}
    out["score"] = round(sum(w[k] * out[k] for k in w), 3)
    notes = []
    for k, label in (("head", "la cara"), ("hands", "las manos"), ("feet", "los pies"), ("held", "lo que lleva en la mano")):
        if out[k] < 0.6:
            notes.append(f"{label} casi no se ve")
    out["notes"] = notes
    for k in w:
        out[k] = round(float(out[k]), 3)
    return out
