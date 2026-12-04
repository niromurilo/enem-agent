"""Elementos compartilhados pelas rotas da interface web."""

from __future__ import annotations

import random
from datetime import datetime

from flask import Blueprint, abort, current_app, request

from src import quiz as quiz_mod
from src.rotulos import rotulo_habilidade, rotulo_nivel
from src.web.formatacao import (
    formatar_data_hora,
    formatar_duracao,
    imagens_da_questao,
    renderizar_texto,
)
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


@bp.app_template_filter("processar_imagens")
def filtro_processar_imagens(texto):
    """Substitui marcadores [IMAGEN:url|alt] por tags img via proxy local."""
    if not texto:
        return texto
    import re
    from markupsafe import Markup

    padrao = re.compile(r"\[IMAGEN:([^|]+)\|([^\]]*)\]")

    def substituir(achado):
        url = achado.group(1)
        alt = achado.group(2)
        from flask import url_for
        src = url_for("rotas.imagem_proxy", url=url)
        return (
            '<img class="imagem-questao" '
            f'src="{src}" alt="{alt}" loading="lazy" '
            'referrerpolicy="no-referrer">'
        )

    return Markup(padrao.sub(substituir, str(texto)))
