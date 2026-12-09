"""Testes dos rotulos de exibicao."""

from __future__ import annotations

import pytest

from src.rotulos import rotulo_area, rotulo_provider, rotulo_tipo_erro


@pytest.mark.parametrize(
    ("area", "esperado"),
    [
        ("Matematica", "Matemática"),
        ("Linguagens", "Linguagens"),
        ("Humanas", "Ciências Humanas"),
        ("Natureza", "Ciências da Natureza"),
        ("Outra", "Outra"),
        (None, "Sem área"),
        ("", "Sem área"),
    ],
)
def test_rotulo_area(area, esperado):
    assert rotulo_area(area) == esperado


def test_rotulo_area_nao_expoe_none():
    assert rotulo_area(None) == "Sem área"
    assert rotulo_area(None) != "None"


def test_rotulo_provider_desconhecido_mantem_valor():
    assert rotulo_provider("groq") == "Groq (nuvem)"
    assert rotulo_provider("desconhecido") == "desconhecido"


def test_rotulo_tipo_erro_vazio():
    assert rotulo_tipo_erro(None) == "Não informado"
