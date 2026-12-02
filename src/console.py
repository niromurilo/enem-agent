"""Configuracao do console para execucao em Windows e Linux."""

from __future__ import annotations

import sys


def configurar_saida_utf8() -> None:
    """Forca UTF-8 em stdout/stderr quando o terminal permite."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                continue
