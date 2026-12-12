"""Leitura e agrupamento do historico local de simulados."""

from __future__ import annotations

import contextlib
import json
import math
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from flask import current_app, has_app_context

from src import quiz as quiz_mod
from src.web.formatacao import formatar_data_hora

LIMIAR_SEQUENCIA = 60.0
LIMITE_EVOLUCAO = 10
LIMITE_REGISTROS = 50_000
CAMPOS_OBRIGATORIOS = frozenset({"sessao_id", "id_questao", "data", "correto"})
CAMPOS_TEXTO_OPCIONAL = frozenset(
    {"area", "nivel", "habilidade", "resposta", "tipo_erro"}
)


def _numero(valor: Any) -> float:
    try:
        return float(valor)
    except (TypeError, ValueError):
        return 0.0


def _data_curta(valor: Any) -> str:
    """Formata a data ISO em ``dd/mm`` para os rotulos do grafico."""
    try:
        return datetime.fromisoformat(str(valor or "")).strftime("%d/%m")
    except ValueError:
        return "—"


def _percentual_por_area(sessao: dict[str, Any] | None) -> dict[str, float]:
    """Converte ``areas`` de uma sessao em percentuais por area."""
    if not sessao:
        return {}
    areas = sessao.get("areas")
    if not isinstance(areas, dict):
        return {}

    percentuais: dict[str, float] = {}
    for area, dados in areas.items():
        if not isinstance(dados, dict):
            continue
        total = _numero(dados.get("total"))
        acertos = _numero(dados.get("acertos"))
        if total > 0:
            percentuais[str(area)] = acertos / total * 100
    return percentuais


def _comparar_areas(
    ultima: dict[str, Any] | None,
    anterior: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    """Compara o percentual por area entre as duas sessoes mais recentes."""
    atual = _percentual_por_area(ultima)
    passado = _percentual_por_area(anterior)

    comparacoes = []
    for area in sorted(set(atual) | set(passado), key=str.lower):
        valor_atual = atual.get(area)
        valor_anterior = passado.get(area)
        delta = (
            round(valor_atual - valor_anterior, 1)
            if valor_atual is not None and valor_anterior is not None
            else None
        )
        comparacoes.append(
            {
                "area": area,
                "atual": valor_atual,
                "anterior": valor_anterior,
                "delta": delta,
            }
        )
    return comparacoes


def _sequencia(sessoes: list[dict[str, Any]]) -> int:
    """Conta simulados consecutivos, do mais recente, com >= 60%."""
    total = 0
    for sessao in sessoes:
        if _numero(sessao.get("percentual")) >= LIMIAR_SEQUENCIA:
            total += 1
        else:
            break
    return total


def _arquivo_historico(caminho: Path | str | None = None) -> Path:
    """Escolhe o arquivo de historico da requisicao atual.

    No modo demonstracao usa um seed versionado, sem misturar o historico
    real do usuario. Fora dele, mantem o arquivo local padrao.
    """
    if caminho is not None:
        return Path(caminho)
    if has_app_context():
        seed = current_app.config.get("ENEM_HISTORICO_SEED")
        if seed:
            return Path(seed)
    return quiz_mod.HISTORICO_FILE


def ler_registros(caminho: Path | str | None = None) -> list[dict[str, Any]]:
    """Lê registros de um arquivo JSONL, ignorando linhas vazias/inválidos.

    Reutiliza ``_arquivo_historico(caminho)``. Ignora linhas vazias,
    JSON inválido e itens que não sejam dicionário. Retorna a lista de
    registros na ordem do arquivo.

    O parâmetro ``caminho`` aceita ``None``, ``str`` ou ``Path``.
    """
    arquivo = _arquivo_historico(caminho)
    if not arquivo.exists():
        return []
    registros: list[dict[str, Any]] = []
    try:
        with open(arquivo, encoding="utf-8") as historico:
            for linha in historico:
                linha = linha.strip()
                if not linha:
                    continue
                try:
                    registro = json.loads(linha)
                except json.JSONDecodeError:
                    continue
                if isinstance(registro, dict):
                    registros.append(registro)
    except OSError:
        return []
    return registros


def _carregar_grupos(caminho: Path | str | None = None) -> dict[str, dict[str, Any]]:
    """Agrupa os registros de ``historico.jsonl`` por sessao.

    Sessoes da interface web possuem ``sessao_id``. Sessoes antigas da CLI
    nao possuem, entao sao agrupadas pelo minuto do registro (a CLI grava
    todas as respostas com o mesmo carimbo de data/hora).
    """
    grupos: dict[str, dict[str, Any]] = {}
    for registro in ler_registros(caminho):
        data = str(registro.get("data") or "")
        chave = str(registro.get("sessao_id") or f"cli-{data[:16]}")
        grupo = grupos.setdefault(
            chave,
            {
                "id": chave,
                "origem": "web" if registro.get("sessao_id") else "terminal",
                "data": data,
                "total": 0,
                "acertos": 0,
                "tempo_total": 0.0,
                "tempos": 0,
                "areas": {},
                "tipos_erro": {},
                "registros": [],
            },
        )
        grupo["registros"].append(registro)
        if data and (not grupo["data"] or data < grupo["data"]):
            grupo["data"] = data
        grupo["total"] += 1
        if registro.get("correto"):
            grupo["acertos"] += 1
        if registro.get("tempo_s") is not None:
            grupo["tempo_total"] += _numero(registro.get("tempo_s"))
            grupo["tempos"] += 1

        area = str(registro.get("area") or "Área não informada")
        dados_area = grupo["areas"].setdefault(
            area, {"total": 0, "acertos": 0}
        )
        dados_area["total"] += 1
        if registro.get("correto"):
            dados_area["acertos"] += 1

        tipo = registro.get("tipo_erro")
        if tipo:
            grupo["tipos_erro"][str(tipo)] = (
                grupo["tipos_erro"].get(str(tipo), 0) + 1
            )

    return grupos


def _finalizar_grupo(grupo: dict[str, Any]) -> None:
    """Calcula os campos derivados usados pela interface."""
    total = grupo["total"]
    grupo["percentual"] = (grupo["acertos"] / total * 100) if total else 0.0
    grupo["tempo_medio"] = (
        grupo["tempo_total"] / grupo["tempos"] if grupo["tempos"] else 0.0
    )
    grupo["data_formatada"] = formatar_data_hora(grupo["data"])
    grupo["areas"] = dict(
        sorted(grupo["areas"].items(), key=lambda item: item[0].lower())
    )


def carregar_historico(
    limite: int = 50,
    caminho: Path | str | None = None,
) -> list[dict[str, Any]]:
    """Retorna as sessoes do historico, mais recentes primeiro."""
    grupos = _carregar_grupos(caminho)
    sessoes = list(grupos.values())
    for grupo in sessoes:
        _finalizar_grupo(grupo)
    sessoes.sort(key=lambda sessao: sessao["data"], reverse=True)
    return sessoes[:limite]


def carregar_sessao_historico(
    historico_id: str,
    caminho: Path | str | None = None,
) -> dict[str, Any] | None:
    """Busca uma sessao especifica no historico persistido."""
    grupo = _carregar_grupos(caminho).get(historico_id)
    if grupo is None:
        return None
    _finalizar_grupo(grupo)
    return grupo


def montar_evolucao(
    sessoes: list[dict[str, Any]],
    limite: int = LIMITE_EVOLUCAO,
) -> dict[str, Any]:
    """Resume a evolucao dos simulados para o painel do historico.

    ``sessoes`` chega na ordem de ``carregar_historico`` (mais recentes
    primeiro). A serie do grafico volta para a ordem cronologica, limitada
    as ``limite`` sessoes mais recentes.
    """
    total_sessoes = len(sessoes)
    recentes = list(sessoes)[: max(limite, 0)]

    serie: list[dict[str, Any]] = []
    for sessao in reversed(recentes):
        serie.append(
            {
                "id": str(sessao.get("id") or ""),
                "data": _data_curta(sessao.get("data")),
                "data_formatada": sessao.get("data_formatada")
                or formatar_data_hora(sessao.get("data")),
                "percentual": round(_numero(sessao.get("percentual")), 1),
                "acertos": int(_numero(sessao.get("acertos"))),
                "total": int(_numero(sessao.get("total"))),
                "origem": str(sessao.get("origem") or "terminal"),
            }
        )

    ultimo = serie[-1] if serie else None
    anterior = serie[-2] if len(serie) > 1 else None
    delta = (
        round(ultimo["percentual"] - anterior["percentual"], 1)
        if ultimo is not None and anterior is not None
        else None
    )

    return {
        "serie": serie,
        "ultimo": ultimo,
        "anterior": anterior,
        "delta": delta,
        "por_area": (
            _comparar_areas(recentes[0], recentes[1])
            if len(recentes) > 1
            else []
        ),
        "streak": _sequencia(sessoes),
        "total": total_sessoes,
    }


def _campo_valido(campo: str, valor: object) -> bool:
    """Confere o tipo de um campo conhecido do histórico."""
    if campo == "sessao_id":
        return valor is None or isinstance(valor, str)
    if campo in {"id_questao", "data"}:
        return isinstance(valor, str) and bool(valor)
    if campo in {"correto", "chute"}:
        return isinstance(valor, bool)
    if campo in CAMPOS_TEXTO_OPCIONAL:
        return valor is None or isinstance(valor, str)
    if campo == "ano":
        return valor is None or (isinstance(valor, int) and not isinstance(valor, bool))
    if campo == "tempo_s":
        return valor is None or (
            isinstance(valor, (int, float))
            and not isinstance(valor, bool)
            and math.isfinite(valor)
        )
    return True


def validar_registros(dados: object) -> tuple[list[dict[str, Any]], int]:
    """Valida e filtra dados de historico.

    Aceita objeto com chave ``registros`` ou lista pura. Rejeita com
    ValueError se a estrutura for inválida. Exige os campos obrigatórios,
    confere o tipo dos campos conhecidos e descarta itens inválidos.
    Limita a 50.000 registros.

    Returns:
        tuple de (lista de registros válidos, contagem de itens rejeitados).
    """
    if isinstance(dados, dict):
        if "registros" not in dados:
            raise ValueError("Objeto deve conter chave 'registros'.")
        registros = dados["registros"]
    elif isinstance(dados, list):
        registros = dados
    else:
        raise ValueError("Dados devem ser lista ou dicionário com chave 'registros'.")

    if not isinstance(registros, list):
        raise ValueError("Registros deve ser uma lista.")

    ignorados_excedente = 0
    if len(registros) > LIMITE_REGISTROS:
        registros_a_validar = registros[:LIMITE_REGISTROS]
        ignorados_excedente = len(registros) - LIMITE_REGISTROS
    else:
        registros_a_validar = registros

    validos: list[dict[str, Any]] = []
    ignorados = 0

    for registro in registros_a_validar:
        if not isinstance(registro, dict):
            ignorados += 1
            continue
        if any(campo not in registro for campo in CAMPOS_OBRIGATORIOS):
            ignorados += 1
            continue
        if any(
            not _campo_valido(campo, valor)
            for campo, valor in registro.items()
        ):
            ignorados += 1
            continue
        validos.append(registro)

    total_ignorados = ignorados + ignorados_excedente
    return validos, total_ignorados


def mesclar_registros(
    existentes: list[dict[str, Any]], novos: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], int]:
    """Remove duplicados usando a chave (sessao_id, id_questao, data).

    Remove duplicados tanto em existentes quanto em novos.
    Preserva a ordem: primeiros os unicos existentes, depois os novos sem
    duplicidade. Devolve (mesclados, quantidade_ignorada).
    """
    # Deduplica existentes, mantendo apenas a primeira ocorrencia de cada chave
    chaves_vistas: set[tuple] = set()
    existentes_unicos: list[dict[str, Any]] = []
    for reg in existentes:
        chave = (
            str(reg.get("sessao_id", "")),
            str(reg.get("id_questao", "")),
            str(reg.get("data", "")),
        )
        if chave not in chaves_vistas:
            chaves_vistas.add(chave)
            existentes_unicos.append(reg)

    mesclados: list[dict] = list(existentes_unicos)
    ignorados = 0

    for novo in novos:
        chave = (
            str(novo.get("sessao_id", "")),
            str(novo.get("id_questao", "")),
            str(novo.get("data", "")),
        )
        if chave in chaves_vistas:
            ignorados += 1
        else:
            mesclados.append(novo)
            chaves_vistas.add(chave)

    return mesclados, ignorados


def montar_exportacao(registros: list[dict[str, Any]]) -> dict[str, Any]:
    """Monta o envelope JSON de exportacao do historico."""
    return {
        "formato": "enem-agent/historico",
        "versao": 1,
        "exportado_em": datetime.now().isoformat(timespec="seconds"),
        "total": len(registros),
        "registros": registros,
    }


def gravar_registros(registros: list[dict[str, Any]], caminho: Path | str | None = None) -> Path:
    """Escreve os registros no arquivo JSONL de forma atômica.

    Usa arquivo temporário no mesmo diretório + Path.replace.
    json.dumps(..., ensure_ascii=False) + "\\n", encoding utf-8.
    Cria diretório pai se necessário.
    """
    arquivo = _arquivo_historico(caminho)
    arquivo.parent.mkdir(parents=True, exist_ok=True)

    # Arquivo temporário no mesmo diretório usando nome único
    nome_temporario = arquivo.parent / f".{arquivo.name}.{uuid.uuid4()}.tmp"
    try:
        with open(nome_temporario, "w", encoding="utf-8") as dest:
            for registro in registros:
                dest.write(json.dumps(registro, ensure_ascii=False) + "\n")
        nome_temporario.replace(arquivo)
    except Exception:
        with contextlib.suppress(OSError):
            nome_temporario.unlink(missing_ok=True)
        raise
    return arquivo
