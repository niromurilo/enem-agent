"""Testes da chamada de texto e da limpeza de respostas do modelo."""

from __future__ import annotations

import pytest

import src.loop_agent.llm as llm
from src.llm_client import LLMClient, ProvedorIA


def test_chamar_llm_texto_aceita_texto_sem_json(monkeypatch):
    """O gerador usa texto estruturado (ENUNCIADO/A/B/...), nao JSON."""

    def resposta_falsa(self, provedor, mensagens, *args, **kwargs):
        return "ENUNCIADO: Quanto e 2 + 2?\nA) 2\nB) 3\nC) 4\nGABARITO: C"

    monkeypatch.setattr(LLMClient, "_chamar_provedor", resposta_falsa)

    texto, erro = llm.chamar_llm_texto(
        "sistema", "usuario", think=False, tentativas=1, provider="ollama"
    )

    assert erro is None
    assert texto is not None
    assert texto.startswith("ENUNCIADO:")


def test_testar_modelo_disponivel_repassa_modelo_e_provider(monkeypatch):
    """O teste de modelo precisa testar o Ollama e o modelo recebido."""
    capturado: dict = {}

    def chamar_falso(**kwargs):
        capturado.update(kwargs)
        return object(), None

    monkeypatch.setattr(llm, "chamar_llm_json", chamar_falso)

    resultado = llm.testar_modelo_disponivel("qwen3:8b")

    assert capturado["modelo"] == "qwen3:8b"
    assert capturado["provider"] == "ollama"
    assert resultado["disponivel"] is True
    assert resultado["json_valido"] is True


def test_limpar_resposta_texto_preserva_chaves_de_latex():
    """O modo texto nao pode recortar LaTeX como \\frac{b}{2a} como se fosse JSON."""
    texto = (
        "ENUNCIADO: Qual o vertice de f(x)=x^2? Use \\frac{-b}{2a}.\n"
        "A) 0\nGABARITO: A"
    )

    limpo = llm._limpar_resposta(texto, extrair_json=False)

    assert limpo == texto
    assert "{2a}" in limpo
    assert limpo.startswith("ENUNCIADO:")


def test_limpar_resposta_remove_think_com_chaves():
    """Chaves dentro do bloco think nao podem ser confundidas com o JSON final."""
    cliente = LLMClient(modelo="fake", provider="ollama")
    texto = (
        '<think >vou usar {"area": "Errada"} como rascunho</think >\n'
        '{"area": "Matematica", "gabarito": "C"}'
    )

    limpo = cliente._limpar_resposta(texto)

    assert limpo == '{"area": "Matematica", "gabarito": "C"}'


def test_provider_explicito_nao_mistura_com_nuvem():
    """LLM_PROVIDER=ollama deve manter os prompts apenas no computador local."""
    cliente = LLMClient(modelo="fake", provider="ollama")

    assert [p.nome for p in cliente._provedores_ordenados()] == ["ollama"]


def test_chamar_mensagens_faz_fallback_quando_provedor_falha(monkeypatch):
    """Se o primeiro provedor falhar, o cliente deve tentar o seguinte."""
    cliente = LLMClient(modelo="fake", provider="auto")
    primeiro = ProvedorIA("groq", "groq", "k1", "https://groq.test", "m1")
    segundo = ProvedorIA("openrouter", "openrouter", "k2", "https://or.test", "m2")
    monkeypatch.setattr(
        cliente, "_provedores_ordenados", lambda: [primeiro, segundo]
    )
    chamados: list[str] = []

    def chamar_falso(self, provedor, mensagens, *args, **kwargs):
        chamados.append(provedor.nome)
        if provedor.nome == "groq":
            raise RuntimeError("401 invalid key")
        return "resposta do segundo provedor"

    monkeypatch.setattr(LLMClient, "_chamar_provedor", chamar_falso)

    texto, provedor = cliente.chamar_mensagens(
        [{"role": "user", "content": "oi"}]
    )

    assert chamados == ["groq", "openrouter"]
    assert provedor == "openrouter"
    assert texto == "resposta do segundo provedor"
    assert cliente.provedor_efetivo == "openrouter"


def test_chamar_mensagens_levanta_erro_quando_todos_falham(monkeypatch):
    cliente = LLMClient(modelo="fake", provider="auto")
    provedor = ProvedorIA("ollama", "ollama", "", "http://local.test", "m")
    monkeypatch.setattr(cliente, "_provedores_ordenados", lambda: [provedor])
    def falhar(*_args, **_kwargs):
        raise RuntimeError("offline")

    monkeypatch.setattr(LLMClient, "_chamar_provedor", falhar)

    with pytest.raises(RuntimeError, match="todos os provedores falharam"):
        cliente.chamar_mensagens([{"role": "user", "content": "oi"}])
