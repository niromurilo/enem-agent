"""Rotas de simulados, correcao e relatorio."""

from __future__ import annotations

from urllib.parse import urljoin, urlparse

import requests
from flask import (
    abort,
    current_app,
    flash,
    jsonify,
    make_response,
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
from src.web.historico import _numero, carregar_historico, carregar_sessao_historico
from src.web.revisao import indice_de_questoes, montar_revisao
from src.web.rotas.comum import (
    AREAS_INFO,
    _contexto_quiz,
    _definir_cookie,
    _ler_cookie_ultima_sessao,
    _limpar_cookie_ultima_sessao,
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
    stats_filtros = quiz_mod.estatisticas_filtros(demo=demo)
    if demo:
        geradas = []
    else:
        try:
            geradas = listar_questoes_geradas()
        except (OSError, ValueError):
            geradas = []
    areas = []
    for area, total in stats_filtros["areas"].items():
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

    # Verifica se ha uma sessao ativa para retomada.
    sessao_ativa = None
    cookie_invalido = False
    sessao_id_cookie = _ler_cookie_ultima_sessao()
    if sessao_id_cookie:
        sessao = _store().obter(sessao_id_cookie)
        estados_ativos = ("respondendo", "correta", "errada")
        if (
            sessao is not None
            and sessao.estado in estados_ativos
            and sessao.respondidas < sessao.total
        ):
            sessao_ativa = {
                "id": sessao.id,
                "respondidas": sessao.respondidas,
                "total": sessao.total,
                "percentual": round(sessao.percentual),
                "filtros": sessao.filtros,
                "criada_em": sessao.criada_em,
            }
        else:
            cookie_invalido = True

    resposta = make_response(
        render_template(
            "index.html",
            stats=stats,
            areas=areas,
            historico=carregar_historico(limite=3),
            geradas_pendentes=sum(
                1 for questao in geradas if questao.get("verificada") != "sim"
            ),
            sessao_ativa=sessao_ativa,
        )
    )
    if cookie_invalido:
        _limpar_cookie_ultima_sessao(resposta)
    return resposta


@bp.get("/simulado/novo")
def novo_simulado():
    valores = _valores_form(request.args)
    if _modo_demo() and not request.args:
        valores["quantidade"] = "3"
    opcoes = _opcoes_form(com_figuras=valores["com_figuras"])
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
    valores, filtros_busca, erros = _validar_filtros(valores)
    opcoes = _opcoes_form(com_figuras=valores["com_figuras"])

    if not erros:
        questoes = quiz_mod.carregar_questoes(**filtros_busca, demo=demo)
        if not questoes:
            erros.append(
                "Nenhuma questão encontrada com esses filtros. "
                "Tente ampliar a seleção."
            )
        else:
            quantidade_pedida = int(valores["quantidade"])
            selecionadas = _questoes_para_sessao(
                questoes,
                quantidade_pedida,
                valores["embaralhar"],
            )
            if len(selecionadas) < quantidade_pedida:
                flash(
                    f"Você pediu {quantidade_pedida} questões, mas só há "
                    f"{len(selecionadas)} disponíveis com esses filtros. "
                    f"O simulado foi criado com {len(selecionadas)}.",
                    "aviso",
                )
                valores["quantidade"] = str(len(selecionadas))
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
    resposta = redirect(url_for("rotas.relatorio", sessao_id=sessao.id))
    _limpar_cookie_ultima_sessao(resposta)
    return resposta


MAX_IMAGEM_BYTES = 10 * 1024 * 1024
MAX_REDIRECIONAMENTOS = 3
TIPOS_IMAGEM_PERMITIDOS = {
    "image/png",
    "image/jpeg",
    "image/jpg",
    "image/gif",
    "image/webp",
    "image/bmp",
    "image/avif",
}


def _host_imagem_permitido(host: str | None) -> bool:
    """Aceita apenas o dominio oficial e seus subdominios."""
    if not host:
        return False
    host = host.lower()
    return host == "enem.dev" or host.endswith(".enem.dev")


def _baixar_imagem(url: str):
    """Baixa a imagem validando cada redirecionamento contra o host oficial.

    Seguir redirecionamentos sem revalidar o destino permitiria SSRF: um link
    em enem.dev poderia apontar para a rede interna ou para outro host.
    """
    atual = url
    for _ in range(MAX_REDIRECIONAMENTOS + 1):
        partes = urlparse(atual)
        if partes.scheme != "https" or not _host_imagem_permitido(partes.hostname):
            raise ValueError("URL nao permitida")
        resposta = requests.get(atual, timeout=15, allow_redirects=False)
        if getattr(resposta, "status_code", 200) in (301, 302, 303, 307, 308):
            destino = resposta.headers.get("Location")
            if not destino:
                raise ValueError("redirecionamento sem destino")
            atual = urljoin(atual, destino)
            continue
        resposta.raise_for_status()
        return resposta
    raise ValueError("redirecionamentos demais")


@bp.get("/imagem-proxy")
def imagem_proxy():
    """Serve imagens do enem.dev via proxy para evitar problemas de CORS no navegador."""
    url = request.args.get("url", "").strip()
    if not url:
        return jsonify({"erro": "URL não informada"}), 400

    partes = urlparse(url)
    if partes.scheme != "https" or not partes.hostname:
        return jsonify({"erro": "URL inválida"}), 400
    if not _host_imagem_permitido(partes.hostname):
        return jsonify({"erro": "Host não permitido"}), 403

    try:
        resp = _baixar_imagem(url)
        if len(resp.content) > MAX_IMAGEM_BYTES:
            raise ValueError("imagem grande demais")
    except Exception as exc:
        current_app.logger.warning("Proxy de imagem falhou: %s", exc)
        return jsonify({"erro": "Não foi possível baixar a imagem."}), 502

    from flask import Response

    tipo = (resp.headers.get("Content-Type") or "").split(";")[0].strip().lower()
    if tipo not in TIPOS_IMAGEM_PERMITIDOS:
        # Nunca devolve HTML/JS/SVG na origem do app; o navegador baixa o arquivo.
        tipo = "application/octet-stream"

    return Response(
        resp.content,
        content_type=tipo,
        headers={
            "Cache-Control": "public, max-age=86400",
            "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff",
        },
    )


def _dados_relatorio(
    respostas: list[dict],
    questoes_por_id: dict[str, dict],
) -> dict:
    """Agrega as estatisticas usadas tanto pelo relatorio vivo quanto pelo historico."""
    report = Report(respostas)
    por_area = Report.acertos_por_area(respostas, questoes_por_id)
    por_nivel = Report.acertos_por_nivel(respostas, questoes_por_id)
    por_habilidade = Report.acertos_por_habilidade_area(respostas, questoes_por_id)
    tipos_erro = report.tipos_erro_frequentes()

    total_erros = sum(tipos_erro.values())
    erros = [
        {
            "rotulo": rotulo_tipo_erro(tipo),
            "total": total,
            "percentual": (total / total_erros * 100) if total_erros else 0,
        }
        for tipo, total in sorted(tipos_erro.items(), key=lambda item: -item[1])
    ]

    return {
        "total": report.total_questoes(),
        "acertos": report.total_acertos(),
        "percentual": report.percentual_acertos(),
        "tempo_medio": report.tempo_medio(),
        "areas": _linhas_por_chave(por_area, lambda chave: chave),
        "niveis": _linhas_por_chave(
            por_nivel,
            rotulo_nivel,
            ordem=["facil", "medio", "dificil", "nao_classificado"],
        ),
        "habilidades": _linhas_por_chave(
            por_habilidade,
            lambda chave: f"{chave[0]} · {rotulo_habilidade(chave[1])}",
        ),
        "erros": erros,
        "sugestoes": Report.sugerir_revisao(respostas, questoes_por_id),
    }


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
    duracao = 0.0
    if sessao.finalizada_em:
        duracao = (sessao.finalizada_em - sessao.criada_em).total_seconds()

    revisao = montar_revisao(sessao.respostas, questoes_por_id)

    return render_template(
        "relatorio.html",
        sessao=sessao,
        duracao=duracao,
        data_formatada=formatar_data_hora(
            sessao.finalizada_em.isoformat() if sessao.finalizada_em else None
        ),
        revisao=revisao,
        **_dados_relatorio(sessao.respostas, questoes_por_id),
    )


@bp.get("/historico/<historico_id>")
def relatorio_historico(historico_id: str):
    """Reabre um relatorio a partir do historico persistido em JSONL."""
    grupo = carregar_sessao_historico(historico_id)
    if grupo is None:
        abort(404)

    registros = grupo["registros"]
    respostas = [
        {
            "id_questao": str(registro.get("id_questao") or ""),
            "resposta_usuario": str(registro.get("resposta") or ""),
            "gabarito": "",
            "acertou": bool(registro.get("correto")),
            "tipo_erro": registro.get("tipo_erro"),
            "tempo_s": registro.get("tempo_s"),
            "chute": bool(registro.get("chute")),
        }
        for registro in registros
    ]
    # Para o histórico, reconstruímos o índice a partir do banco local e
    # complementamos com os metadados esparsos gravados no JSONL. A cópia
    # evita alterar o cache compartilhado; o dicionário complementar não tem
    # "enunciado", então montar_revisao o trata como questão ausente.
    questoes_por_id = dict(indice_de_questoes(demo=False))
    for registro in registros:
        id_questao = str(registro.get("id_questao") or "")
        if id_questao and id_questao not in questoes_por_id:
            questoes_por_id[id_questao] = {
                "id_questao": id_questao,
                "area": registro.get("area"),
                "nivel": registro.get("nivel"),
                "habilidade": registro.get("habilidade"),
            }
    duracao = sum(_numero(registro.get("tempo_s")) for registro in registros)

    revisao = montar_revisao(respostas, questoes_por_id)

    return render_template(
        "relatorio.html",
        sessao={"aviso_historico": None},
        duracao=duracao,
        data_formatada=grupo["data_formatada"],
        revisao=revisao,
        **_dados_relatorio(respostas, questoes_por_id),
    )
