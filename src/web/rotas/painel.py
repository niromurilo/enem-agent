"""Rotas de historico e visao geral do banco de questoes."""

from __future__ import annotations

from flask import render_template, request

from src import quiz as quiz_mod
from src.web.historico import carregar_historico, montar_evolucao
from src.web.rotas.comum import NIVEIS_VALIDOS, _modo_demo, bp


def _inteiro(valor: object) -> int | None:
    """Converte um argumento de URL em inteiro, sem estourar em lixo."""
    try:
        return int(str(valor))
    except (TypeError, ValueError):
        return None


@bp.get("/historico")
def historico():
    sessoes = carregar_historico(limite=50)
    return render_template(
        "historico.html",
        sessoes=sessoes,
        evolucao=montar_evolucao(sessoes),
        modo_demo=_modo_demo(),
    )


@bp.get("/banco")
def banco() -> str:
    demo = _modo_demo()
    stats = quiz_mod.estatisticas_banco(demo=demo)
    habilidades = quiz_mod.listar_habilidades_disponiveis(demo=demo)
    por_area: dict[str, list[dict]] = {}
    for item in habilidades:
        por_area.setdefault(item["area"], []).append(item)

    texto = str(request.args.get("q") or "").strip()[:120]
    ano_lido = _inteiro(request.args.get("ano"))
    ano = ano_lido if ano_lido in stats["anos"] else None
    area_lida = str(request.args.get("area") or "").strip()
    area = area_lida if area_lida in stats["areas"] else None
    nivel_lido = str(request.args.get("nivel") or "").strip()
    nivel = nivel_lido if nivel_lido in NIVEIS_VALIDOS else None
    pagina = _inteiro(request.args.get("pagina")) or 1

    resultado = quiz_mod.buscar_questoes(
        texto=texto,
        ano=ano,
        area=area,
        nivel=nivel,
        pagina=pagina,
        demo=demo,
    )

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
        resultado=resultado,
        filtros={"q": texto, "ano": ano, "area": area, "nivel": nivel},
    )
