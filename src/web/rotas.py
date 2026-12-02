"""Rotas da interface web local do enem-agent."""

from __future__ import annotations

import random
from datetime import datetime

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from flask.typing import ResponseReturnValue

from src import quiz as quiz_mod
from src.llm_client import (
    LLMClient,
    listar_questoes_geradas,
    salvar_questao_gerada,
    verificar_questao_gerada,
)
from src.report import Report
from src.rotulos import rotulo_habilidade, rotulo_nivel, rotulo_tipo_erro
from src.texto import redigir_segredos, sanitizar_para_terminal
from src.web.formatacao import (
    formatar_data_hora,
    formatar_duracao,
    imagens_da_questao,
    renderizar_texto,
)
from src.web.historico import carregar_historico
from src.web.sessoes import SessaoSimulado, SessaoStore

bp = Blueprint("rotas", __name__)

COOKIE_SESSAO = "enem_sid"
MAX_QUANTIDADE = 50
NIVEIS_VALIDOS = ("facil", "medio", "dificil", "nao_classificado")
PROVIDERS_VALIDOS = ("auto", "groq", "ollama")

TIPOS_ERRO_WEB = [
    {
        "valor": "conhecimento",
        "rotulo": "Conhecimento",
        "descricao": "Não sabia o conteúdo necessário.",
    },
    {
        "valor": "interpretacao",
        "rotulo": "Interpretação",
        "descricao": "Entendi o texto, mas interpretei errado.",
    },
    {
        "valor": "calculo",
        "rotulo": "Cálculo",
        "descricao": "Montei a conta, mas errei a execução.",
    },
    {
        "valor": "estrategia",
        "rotulo": "Estratégia",
        "descricao": "Não soube escolher o caminho de resolução.",
    },
    {
        "valor": "desatencao",
        "rotulo": "Desatenção",
        "descricao": "Li errado ou marquei outra alternativa.",
    },
    {
        "valor": "tempo",
        "rotulo": "Tempo",
        "descricao": "Faltou tempo para concluir com calma.",
    },
]

AREAS_INFO = {
    "Linguagens": {
        "sigla": "LC",
        "classe": "linguagens",
        "descricao": "Textos, língua portuguesa e estrangeira.",
    },
    "Humanas": {
        "sigla": "CH",
        "classe": "humanas",
        "descricao": "História, geografia, filosofia e sociologia.",
    },
    "Natureza": {
        "sigla": "CN",
        "classe": "natureza",
        "descricao": "Biologia, física e química.",
    },
    "Matematica": {
        "sigla": "MT",
        "classe": "matematica",
        "descricao": "Aritmética, álgebra, geometria e estatística.",
    },
}


def _store() -> SessaoStore:
    return current_app.extensions["enem_sessoes"]


def _modo_demo() -> bool:
    """Indica se a aplicacao esta rodando com as questoes de exemplo."""
    return bool(current_app.config.get("ENEM_DEMO", False))


def _sessao_ou_404(sessao_id: str) -> SessaoSimulado:
    sessao = _store().obter(sessao_id)
    if sessao is None:
        abort(404)
    return sessao


def _booleano(fonte, nome: str, padrao: bool = False) -> bool:
    """Le checkboxes com hidden 0 + checkbox 1 sem depender da ordem."""
    valores = (
        fonte.getlist(nome) if hasattr(fonte, "getlist") else [fonte.get(nome)]
    )
    limpos = {str(valor).strip().lower() for valor in valores if valor is not None}
    if limpos & {"1", "on", "true", "sim"}:
        return True
    if limpos & {"0", "off", "false", "nao"}:
        return False
    return padrao


def _valores_form(fonte) -> dict:
    """Normaliza os campos do formulario de simulado."""
    return {
        "ano": str(fonte.get("ano") or "").strip(),
        "area": str(fonte.get("area") or "").strip(),
        "nivel": str(fonte.get("nivel") or "").strip(),
        "habilidade": str(fonte.get("habilidade") or "").strip(),
        "quantidade": str(fonte.get("quantidade") or "10").strip(),
        "com_figuras": _booleano(fonte, "com_figuras", False),
        "embaralhar": _booleano(fonte, "embaralhar", True),
    }


def _opcoes_form() -> dict:
    """Monta as opcoes e contagens exibidas no formulario."""
    demo = _modo_demo()
    stats = quiz_mod.estatisticas_banco(demo=demo)
    return {
        "stats": stats,
        "anos": [
            {"valor": ano, "total": total} for ano, total in stats["anos"].items()
        ],
        "areas": [
            {"valor": area, "total": total} for area, total in stats["areas"].items()
        ],
        "niveis": [
            {
                "valor": "facil",
                "rotulo": rotulo_nivel("facil"),
                "total": stats["niveis"]["facil"],
            },
            {
                "valor": "medio",
                "rotulo": rotulo_nivel("medio"),
                "total": stats["niveis"]["medio"],
            },
            {
                "valor": "dificil",
                "rotulo": rotulo_nivel("dificil"),
                "total": stats["niveis"]["dificil"],
            },
            {
                "valor": "nao_classificado",
                "rotulo": rotulo_nivel("nao_classificado"),
                "total": stats["niveis"]["nao_classificado"],
            },
        ],
        "habilidades": quiz_mod.listar_habilidades_disponiveis(demo=demo),
    }


def _validar_filtros(valores: dict) -> tuple[dict, dict, list[str]]:
    """Valida o formulario e devolve valores normalizados, filtros e erros."""
    erros: list[str] = []
    demo = _modo_demo()
    stats = quiz_mod.estatisticas_banco(demo=demo)
    anos = stats["anos"]
    areas = stats["areas"]

    ano: int | None = None
    if valores["ano"]:
        if len(valores["ano"]) > 4:
            erros.append("Ano inválido.")
        else:
            try:
                ano = int(valores["ano"])
            except ValueError:
                erros.append("Ano inválido.")
            else:
                if ano not in anos:
                    erros.append("Ano sem questões disponíveis.")

    area = valores["area"] or None
    if area and (len(area) > 80 or area not in areas):
        erros.append("Área inválida.")
        area = None

    nivel = valores["nivel"] or None
    if nivel and nivel not in NIVEIS_VALIDOS:
        erros.append("Nível inválido.")
        nivel = None

    habilidade = valores["habilidade"] or None
    if habilidade:
        if len(habilidade) > 20:
            erros.append("Habilidade inválida.")
            habilidade = None
        else:
            if not area:
                todas = quiz_mod.listar_habilidades_disponiveis(ano=ano, demo=demo)
                areas_possiveis = sorted(
                    {
                        item["area"]
                        for item in todas
                        if item["codigo"] == habilidade
                    }
                )
                if len(areas_possiveis) == 1:
                    area = areas_possiveis[0]
                elif len(areas_possiveis) > 1:
                    erros.append(
                        "Escolha uma área para usar o filtro de habilidade."
                    )
                else:
                    erros.append(
                        "Habilidade indisponível para o ano selecionado."
                    )
            if area:
                codigos = {
                    item["codigo"]
                    for item in quiz_mod.listar_habilidades_disponiveis(
                        ano=ano, area=area, demo=demo
                    )
                }
                if habilidade not in codigos:
                    erros.append(
                        "Habilidade indisponível para o ano e a área selecionados."
                    )

    quantidade = 10
    try:
        quantidade = int(valores["quantidade"])
    except (TypeError, ValueError):
        erros.append("Quantidade inválida.")
    if not 1 <= quantidade <= MAX_QUANTIDADE:
        erros.append(f"A quantidade deve ficar entre 1 e {MAX_QUANTIDADE}.")
        quantidade = min(max(quantidade, 1), MAX_QUANTIDADE)

    valores_normalizados = {
        "ano": str(ano) if ano is not None else "",
        "area": area or "",
        "nivel": nivel or "",
        "habilidade": habilidade or "",
        "quantidade": str(quantidade),
        "com_figuras": bool(valores["com_figuras"]),
        "embaralhar": bool(valores["embaralhar"]),
    }
    filtros_busca = {
        "ano": ano,
        "area": area,
        "nivel": nivel,
        "habilidade": habilidade,
        "com_figuras": bool(valores["com_figuras"]),
    }
    return valores_normalizados, filtros_busca, erros


def _questoes_para_sessao(
    questoes: list[dict],
    quantidade: int,
    embaralhar: bool,
) -> list[dict]:
    """Seleciona a quantidade pedida, opcionalmente em ordem aleatoria."""
    if embaralhar:
        aleatorio = random.SystemRandom()
        return aleatorio.sample(questoes, min(quantidade, len(questoes)))
    return questoes[:quantidade]


def _definir_cookie(resposta, sessao_id: str):
    resposta.set_cookie(
        COOKIE_SESSAO,
        sessao_id,
        max_age=6 * 60 * 60,
        httponly=True,
        samesite="Lax",
        secure=request.is_secure,
        path="/",
    )
    return resposta


def _contexto_quiz(sessao: SessaoSimulado) -> dict:
    """Dados derivados para a tela de questao/feedback."""
    questao = sessao.ultima_questao
    feedback = None
    if sessao.estado in ("correta", "errada") and sessao.ultima_resposta:
        resposta = sessao.ultima_resposta
        feedback = {
            "acertou": bool(resposta["acertou"]),
            "alternativa": resposta["resposta_usuario"],
            "gabarito": resposta["gabarito"],
            "tempo_s": resposta["tempo_s"],
            "tipo_erro": resposta["tipo_erro"],
        }
    return {
        "sessao": sessao,
        "questao": questao,
        "feedback": feedback,
        "imagens": imagens_da_questao(questao) if questao else [],
        "alternativas": (
            [
                {
                    "letra": letra,
                    "texto": questao.get(f"alternativa_{letra.lower()}") or "",
                }
                for letra in ("A", "B", "C", "D", "E")
            ]
            if questao
            else []
        ),
        "numero": sessao.indice + 1,
        "progresso": (
            round((sessao.respondidas / sessao.total) * 100)
            if sessao.total
            else 0
        ),
        "ultima": sessao.respondidas >= sessao.total,
        "tipos_erro": TIPOS_ERRO_WEB,
        "rotulo_nivel": rotulo_nivel,
        "rotulo_habilidade": rotulo_habilidade,
        "renderizar_texto": renderizar_texto,
        "formatar_duracao": formatar_duracao,
    }


def _linhas_por_chave(
    dados: dict,
    rotulador,
    ordem: list | None = None,
) -> list[dict]:
    """Converte dicionarios de agregacao em linhas prontas para o template."""
    chaves = ordem if ordem is not None else list(dados.keys())
    linhas = []
    for chave in chaves:
        if chave not in dados:
            continue
        valor = dados[chave]
        total = valor["total"]
        acertos = valor["acertos"]
        linhas.append(
            {
                "rotulo": rotulador(chave),
                "total": total,
                "acertos": acertos,
                "percentual": (acertos / total * 100) if total else 0.0,
            }
        )
    return linhas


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


@bp.get("/geradas")
def geradas():
    if _modo_demo():
        flash("A revisão de questões de IA fica indisponível no modo demonstração.", "info")
        return redirect(url_for("rotas.index"))
    try:
        questoes = listar_questoes_geradas()
    except (OSError, ValueError) as exc:
        flash(f"Não foi possível ler as questões geradas: {exc}", "erro")
        questoes = []
    questoes.sort(
        key=lambda questao: (
            questao.get("verificada") == "sim",
            str(questao.get("id_questao") or ""),
        )
    )
    return render_template(
        "geradas.html",
        questoes=questoes,
        pendentes=sum(
            1 for questao in questoes if questao.get("verificada") != "sim"
        ),
    )


@bp.post("/geradas/verificar")
def verificar_gerada():
    if _modo_demo():
        flash("A revisão de questões de IA fica indisponível no modo demonstração.", "info")
        return redirect(url_for("rotas.index"))
    id_questao = request.form.get("id_questao", "").strip()
    if not id_questao or len(id_questao) > 120:
        flash("Identificador de questão inválido.", "erro")
        return redirect(url_for("rotas.geradas"))
    try:
        questao = verificar_questao_gerada(id_questao)
    except (OSError, ValueError) as exc:
        flash(f"Não foi possível verificar a questão: {exc}", "erro")
        return redirect(url_for("rotas.geradas"))
    if questao is None:
        flash("Questão gerada não encontrada.", "erro")
    else:
        flash(f"Questão {id_questao} aprovada para os próximos simulados.", "sucesso")
    return redirect(url_for("rotas.geradas"))


@bp.get("/gerar")
def gerar():
    if _modo_demo():
        flash("A geração de questões fica indisponível no modo demonstração.", "info")
        return redirect(url_for("rotas.index"))
    stats = quiz_mod.estatisticas_banco()
    return render_template(
        "gerar.html",
        areas=sorted(stats["areas"].keys()),
        valores={
            "area": request.args.get("area", ""),
            "assunto": request.args.get("assunto", ""),
            "texto": "",
            "quantidade": "1",
            "provider": "auto",
            "modelo": "",
        },
        erros=[],
    )


@bp.post("/gerar")
def gerar_questoes() -> ResponseReturnValue:
    if _modo_demo():
        flash("A geração de questões fica indisponível no modo demonstração.", "info")
        return redirect(url_for("rotas.index"))
    stats = quiz_mod.estatisticas_banco()
    valores = {
        "area": request.form.get("area", "").strip(),
        "assunto": request.form.get("assunto", "").strip(),
        "texto": request.form.get("texto", "").strip(),
        "quantidade": request.form.get("quantidade", "1").strip(),
        "provider": request.form.get("provider", "auto").strip().lower(),
        "modelo": request.form.get("modelo", "").strip(),
    }
    erros: list[str] = []
    if not valores["area"] or valores["area"] not in stats["areas"]:
        erros.append("Escolha uma área válida.")
    if not valores["assunto"] or len(valores["assunto"]) > 120:
        erros.append("Informe um assunto com até 120 caracteres.")
    if len(valores["texto"]) < 20:
        erros.append("Cole um texto-base com pelo menos 20 caracteres.")
    if len(valores["texto"]) > 20000:
        erros.append("O texto-base deve ter no máximo 20.000 caracteres.")
    if valores["provider"] not in PROVIDERS_VALIDOS:
        erros.append("Provedor de IA inválido.")
    try:
        quantidade = int(valores["quantidade"])
    except ValueError:
        quantidade = 0
    if not 1 <= quantidade <= 3:
        erros.append("Gere entre 1 e 3 questões por vez.")
        quantidade = 1

    if erros:
        return (
            render_template(
                "gerar.html",
                areas=sorted(stats["areas"].keys()),
                valores=valores,
                erros=erros,
            ),
            400,
        )

    resultados = []
    try:
        cliente = LLMClient(
            modelo=valores["modelo"] or None,
            provider=valores["provider"],
        )
        for _ in range(quantidade):
            resultado = cliente.gerar_questao(
                valores["texto"],
                valores["area"],
                valores["assunto"],
            )
            cliente.salvar_historico(resultado)
            questao = resultado.get("questao")
            if questao is not None:
                salvar_questao_gerada(questao)
            resultados.append(
                {
                    "ok": questao is not None,
                    "id": (
                        sanitizar_para_terminal(questao.get("id_questao"))
                        if questao
                        else None
                    ),
                    "erro": (
                        sanitizar_para_terminal(
                            redigir_segredos(resultado.get("erro"))
                        )
                        if resultado.get("erro")
                        else None
                    ),
                    "modelo": sanitizar_para_terminal(resultado.get("modelo")),
                    "provider": sanitizar_para_terminal(resultado.get("provider")),
                }
            )
    except Exception as exc:
        flash(
            "Não foi possível concluir a geração: "
            f"{sanitizar_para_terminal(redigir_segredos(exc))}",
            "erro",
        )
        return (
            render_template(
                "gerar.html",
                areas=sorted(stats["areas"].keys()),
                valores=valores,
                erros=[],
            ),
            502,
        )

    return render_template(
        "gerar_resultado.html",
        resultados=resultados,
        area=valores["area"],
        assunto=valores["assunto"],
    )


@bp.app_context_processor
def _contexto_global():
    """Disponibiliza o modo de execucao para todos os templates."""
    return {"modo_demo": _modo_demo()}


@bp.app_template_filter("data_br")
def filtro_data_br(valor):
    return formatar_data_hora(valor)


@bp.app_template_filter("duracao")
def filtro_duracao(valor):
    return formatar_duracao(valor)


@bp.app_template_filter("numero_br")
def filtro_numero_br(valor):
    try:
        return f"{int(valor):,}".replace(",", ".")
    except (TypeError, ValueError):
        return str(valor)


@bp.app_template_filter("texto_seguro")
def filtro_texto_seguro(valor):
    return renderizar_texto(valor)


@bp.app_template_filter("data_hora")
def filtro_data_hora(valor):
    if isinstance(valor, datetime):
        return valor.strftime("%d/%m/%Y às %H:%M")
    return formatar_data_hora(valor)
