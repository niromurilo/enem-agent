"""Configuracao de testes para o cliente LLM.

Desabilita chaves de provedores de nuvem (Groq, OpenRouter) por default,
de modo que so o Ollama local esteja ativo durante os testes. Testes que
precisam de Groq devem usar monkeypatch.setenv("GROQ_API_KEY", ...) explicitamente.
"""

import os
import pytest


@pytest.fixture(autouse=True)
def _desabilitar_provedores_nuvem(monkeypatch):
    """Remove chaves de API de nuvem antes de cada teste."""
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
