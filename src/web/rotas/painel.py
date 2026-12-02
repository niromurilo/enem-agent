"""Rotas de historico e visao geral do banco de questoes."""

from __future__ import annotations

from flask import render_template

from src import quiz as quiz_mod
from src.web.historico import carregar_historico
from src.web.rotas.comum import _modo_demo, bp


@bp.get("/historico")
def historico():
    return render_template(
        "historico.html",
        sessoes=carregar_historico(limite=50),
    )


@bp.get("/banco")
def banco() -> str:
    demo = _modo_demo()
    stats = quiz_mod.estatisticas_banco(demo=demo)
    habilidades = quiz_mod.listar_habilidades_disponiveis(demo=demo)
    por_area: dict[str, list[dict]] = {}
    for item in habilidades:
        por_area.setdefault(item["area"], []).append(item)
    return render_template(
        "banco.html",
        stats=stats,
        habilidades_por_area=por_area,
        cobertura_nivel=(
            stats["com_nivel"] / stats["total"] * 100 if stats["total"] else 0
        ),
        cobertura_habilidade=(
            stats["com_habilidade"] / stats["total"] * 100 if stats["total"] else 0
        ),
    )
