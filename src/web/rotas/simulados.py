"""Rotas de simulados, correcao e relatorio."""

from __future__ import annotations

import requests
from flask import (
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)

from src import quiz as quiz_mod
from src.llm_client import listar_questoes_geradas
from src.report import Report
from src.rotulos import rotulo_habilidade, rotulo_nivel, rotulo_tipo_erro
from src.web.formatacao import formatar_data_hora
from src.web.historico import carregar_historico
from src.web.rotas.comum import (
    AREAS_INFO,
    _contexto_quiz,
    _definir_cookie,
    _linhas_por_chave,
    _modo_demo,
    _opcoes_form,
    _questoes_para_sessao,
    _sessao_ou_404,
    _store,
    _validar_filtros,
    _valores_form,
    bp,
)


@bp.get("/")
def index():
    demo = _modo_demo()
    stats = quiz_mod.estatisticas_banco(demo=demo)
    if demo:
        geradas = []
    else:
        try:
            geradas = listar_questoes_geradas()
        except (OSError, ValueError):
            geradas = []
    areas = []
    for area, total in stats["areas"].items():
        info = AREAS_INFO.get(
            area,
            {"sigla": area[:2].upper(), "classe": "outra", "descricao": ""},
        )
        areas.append(
            {
                "nome": area,
                "total": total,
                "percentual": (
                    total / stats["total"] * 100 if stats["total"] else 0
                ),
                **info,
            }
        )
    return render_template(
        "index.html",
        stats=stats,
        areas=areas,
        historico=carregar_historico(limite=3),
        geradas_pendentes=sum(
            1 for questao in geradas if questao.get("verificada") != "sim"
        ),
    )


@bp.get("/simulado/novo")
def novo_simulado():
    valores = _valores_form(request.args)
    if _modo_demo() and not request.args:
        valores["quantidade"] = "3"
    opcoes = _opcoes_form()
    return render_template(
        "novo.html",
        valores=valores,
        opcoes=opcoes,
        erros=[],
        prefill=bool(request.args),
    )


@bp.post("/simulado/novo")
def criar_simulado():
    demo = _modo_demo()
    valores = _valores_form(request.form)
    opcoes = _opcoes_form()
    valores, filtros_busca, erros = _validar_filtros(valores)

    if not erros:
        questoes = quiz_mod.carregar_questoes(**filtros_busca, demo=demo)
        if not questoes:
            erros.append(
                "Nenhuma questão encontrada com esses filtros. "
                "Tente ampliar a seleção."
            )
        else:
            selecionadas = _questoes_para_sessao(
                questoes,
                int(valores["quantidade"]),
                valores["embaralhar"],
            )
            sessao = _store().criar(
                selecionadas,
                {
                    **filtros_busca,
                    "quantidade": len(selecionadas),
                    "embaralhar": valores["embaralhar"],
                    "com_figuras": valores["com_figuras"],
                    "demo": demo,
                },
            )
            resposta = redirect(url_for("rotas.simulado", sessao_id=sessao.id))
            return _definir_cookie(resposta, sessao.id)

    return (
        render_template(
            "novo.html",
            valores=valores,
            opcoes=opcoes,
            erros=erros,
            prefill=True,
        ),
        400,
    )


@bp.get("/api/contagem")
def api_contagem():
    valores = _valores_form(request.args)
    _, filtros_busca, erros = _validar_filtros(valores)
    if erros:
        return jsonify({"total": 0, "erro": erros[0]}), 400
    try:
        total = len(
            quiz_mod.carregar_questoes(**filtros_busca, demo=_modo_demo())
        )
    except (OSError, ValueError):
        return jsonify({"total": 0, "erro": "Não foi possível ler o banco."}), 500
    return jsonify({"total": total})


@bp.get("/simulado/<sessao_id>")
def simulado(sessao_id: str):
    sessao = _sessao_ou_404(sessao_id)
    if sessao.estado == "finalizada":
        return redirect(url_for("rotas.relatorio", sessao_id=sessao.id))
    contexto = _contexto_quiz(sessao)
    if contexto["questao"] is None:
        abort(404)
    return render_template("quiz.html", **contexto)


@bp.post("/simulado/<sessao_id>/responder")
def responder(sessao_id: str):
    sessao = _sessao_ou_404(sessao_id)
    alternativa = request.form.get("alternativa", "")
    try:
        _store().responder(sessao, alternativa)
    except ValueError as exc:
        flash(str(exc), "erro")
    return redirect(url_for("rotas.simulado", sessao_id=sessao.id))


@bp.post("/simulado/<sessao_id>/erro")
def classificar_erro(sessao_id: str):
    sessao = _sessao_ou_404(sessao_id)
    tipo_erro = request.form.get("tipo", "").strip().lower()
    try:
        _store().classificar_erro(sessao, tipo_erro or None)
    except ValueError as exc:
        flash(str(exc), "erro")
        return redirect(url_for("rotas.simulado", sessao_id=sessao.id))
    if sessao.estado == "finalizada":
        return redirect(url_for("rotas.relatorio", sessao_id=sessao.id))
    return redirect(url_for("rotas.simulado", sessao_id=sessao.id))


@bp.post("/simulado/<sessao_id>/proxima")
def proxima(sessao_id: str):
    sessao = _sessao_ou_404(sessao_id)
    try:
        _store().avancar(sessao)
    except ValueError as exc:
        flash(str(exc), "erro")
        return redirect(url_for("rotas.simulado", sessao_id=sessao.id))
    if sessao.estado == "finalizada":
        return redirect(url_for("rotas.relatorio", sessao_id=sessao.id))
    return redirect(url_for("rotas.simulado", sessao_id=sessao.id))


@bp.post("/simulado/<sessao_id>/encerrar")
def encerrar(sessao_id: str):
    sessao = _sessao_ou_404(sessao_id)
    _store().encerrar(sessao)
    return redirect(url_for("rotas.relatorio", sessao_id=sessao.id))


@bp.get("/imagem-proxy")
def imagem_proxy():
    """Serve imagens do enem.dev via proxy para evitar problemas de CORS no navegador."""
    from urllib.parse import unquote, urlparse

    url = request.args.get("url", "").strip()
    if not url:
        return jsonify({"erro": "URL não informada"}), 400

    partes = urlparse(url)
    if partes.scheme != "https" or not partes.hostname:
        return jsonify({"erro": "URL inválida"}), 400
    host = partes.hostname.lower()
    if host != "enem.dev" and not host.endswith(".enem.dev"):
        return jsonify({"erro": "Host não permitido"}), 403

    try:
        resp = requests.get(url, timeout=15)
        resp.raise_for_status()
    except Exception as exc:
        return jsonify({"erro": f"Não foi possível baixar a imagem: {exc}"}), 502

    from flask import Response

    return Response(
        resp.content,
        content_type=resp.headers.get("Content-Type", "image/png"),
        headers={
            "Cache-Control": "public, max-age=86400",
            "Referrer-Policy": "no-referrer",
        },
    )


@bp.get("/simulado/<sessao_id>/relatorio")
def relatorio(sessao_id: str):
    sessao = _sessao_ou_404(sessao_id)
    if sessao.estado != "finalizada":
        if sessao.respondidas >= sessao.total and sessao.total:
            _store().encerrar(sessao)
        else:
            return redirect(url_for("rotas.simulado", sessao_id=sessao.id))

    questoes_por_id = {
        questao["id_questao"]: questao for questao in sessao.questoes
    }
    report = Report(sessao.respostas)
    por_area = Report.acertos_por_area(sessao.respostas, questoes_por_id)
    por_nivel = Report.acertos_por_nivel(sessao.respostas, questoes_por_id)
    por_habilidade = Report.acertos_por_habilidade_area(
        sessao.respostas, questoes_por_id
    )
    tipos_erro = report.tipos_erro_frequentes()

    areas = _linhas_por_chave(por_area, lambda chave: chave)
    niveis = _linhas_por_chave(
        por_nivel,
        rotulo_nivel,
        ordem=["facil", "medio", "dificil", "nao_classificado"],
    )
    habilidades = _linhas_por_chave(
        por_habilidade,
        lambda chave: f"{chave[0]} · {rotulo_habilidade(chave[1])}",
    )
    total_erros = sum(tipos_erro.values())
    erros = [
        {
            "rotulo": rotulo_tipo_erro(tipo),
            "total": total,
            "percentual": (total / total_erros * 100) if total_erros else 0,
        }
        for tipo, total in sorted(tipos_erro.items(), key=lambda item: -item[1])
    ]
    duracao = 0.0
    if sessao.finalizada_em:
        duracao = (sessao.finalizada_em - sessao.criada_em).total_seconds()

    return render_template(
        "relatorio.html",
        sessao=sessao,
        total=report.total_questoes(),
        acertos=report.total_acertos(),
        percentual=report.percentual_acertos(),
        tempo_medio=report.tempo_medio(),
        areas=areas,
        niveis=niveis,
        habilidades=habilidades,
        erros=erros,
        sugestoes=Report.sugerir_revisao(sessao.respostas, questoes_por_id),
        duracao=duracao,
        data_formatada=formatar_data_hora(
            sessao.finalizada_em.isoformat() if sessao.finalizada_em else None
        ),
    )
