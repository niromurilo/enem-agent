"""Elementos compartilhados pelas rotas da interface web."""

from __future__ import annotations

import html
import random
import secrets
from datetime import datetime

from flask import Blueprint, abort, current_app, request

from src import quiz as quiz_mod
from src.rotulos import rotulo_habilidade, rotulo_nivel
from src.web.formatacao import (
    formatar_data_hora,
    formatar_duracao,
    imagens_da_questao,
    renderizar_texto,
    url_imagem_segura,
)
from src.web.sessoes import SessaoSimulado, SessaoStore

bp = Blueprint("rotas", __name__)

COOKIE_SESSAO = "enem_sid"
COOKIE_ULTIMA_SESSAO = "enem_ultima_sessao"
MAX_QUANTIDADE = 50
NIVEIS_VALIDOS = ("facil", "medio", "dificil", "nao_classificado")
PROVIDERS_VALIDOS = ("auto", "groq", "openrouter", "ollama")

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
    """Busca a sessao e exige o cookie emitido quando ela foi criada.

    O identificador na URL sozinho nao basta: sem o cookie HttpOnly, um link
    copiado para outro navegador nao consegue abrir nem alterar o simulado.
    Cada simulado tem seu proprio cookie (com ``Path`` restrito), entao criar
    um segundo simulado nao invalida o primeiro.
    """
    sessao = _store().obter(sessao_id)
    cookies = request.cookies.getlist(COOKIE_SESSAO)
    if sessao is None or not any(
        cookie.isascii() and secrets.compare_digest(cookie, sessao.id)
        for cookie in cookies
    ):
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


def _opcoes_form(com_figuras: bool = False) -> dict:
    """Monta as opcoes e contagens exibidas no formulario.

    Cada opcao carrega a contagem padrao e a contagem com figuras. O
    JavaScript usa as duas para atualizar os rotulos quando o usuario muda
    a preferencia, sem exibir numeros que o filtro nao entrega.
    """
    demo = _modo_demo()
    padrao = quiz_mod.estatisticas_filtros(demo=demo, com_figuras=False)
    com_imagens = quiz_mod.estatisticas_filtros(demo=demo, com_figuras=True)
    stats = com_imagens if com_figuras else padrao

    def opcoes_por_chave(chave: str) -> list[dict]:
        valores = sorted(set(padrao[chave]) | set(com_imagens[chave]))
        return [
            {
                "valor": valor,
                "total": (
                    com_imagens[chave].get(valor, 0)
                    if com_figuras
                    else padrao[chave].get(valor, 0)
                ),
                "total_padrao": padrao[chave].get(valor, 0),
                "total_com_figuras": com_imagens[chave].get(valor, 0),
            }
            for valor in valores
        ]

    habilidades_padrao = {
        (item["area"], item["codigo"]): item
        for item in quiz_mod.listar_habilidades_disponiveis(
            demo=demo, com_figuras=False
        )
    }
    habilidades_com_figuras = {
        (item["area"], item["codigo"]): item
        for item in quiz_mod.listar_habilidades_disponiveis(
            demo=demo, com_figuras=True
        )
    }
    habilidades = []
    for chave in sorted(
        set(habilidades_padrao) | set(habilidades_com_figuras),
        key=lambda item: (
            item[0],
            quiz_mod.ordenar_codigo_habilidade(item[1]),
        ),
    ):
        item_padrao = habilidades_padrao.get(chave, {"total": 0, "anos": []})
        item_figuras = habilidades_com_figuras.get(chave, {"total": 0, "anos": []})
        habilidades.append(
            {
                "codigo": chave[1],
                "area": chave[0],
                "total": (
                    item_figuras["total"] if com_figuras else item_padrao["total"]
                ),
                "total_padrao": item_padrao["total"],
                "total_com_figuras": item_figuras["total"],
                "anos": sorted(set(item_padrao["anos"]) | set(item_figuras["anos"])),
            }
        )

    return {
        "stats": stats,
        "anos": opcoes_por_chave("anos"),
        "areas": opcoes_por_chave("areas"),
        "niveis": [
            {
                "valor": nivel,
                "rotulo": rotulo_nivel(nivel),
                "total": stats["niveis"][nivel],
                "total_padrao": padrao["niveis"][nivel],
                "total_com_figuras": com_imagens["niveis"][nivel],
            }
            for nivel in NIVEIS_VALIDOS
        ],
        "habilidades": habilidades,
    }


def _validar_filtros(valores: dict) -> tuple[dict, dict, list[str]]:
    """Valida o formulario e devolve valores normalizados, filtros e erros."""
    erros: list[str] = []
    demo = _modo_demo()
    com_figuras = bool(valores["com_figuras"])
    stats = quiz_mod.estatisticas_filtros(demo=demo, com_figuras=com_figuras)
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
                todas = quiz_mod.listar_habilidades_disponiveis(
                    ano=ano, demo=demo, com_figuras=com_figuras
                )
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
                        ano=ano, area=area, demo=demo, com_figuras=com_figuras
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
        "com_figuras": com_figuras,
        "embaralhar": bool(valores["embaralhar"]),
    }
    filtros_busca = {
        "ano": ano,
        "area": area,
        "nivel": nivel,
        "habilidade": habilidade,
        "com_figuras": com_figuras,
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
    """Grava o cookie da sessao restrito a URL do simulado.

    O ``Path`` especifico permite que varios simulados abertos no mesmo
    navegador tenham cookies independentes.
    """
    resposta.set_cookie(
        COOKIE_SESSAO,
        sessao_id,
        max_age=6 * 60 * 60,
        httponly=True,
        samesite="Lax",
        secure=request.is_secure,
        path=f"/simulado/{sessao_id}",
    )
    # Cookie auxiliar para a home saber qual a ultima sessao ativa.
    # Path=/ permite leitura na raiz; HttpOnly e SameSite=Lax por seguranca.
    resposta.set_cookie(
        COOKIE_ULTIMA_SESSAO,
        sessao_id,
        max_age=6 * 60 * 60,
        httponly=True,
        samesite="Lax",
        secure=request.is_secure,
        path="/",
    )
    return resposta


def _ler_cookie_ultima_sessao() -> str | None:
    """Le o cookie auxiliar da ultima sessao (Path=/)."""
    cookie = request.cookies.get(COOKIE_ULTIMA_SESSAO)
    if cookie and cookie.isascii():
        return cookie
    return None


def _limpar_cookie_ultima_sessao(resposta):
    """Remove o cookie auxiliar da ultima sessao."""
    resposta.set_cookie(
        COOKIE_ULTIMA_SESSAO,
        "",
        max_age=0,
        httponly=True,
        samesite="Lax",
        secure=request.is_secure,
        path="/",
    )
    return resposta


def _contexto_quiz(sessao: SessaoSimulado) -> dict:
    """Dados derivados para a tela de questao/feedback."""
    questao = sessao.ultima_questao
    texto_questao = ""
    if questao:
        texto_questao = str(
            questao.get("enunciado") or questao.get("comando_questao") or ""
        )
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
        # O enunciado ja renderiza as imagens inline. O bloco separado fica
        # apenas com URLs que nao aparecem no texto, evitando figura duplicada.
        "imagens": (
            [
                url
                for url in imagens_da_questao(questao)
                if url not in texto_questao
            ]
            if questao
            else []
        ),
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

    from markupsafe import Markup, escape

    padrao = re.compile(r"\[IMAGEN:([^|]+)\|([^\]]*)\]")

    def substituir(achado):
        url = url_imagem_segura(html.unescape(achado.group(1)))
        if not url:
            return ""
        alt = escape(html.unescape(achado.group(2)))
        from flask import url_for

        src = escape(url_for("rotas.imagem_proxy", url=url))
        # ``src`` e ``alt`` passaram por escape acima; o restante e HTML fixo.
        return Markup(  # nosec B704
            '<img class="imagem-questao" '
            f'src="{src}" alt="{alt}" loading="lazy" '
            'referrerpolicy="no-referrer">'
        )

    # Todos os trechos interpolados acima passam por escape; o Markup apenas
    # preserva a tag img gerada pelo proprio servidor.
    return Markup(padrao.sub(substituir, str(texto)))  # nosec B704
