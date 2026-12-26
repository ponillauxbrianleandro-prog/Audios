"""Errores con mensaje para la persona: se muestran tal cual (sin nombre de clase ni traza). Todo lo demás es un fallo inesperado."""


class UserError(ValueError):
    """Pedido inválido o imposible por algo que la persona puede corregir (falta un estilo, nombre inválido, archivo que no es imagen…)."""
