"""Montagem da revisão de questões para o relatório do simulado."""

from __future__ import annotations

from typing import Any

from src import quiz as quiz_mod
from src.rotulos import rotulo_tipo_erro

_CACHE_INDICE: dict[
    tuple[bool, tuple[tuple[str, int], ...]], dict[str, dict[str, Any]]
] = {}


def _assinatura_banco(demo: bool) -> tuple[bool, tuple[tuple[str, int], ...]]:
    """Identifica a versão dos arquivos para invalidar o cache quando mudam."""
    if demo:
        caminhos = [quiz_mod.DEMO_FILE]
    else:
        caminhos = sorted(quiz_mod.PROCESSED_DIR.glob("questoes_*.json"))
        caminhos.append(quiz_mod.QUESTOES_GERADAS_FILE)

    assinatura: list[tuple[str, int]] = []
    for caminho in caminhos:
        try:
            assinatura.append((str(caminho), caminho.stat().st_mtime_ns))
        except OSError:
            assinatura.append((str(caminho), -1))
    return (demo, tuple(assinatura))


def indice_de_questoes(demo: bool = False) -> dict[str, dict[str, Any]]:
    """Monta ``{id_questao: questao}`` com cache invalidado pelos arquivos.

    O cache é por conjunto de arquivos e data de modificação. Assim, baixar ou
    aprovar questões novas não exige reiniciar o servidor, e testes com bancos
    temporários diferentes não compartilham um índice antigo.
    """
    chave = _assinatura_banco(demo)
    indice = _CACHE_INDICE.get(chave)
    if indice is None:
        indice = {}
        for questao in quiz_mod.carregar_questoes(demo=demo, com_figuras=True):
            identificador = questao.get("id_questao")
            if identificador:
                indice[str(identificador)] = questao
        _CACHE_INDICE.clear()
        _CACHE_INDICE[chave] = indice
    return indice


def _tempo_segundos(valor: object) -> float | None:
    """Converte o tempo para float e descarta valores inválidos do histórico."""
    if valor is None:
        return None
    try:
        return float(str(valor))
    except (TypeError, ValueError):
        return None


def montar_revisao(
    respostas: list[dict[str, Any]],
    questoes_por_id: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Constrói a lista de revisão para o template do relatório.

    Args:
        respostas: Lista de respostas do usuário (cada uma com id_questao,
            resposta_usuario, gabarito, acertou, tipo_erro, tempo_s, etc.).
        questoes_por_id: Índice de questões do banco (vindo de
            ``indice_de_questoes`` ou montado manualmente no histórico).

    Returns:
        Lista de dicionários, um por questão respondida, com as chaves:
        numero (1-based), id_questao, ano, area, nivel, habilidade,
        enunciado, alternativas (lista de {letra, texto, correta}),
        resposta_usuario, gabarito, acertou, tipo_erro, tempo_s,
        explicacao, encontrada (bool), rotulo_tipo_erro (str).

    ``encontrada`` só é verdadeiro quando o banco ainda tem o enunciado da
    questão. Registros esparsos do histórico (apenas área/nível/habilidade)
    continuam servindo para as estatísticas, mas a revisão mostra o aviso de
    questão ausente.
    """
    revisao: list[dict[str, Any]] = []

    for idx, resposta in enumerate(respostas, start=1):
        id_questao = str(resposta.get("id_questao", ""))
        questao = questoes_por_id.get(id_questao) or {}
        encontrada = "enunciado" in questao

        gabarito = resposta.get("gabarito")
        if encontrada:
            gabarito = questao.get("gabarito") or gabarito

        item: dict[str, Any] = {
            "numero": idx,
            "id_questao": id_questao,
            "ano": questao.get("ano"),
            "area": questao.get("area"),
            "nivel": questao.get("nivel"),
            "habilidade": questao.get("habilidade"),
            "enunciado": questao.get("enunciado", "") if encontrada else "",
            "explicacao": questao.get("explicacao", "") if encontrada else "",
            "alternativas": [],
            "resposta_usuario": str(resposta.get("resposta_usuario", "")).upper(),
            "gabarito": str(gabarito or "").upper(),
            "acertou": bool(resposta.get("acertou", False)),
            "tipo_erro": resposta.get("tipo_erro"),
            "tempo_s": _tempo_segundos(resposta.get("tempo_s")),
            "encontrada": encontrada,
            "rotulo_tipo_erro": rotulo_tipo_erro(resposta.get("tipo_erro")),
        }

        if encontrada:
            alternativas = []
            for letra in ("A", "B", "C", "D", "E"):
                texto = questao.get(f"alternativa_{letra.lower()}", "")
                if texto:
                    alternativas.append(
                        {
                            "letra": letra,
                            "texto": texto,
                            "correta": letra == item["gabarito"],
                        }
                    )
            item["alternativas"] = alternativas

        revisao.append(item)

    return revisao
