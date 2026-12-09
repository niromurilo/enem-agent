"""Caminhos compartilhados do projeto.

Os caminhos sao resolvidos a partir da raiz do repositorio, para que a CLI
funcione independentemente do diretorio de onde for executada.
"""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
USER_DIR = DATA_DIR / "user"
SESSOES_ATIVAS_DIR = USER_DIR / "sessoes_ativas"
HISTORICO_DEMO_FILE = DATA_DIR / "exemplo_historico.jsonl"


def vault_relatorios() -> Path:
    """Retorna a pasta de relatorios do cofre, configuravel por ENEM_VAULT."""
    raiz = Path(os.environ.get("ENEM_VAULT", r"C:\Segundo Cérebro"))
    return raiz / "enem-agent" / "relatorios"


VAULT_RELATORIOS = vault_relatorios()
