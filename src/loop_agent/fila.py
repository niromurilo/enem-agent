"""Fila de tarefas com travas para evitar processamento duplicado.

Operacoes sao atomicas (arquivo temporario + os.replace) e o travar/destravar
usa o mesmo mecanismo de lock do estado compartilhado.

A fila tem um ciclo de vida proprio (``StatusFila``), separado do status de
planejamento em ``contratos.Tarefa`` (todo/doing/review/done/blocked).
"""

from __future__ import annotations

import contextlib
import json
import os
import shutil
import time
from pathlib import Path
from typing import Any, Final, Literal

from src.config import BASE_DIR

StatusFila = Literal["pendente", "em_andamento", "concluido", "falhou"]

STATUS_PENDENTE: Final[StatusFila] = "pendente"
STATUS_EM_ANDAMENTO: Final[StatusFila] = "em_andamento"
STATUS_CONCLUIDO: Final[StatusFila] = "concluido"
STATUS_FALHOU: Final[StatusFila] = "falhou"

FILA_DIR = BASE_DIR / "data" / "fila"
PENDENTE_DIR = FILA_DIR / "pendente"
EM_ANDAMENTO_DIR = FILA_DIR / "em_andamento"
CONCLUIDO_DIR = FILA_DIR / "concluido"
FALHOU_DIR = FILA_DIR / "falhou"
TRAVA_FILE = BASE_DIR / "data" / "fila.lock"

TRAVA_MAX_SEGUNDOS = 30 * 60  # trava considerada velha apos 30 minutos


def _inicializar_pastas() -> None:
    """Garante que todas as pastas da fila existam."""
    for pasta in (PENDENTE_DIR, EM_ANDAMENTO_DIR, CONCLUIDO_DIR, FALHOU_DIR):
        pasta.mkdir(parents=True, exist_ok=True)


def _ler_json(caminho: Path, padrao: Any) -> Any:
    try:
        return json.loads(caminho.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return padrao


def _tarefa_valida(tarefa: Any) -> bool:
    """Uma tarefa precisa ser um objeto JSON com id textual nao vazio."""
    return (
        isinstance(tarefa, dict)
        and isinstance(tarefa.get("id"), str)
        and bool(tarefa["id"].strip())
    )


def _salvar_json(caminho: Path, dados: Any) -> None:
    """Escreve JSON de forma atomica."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    tmp = caminho.with_suffix(".tmp")
    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, caminho)


def criar_tarefa(titulo: str, descricao: str, dados: dict[str, Any] | None = None) -> str:
    """Cria uma nova tarefa na fila pendente e retorna seu id."""
    _inicializar_pastas()
    import hashlib

    dados = dados or {}
    id_tarefa = hashlib.sha1(
        f"{titulo}|{descricao}|{time.time()}".encode(),
        usedforsecurity=False,
    ).hexdigest()[:12]

    tarefa = {
        "id": id_tarefa,
        "titulo": titulo,
        "descricao": descricao,
        "status": STATUS_PENDENTE,
        "criado_em": time.time(),
        "iniciado_em": None,
        "concluido_em": None,
        "dados": dados,
    }

    _salvar_json(PENDENTE_DIR / f"{id_tarefa}.json", tarefa)
    return id_tarefa


def listar_pendentes() -> list[dict[str, Any]]:
    """Lista todas as tarefas pendentes (mais antigas primeiro)."""
    _inicializar_pastas()
    tarefas = []
    for caminho in sorted(PENDENTE_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime):
        tarefa = _ler_json(caminho, {})
        if _tarefa_valida(tarefa):
            tarefas.append(tarefa)
    return tarefas


def pegar_tarefa() -> dict[str, Any] | None:
    """Pega a proxima tarefa pendente e move para em_andamento.

    Retorna None se nao houver tarefas ou se outra tarefa ja estiver em
    andamento (trava ativa). A operacao e atomica: renomeia o arquivo.
    """
    _inicializar_pastas()

    # Trava: se ja existe uma tarefa em andamento, nao pega outra
    em_andamento = list(EM_ANDAMENTO_DIR.glob("*.json"))
    if em_andamento:
        return None

    pendentes = listar_pendentes()
    if not pendentes:
        return None

    tarefa = pendentes[0]
    id_tarefa = tarefa["id"]

    origem = PENDENTE_DIR / f"{id_tarefa}.json"
    destino = EM_ANDAMENTO_DIR / f"{id_tarefa}.json"

    try:
        os.replace(origem, destino)
    except FileNotFoundError:
        return None

    tarefa["status"] = STATUS_EM_ANDAMENTO
    tarefa["iniciado_em"] = time.time()
    _salvar_json(destino, tarefa)
    return tarefa


def concluir_tarefa(id_tarefa: str, resultado: dict[str, Any] | None = None) -> bool:
    """Move a tarefa de em_andamento para concluido."""
    origem = EM_ANDAMENTO_DIR / f"{id_tarefa}.json"
    destino = CONCLUIDO_DIR / f"{id_tarefa}.json"

    if not origem.exists():
        return False

    tarefa = _ler_json(origem, {})
    if not _tarefa_valida(tarefa):
        return False
    tarefa["status"] = STATUS_CONCLUIDO
    tarefa["concluido_em"] = time.time()
    if resultado:
        tarefa["resultado"] = resultado

    _salvar_json(destino, tarefa)
    with contextlib.suppress(FileNotFoundError):
        origem.unlink()
    return True


def falhar_tarefa(id_tarefa: str, erro: str | None = None) -> bool:
    """Move a tarefa de em_andamento para falhou."""
    origem = EM_ANDAMENTO_DIR / f"{id_tarefa}.json"
    destino = FALHOU_DIR / f"{id_tarefa}.json"

    if not origem.exists():
        return False

    tarefa = _ler_json(origem, {})
    if not _tarefa_valida(tarefa):
        return False
    tarefa["status"] = STATUS_FALHOU
    tarefa["concluido_em"] = time.time()
    if erro:
        tarefa["erro"] = erro

    _salvar_json(destino, tarefa)
    with contextlib.suppress(FileNotFoundError):
        origem.unlink()
    return True


def esta_travar() -> bool:
    """Verifica se existe trava ativa na fila (criada ha menos de 30 min)."""
    if not TRAVA_FILE.exists():
        return False
    try:
        dados = json.loads(TRAVA_FILE.read_text(encoding="utf-8"))
        criado_em = dados.get("criado_em", 0)
        return (time.time() - criado_em) < TRAVA_MAX_SEGUNDOS
    except (json.JSONDecodeError, OSError):
        return False


def criar_trava(agente: str) -> None:
    """Cria trava na fila para o agente especificado."""
    TRAVA_FILE.parent.mkdir(parents=True, exist_ok=True)
    _salvar_json(
        TRAVA_FILE,
        {"agente": agente, "criado_em": time.time()},
    )


def remover_trava() -> None:
    """Remove a trava da fila."""
    with contextlib.suppress(FileNotFoundError):
        TRAVA_FILE.unlink()


def limpar_em_andamento_antigo(maximo_segundos: int = 30 * 60) -> int:
    """Move tarefas em andamento ha mais de X segundos de volta para pendente.

    Retorna quantas foram reenfileiradas.
    """
    _inicializar_pastas()
    reenfileiradas = 0
    agora = time.time()
    for caminho in EM_ANDAMENTO_DIR.glob("*.json"):
        tarefa = _ler_json(caminho, {})
        iniciado_em = tarefa.get("iniciado_em")
        if iniciado_em is not None and (agora - iniciado_em) > maximo_segundos:
            destino = PENDENTE_DIR / caminho.name
            shutil.move(str(caminho), str(destino))
            tarefa["status"] = STATUS_PENDENTE
            tarefa["iniciado_em"] = None
            _salvar_json(destino, tarefa)
            reenfileiradas += 1
    return reenfileiradas


def contar_por_status() -> dict[str, int]:
    """Retorna contagem de tarefas por status."""
    _inicializar_pastas()
    return {
        STATUS_PENDENTE: len(list(PENDENTE_DIR.glob("*.json"))),
        STATUS_EM_ANDAMENTO: len(list(EM_ANDAMENTO_DIR.glob("*.json"))),
        STATUS_CONCLUIDO: len(list(CONCLUIDO_DIR.glob("*.json"))),
        STATUS_FALHOU: len(list(FALHOU_DIR.glob("*.json"))),
    }
