"""Blueprint da interface web, organizado por area funcional.

O blueprint mantem o nome ``rotas`` para preservar os endpoints usados
pelos templates (``url_for("rotas.index")`` e equivalentes).
"""

from __future__ import annotations

from src.web.rotas import geracao, painel, simulados
from src.web.rotas.comum import bp

__all__ = ["bp", "geracao", "painel", "simulados"]
