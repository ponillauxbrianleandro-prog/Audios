"""GameSpec: lo que hay que saber para construir un juego, independiente de la plataforma de destino."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

PLATFORMS = ("roblox", "godot-pc", "godot-android", "web", "itch")
ARCHETYPES = ("collector",)
LANGS = ("es", "en")


@dataclass
class GameSpec:
    name: str = "Jardín de Luz"
    archetype: str = "collector"        # bucle de juego (ver library.ARCHETYPES)
    theme: str = "luz"                  # léxico de zonas/compañeros
    lang: str = "es"
    seed: int = 7
    platform: str = "roblox"
    palette: list = field(default_factory=list)   # colores de la cápsula de estilo: «#rrggbb» o {hex, weight, …}
    style_name: str = ""
    mechanics: dict = field(default_factory=dict)  # patrones investigados que el diseño recoge (ver design.py)
    tuning: dict = field(default_factory=dict)     # cifras de equilibrio que reemplazan las de fábrica
    codes: list | None = None
    renderer: str = "auto"      # Godot: auto (forward_plus en PC, mobile en celulares) | forward_plus | mobile | gl_compatibility (solo si se pide)

    def validate(self) -> list[str]:
        errs = []
        if not self.name.strip() or len(self.name) > 60:
            errs.append("name: entre 1 y 60 caracteres")
        if self.archetype not in ARCHETYPES:
            errs.append(f"archetype: {self.archetype!r} no existe (opciones: {', '.join(ARCHETYPES)})")
        if self.lang not in LANGS:
            errs.append(f"lang: {self.lang!r} no existe (opciones: {', '.join(LANGS)})")
        if self.renderer not in ("auto", "forward_plus", "mobile", "gl_compatibility"):
            errs.append(f"renderer: {self.renderer!r} no existe (opciones: auto, forward_plus, mobile, gl_compatibility)")
        if self.platform not in PLATFORMS:
            errs.append(f"platform: {self.platform!r} no existe (opciones: {', '.join(PLATFORMS)})")
        for c in self.palette:
            hx = c if isinstance(c, str) else (c.get("hex") if isinstance(c, dict) else None)
            if not isinstance(hx, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", hx):
                errs.append(f"palette: color no válido {c!r}")
                break
        for code in self.codes or []:
            if not isinstance(code, dict) or not re.fullmatch(r"[A-Z0-9]{3,20}", str(code.get("code", ""))) or not isinstance(code.get("reward"), dict):
                errs.append(f"codes: entrada no válida {code!r}")
                break
        from . import collector  # import tardío: collector importa este módulo
        errs += collector.validate_tuning(self.tuning)
        return errs

    def palette_entries(self) -> list[dict]:
        """Paleta normalizada: lista de {hex, weight}."""
        out = []
        for c in self.palette:
            e = {"hex": c.lower(), "weight": 1.0} if isinstance(c, str) else dict(c, hex=str(c["hex"]).lower())
            e.setdefault("weight", 1.0)
            out.append(e)
        return out

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "GameSpec":
        known = {f for f in cls.__dataclass_fields__}
        return cls(**{k: v for k, v in d.items() if k in known})
