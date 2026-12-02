"""Smoke tests com o Ollama real.

Estes testes requerem o Ollama rodando em http://localhost:11434.
Eles são pulados por padrão (marcador 'ollama').
Rodar com: pytest -m ollama
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request

import pytest

OLLAMA_URL = "http://localhost:11434"
MODELO = "qwen3:4b"


def _ollama_rodando() -> bool:
    """Verifica se o Ollama está respondendo."""
    try:
        with urllib.request.urlopen(OLLAMA_URL + "/api/tags", timeout=3) as resp:
            return resp.status == 200
    except (urllib.error.URLError, OSError):
        return False


pytestmark = pytest.mark.skipif(
    not _ollama_rodando(),
    reason="Ollama não está rodando em http://localhost:11434",
)


def _chamar(payload: dict, timeout: int = 120) -> dict:
    dados = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        OLLAMA_URL + "/api/chat",
        data=dados,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _json_valido(texto: str) -> bool:
    try:
        ini = texto.find("{")
        fim = texto.rfind("}")
        if ini == -1 or fim == -1 or fim <= ini:
            return False
        json.loads(texto[ini : fim + 1])
        return True
    except (json.JSONDecodeError, ValueError):
        return False


class TestOllamaGeracao:
    """Testes de geração com o Ollama real."""

    @pytest.mark.ollama
    def test_geracao_json_valido(self):
        """Gera uma questão com /no_think + format + num_predict 900 e valida JSON."""
        payload = {
            "model": MODELO,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Voce e um especialista em questoes do ENEM. Gere UMA "
                        "questao de multipla escolha com 5 alternativas (A-E). "
                        "Responda APENAS com um objeto JSON valido, sem texto "
                        "adicional, sem tags think."
                    ),
                },
                {
                    "role": "user",
                    "content": "/no_think\nArea: Matematica\nAssunto: Geometria\n"
                    "Texto base: Um triangulo retangulo tem catetos de 3 e 4. "
                    "Qual e a hipotenusa?\n",
                },
            ],
            "stream": False,
            "think": False,
            "keep_alive": "30m",
            "format": {
                "type": "object",
                "properties": {
                    "area": {"type": "string"},
                    "assunto": {"type": "string"},
                    "dificuldade": {"type": "string"},
                    "comando_questao": {"type": "string"},
                    "enunciado": {"type": "string"},
                    "alternativa_a": {"type": "string"},
                    "alternativa_b": {"type": "string"},
                    "alternativa_c": {"type": "string"},
                    "alternativa_d": {"type": "string"},
                    "alternativa_e": {"type": "string"},
                    "gabarito": {"type": "string"},
                    "explicacao": {"type": "string"},
                },
                "required": [
                    "area", "assunto", "dificuldade", "comando_questao",
                    "enunciado", "alternativa_a", "alternativa_b",
                    "alternativa_c", "alternativa_d", "alternativa_e",
                    "gabarito", "explicacao",
                ],
            },
            "options": {"temperature": 0.2, "num_predict": 900},
        }
        dados = _chamar(payload)
        conteudo = dados.get("message", {}).get("content", "") or ""
        thinking = dados.get("message", {}).get("thinking", "") or ""
        done_reason = dados.get("done_reason")

        assert thinking == "", f"Thinking não está vazio: {thinking[:100]}"
        assert done_reason != "length", f"Resposta truncada por length: {done_reason}"
        assert _json_valido(conteudo), f"JSON inválido: {conteudo[:200]}"
        dados_json = json.loads(
            conteudo[conteudo.find("{") : conteudo.rfind("}") + 1]
        )
        assert str(dados_json.get("gabarito", "")).strip().upper() in (
            "A", "B", "C", "D", "E",
        )
        assert dados_json.get("area") in (
            "Matematica", "Linguagens", "Natureza", "Humanas",
        )


class TestOllamaResolucao:
    """Testes de resolução com o Ollama real."""

    @pytest.mark.ollama
    def test_resolucao_letra_a_e(self):
        """Resolve uma questão respondendo apenas com a letra A-E."""
        payload = {
            "model": MODELO,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Voce e um especialista em questoes do ENEM. Responda "
                        "APENAS com a letra da alternativa correta (A, B, C, "
                        "D ou E), sem explicacao adicional."
                    ),
                },
                {
                    "role": "user",
                    "content": "/no_think\nArea: Matematica\nEnunciado: Um triangulo "
                    "retangulo tem catetos de 3 e 4. Qual e a hipotenusa?\n"
                    "Alternativas: A - 5; B - 4; C - 3; D - 2; E - 1\n",
                },
            ],
            "stream": False,
            "think": False,
            "keep_alive": "30m",
            "format": {
                "type": "object",
                "properties": {
                    "resposta": {
                        "type": "string",
                        "enum": ["A", "B", "C", "D", "E"],
                    }
                },
                "required": ["resposta"],
            },
            "options": {"temperature": 0.0, "num_predict": 60},
        }
        dados = _chamar(payload)
        conteudo = dados.get("message", {}).get("content", "") or ""
        done_reason = dados.get("done_reason")

        assert conteudo.strip(), "Resposta vazia (tratada como falha)"
        assert done_reason in ("stop", "length"), f"done_reason inesperado: {done_reason}"
        match = __import__("re").search(r"\b([A-E])\b", conteudo.upper())
        if match:
            letra = match.group(1)
            assert letra in ("A", "B", "C", "D", "E")
        else:
            pytest.fail(f"Modelo não retornou letra A-E: {conteudo[:100]}")
