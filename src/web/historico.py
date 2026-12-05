"""Leitura e agrupamento do historico local de simulados."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src import quiz as quiz_mod
from src.web.formatacao import formatar_data_hora


def _numero(valor: Any) -> float:
    try:
        return float(valor)
    except (TypeError, ValueError):
        return 0.0


def _carregar_grupos(caminho: Path | None = None) -> dict[str, dict[str, Any]]:
    """Agrupa os registros de ``historico.jsonl`` por sessao.

    Sessoes da interface web possuem ``sessao_id``. Sessoes antigas da CLI
    nao possuem, entao sao agrupadas pelo minuto do registro (a CLI grava
    todas as respostas com o mesmo carimbo de data/hora).
    """
    arquivo = caminho or quiz_mod.HISTORICO_FILE
    if not arquivo.exists():
        return {}

    grupos: dict[str, dict[str, Any]] = {}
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
                if not isinstance(registro, dict):
                    continue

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
    except OSError:
        return {}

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
    caminho: Path | None = None,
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
    caminho: Path | None = None,
) -> dict[str, Any] | None:
    """Busca uma sessao especifica no historico persistido."""
    grupo = _carregar_grupos(caminho).get(historico_id)
    if grupo is None:
        return None
    _finalizar_grupo(grupo)
    return grupo
