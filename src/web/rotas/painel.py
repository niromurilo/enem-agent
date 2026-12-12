"""Rotas de historico e visao geral do banco de questoes."""

from __future__ import annotations

import json
from datetime import datetime

from flask import Response, flash, redirect, render_template, request, url_for
from flask.typing import ResponseReturnValue

from src import quiz as quiz_mod
from src.web.historico import (
    carregar_historico,
    gravar_registros,
    ler_registros,
    mesclar_registros,
    montar_evolucao,
    montar_exportacao,
    validar_registros,
)
from src.web.rotas.comum import NIVEIS_VALIDOS, _modo_demo, bp

LIMITE_IMPORTACAO_BYTES = 900_000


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


@bp.get("/historico/exportar")
def exportar_historico() -> ResponseReturnValue:
    """Exporta o histórico atual em JSON."""
    if _modo_demo():
        flash("A exportação do histórico fica indisponível no modo demonstração.", "info")
        return redirect(url_for("rotas.historico"))
    dados = montar_exportacao(ler_registros())
    corpo = json.dumps(dados, ensure_ascii=False, indent=2)
    nome = f"enem-agent-historico-{datetime.now():%Y-%m-%d}.json"
    resposta = Response(
        corpo,
        mimetype="application/json",
        content_type="application/json; charset=utf-8",
    )
    resposta.headers["Content-Disposition"] = (
        f'attachment; filename="{nome}"'
    )
    return resposta


@bp.post("/historico/importar")
def importar_historico() -> ResponseReturnValue:
    """Importa registro(s) do histórico a partir de um arquivo JSON."""
    if _modo_demo():
        flash("A importação do histórico fica indisponível no modo demonstração.", "info")
        return redirect(url_for("rotas.historico"))
    arquivo = request.files.get("arquivo")
    if arquivo is None or not arquivo.filename:
        flash("Selecione um arquivo JSON para importar.", "erro")
        return redirect(url_for("rotas.historico"))
    if not arquivo.filename.lower().endswith(".json"):
        flash("O arquivo deve ter a extensão .json.", "erro")
        return redirect(url_for("rotas.historico"))
    try:
        conteudo = arquivo.stream.read(LIMITE_IMPORTACAO_BYTES + 1)
    except Exception:
        flash("Erro ao ler o arquivo.", "erro")
        return redirect(url_for("rotas.historico"))
    if len(conteudo) == 0:
        flash("O arquivo JSON está vazio.", "erro")
        return redirect(url_for("rotas.historico"))
    if len(conteudo) > LIMITE_IMPORTACAO_BYTES:
        flash("O arquivo JSON ultrapassa o limite de 900 KB.", "erro")
        return redirect(url_for("rotas.historico"))
    try:
        texto = conteudo.decode("utf-8-sig")
    except UnicodeDecodeError:
        flash("O arquivo não está em UTF-8 válido.", "erro")
        return redirect(url_for("rotas.historico"))
    try:
        dados = json.loads(texto)
        validos, invalidos = validar_registros(dados)
    except (json.JSONDecodeError, ValueError):
        flash("O arquivo não é um JSON válido de histórico do enem-agent.", "erro")
        return redirect(url_for("rotas.historico"))
    if not validos:
        flash("Nenhum registro válido foi encontrado no arquivo.", "erro")
        return redirect(url_for("rotas.historico"))
    existentes = ler_registros()
    mesclados, ignorados = mesclar_registros(existentes, validos)
    try:
        gravar_registros(mesclados)
    except OSError:
        flash("Não foi possível gravar o histórico importado.", "erro")
        return redirect(url_for("rotas.historico"))
    importados = len(validos) - ignorados
    total_ignorados = invalidos + ignorados
    if importados > 0:
        flash(
            f"Foram importados {importados} registro(s); {total_ignorados} foram ignorado(s).",
            "sucesso",
        )
    else:
        flash(
            f"Nenhum registro novo importado; {total_ignorados} registro(s) ignorado(s).",
            "info",
        )
    return redirect(url_for("rotas.historico"))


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
