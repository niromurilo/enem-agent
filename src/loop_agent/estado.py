"""Estado compartilhado entre os agentes do loop.

Escrita atomica (tmp + os.replace) para nunca deixar arquivo pela metade.
Travas simples para evitar corrupcao se dois processos tentarem escrever ao
mesmo tempo.
"""

from __future__ import annotations

import contextlib
import json
import os
import time
from pathlib import Path
from typing import Any

from src.config import BASE_DIR

DADOS_DIR = BASE_DIR / "data"
ESTADO_FILE = DADOS_DIR / "estado.json"
EVENTOS_FILE = DADOS_DIR / "eventos.jsonl"
TRAVA_FILE = DADOS_DIR / "loop.lock"

TRAVA_MAX_SEGUNDOS = 30 * 60  # trava considerada velha apos 30 minutos


def _ler_json(caminho: Path, padrao: Any) -> Any:
    try:
        return json.loads(caminho.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return padrao
    except json.JSONDecodeError:
        # Arquivo corrompido: retorna padrao para nao quebrar o loop
        return padrao


def _salvar_json(caminho: Path, dados: Any) -> None:
    """Escreve JSON de forma atomica (arquivo temporario + troca)."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    tmp = caminho.with_suffix(".tmp")
    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, caminho)


def _estado_padrao() -> dict[str, Any]:
    return {
        "questoes_aprovadas": [],
        "hashes_vistos": [],
        "total_geradas": 0,
        "total_aprovadas": 0,
        "total_rejeitadas": 0,
        "orcamento": {"data": None, "chamadas": 0},
        "criado_em": None,
        "atualizado_em": None,
    }


def ler_estado() -> dict[str, Any]:
    """Le o estado e garante os tipos minimos esperados pelo loop."""
    estado = _ler_json(ESTADO_FILE, None)
    if not isinstance(estado, dict):
        return _estado_padrao()

    for chave, valor_padrao in _estado_padrao().items():
        if chave not in estado:
            estado[chave] = valor_padrao

    for chave in ("questoes_aprovadas", "hashes_vistos"):
        if not isinstance(estado.get(chave), list):
            estado[chave] = []
    for chave in ("total_geradas", "total_aprovadas", "total_rejeitadas"):
        if not isinstance(estado.get(chave), int):
            estado[chave] = 0
    if not isinstance(estado.get("orcamento"), dict):
        estado["orcamento"] = {"data": None, "chamadas": 0}
    return estado


def salvar_estado(estado: dict[str, Any]) -> None:
    estado["atualizado_em"] = time.time()
    _salvar_json(ESTADO_FILE, estado)


def registrar_evento(agente: str, evento: str, **info: Any) -> None:
    DADOS_DIR.mkdir(parents=True, exist_ok=True)
    linha = {
        "quando": time.time(),
        "agente": agente,
        "evento": evento,
        **info,
    }
    with open(EVENTOS_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(linha, ensure_ascii=False) + "\n")


def ler_eventos(limite: int = 50) -> list[dict[str, Any]]:
    if not EVENTOS_FILE.exists():
        return []
    linhas = EVENTOS_FILE.read_text(encoding="utf-8").splitlines()
    eventos = []
    for linha in linhas[-limite:]:
        try:
            eventos.append(json.loads(linha))
        except json.JSONDecodeError:
            continue
    return eventos


def hash_questao(enunciado: str, alternativas: list[str]) -> str:
    """Hash deterministico para detectar questoes duplicadas."""
    import hashlib

    texto = " ".join(enunciado.lower().split()) + "|" + "|".join(
        a.strip().lower() for a in alternativas
    )
    return hashlib.sha1(
        texto.encode("utf-8"), usedforsecurity=False
    ).hexdigest()[:16]


def esta_travar() -> bool:
    """Verifica se existe trava ativa (criada ha menos de 30 min)."""
    if not TRAVA_FILE.exists():
        return False
    try:
        dados = json.loads(TRAVA_FILE.read_text(encoding="utf-8"))
        criado_em = dados.get("criado_em", 0)
        return (time.time() - criado_em) < TRAVA_MAX_SEGUNDOS
    except (json.JSONDecodeError, OSError):
        return False


def criar_trava(agente: str) -> None:
    DADOS_DIR.mkdir(parents=True, exist_ok=True)
    _salvar_json(
        TRAVA_FILE,
        {"agente": agente, "criado_em": time.time()},
    )


def remover_trava() -> None:
    with contextlib.suppress(FileNotFoundError):
        TRAVA_FILE.unlink()
