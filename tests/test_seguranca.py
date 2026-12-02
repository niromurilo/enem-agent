"""Testes de seguranca: validacao de URL e sanitizacao do terminal."""

from __future__ import annotations

import pytest

from src.llm_client import LLMClient
from src.texto import redigir_segredos, sanitizar_para_terminal


def test_groq_url_http_externa_e_rejeitada(monkeypatch) -> None:
    monkeypatch.setenv("GROQ_BASE_URL", "http://api.groq.com/openai/v1")
    monkeypatch.setenv("GROQ_API_KEY", "chave-de-teste")
    with pytest.raises(ValueError, match="https"):
        LLMClient()


def test_groq_url_http_localhost_e_permitida(monkeypatch) -> None:
    monkeypatch.setenv("GROQ_BASE_URL", "http://localhost:8000/v1")
    monkeypatch.setenv("GROQ_API_KEY", "chave-de-teste")
    cliente = LLMClient()
    assert cliente.groq_base_url == "http://localhost:8000/v1"


def test_groq_url_invalida_e_rejeitada(monkeypatch) -> None:
    monkeypatch.setenv("GROQ_BASE_URL", "api.groq.com")
    monkeypatch.setenv("GROQ_API_KEY", "chave-de-teste")
    with pytest.raises(ValueError, match="invalida"):
        LLMClient()


def test_sanitizar_remove_sequencias_ansi() -> None:
    texto = "\x1b[31mvermelho\x1b[0m\x1b]0;titulo\x07ok"
    assert sanitizar_para_terminal(texto) == "vermelhook"


def test_sanitizar_remove_caracteres_de_controle() -> None:
    assert sanitizar_para_terminal("a\x00b\tc\nd") == "ab\tc\nd"


def test_sanitizar_remove_controles_bidirecionais() -> None:
    texto = "seguro\u202eevil\u2066fim\u200f"
    assert sanitizar_para_terminal(texto) == "seguroevilfim"


def test_redigir_segredos_remove_org_e_chaves() -> None:
    texto = (
        "organization org_EXEMPLOINVALIDO123 "
        "chave gsk_EXEMPLOINVALIDO123 e sk-proj-EXEMPLOINVALIDO"
    )
    limpo = redigir_segredos(texto)
    assert "org_EXEMPLOINVALIDO123" not in limpo
    assert "gsk_EXEMPLOINVALIDO123" not in limpo
    assert "sk-proj-EXEMPLOINVALIDO" not in limpo
    assert limpo.count("[removido]") == 3
