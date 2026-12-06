"""Testes dos caminhos compartilhados do projeto."""

from __future__ import annotations

from pathlib import Path

import pytest

from src import config
from src.loop_agent import orquestrador, planejador, relatorio


def test_vault_relatorios_respeita_enem_vault(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ENEM_VAULT", str(tmp_path))

    assert config.vault_relatorios() == tmp_path / "enem-agent" / "relatorios"


def test_modulos_compartilham_o_mesmo_vault() -> None:
    assert orquestrador.VAULT_RELATORIOS == config.VAULT_RELATORIOS
    assert relatorio.VAULT_RELATORIOS == config.VAULT_RELATORIOS
    assert planejador.VAULT_RELATORIOS == config.VAULT_RELATORIOS
