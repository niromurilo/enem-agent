"""Caminhos compartilhados do projeto.

Os caminhos sao resolvidos a partir da raiz do repositorio, para que a CLI
funcione independentemente do diretorio de onde for executada.
"""

from __future__ import annotations

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
USER_DIR = DATA_DIR / "user"
