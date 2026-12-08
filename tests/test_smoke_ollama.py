"""Smoke test com o Ollama real.

Pulado automaticamente se o Ollama nao estiver rodando.
Separado dos testes com fixtures (tests/test_generator.py).
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

import pytest

OLLAMA_URL = "http://localhost:11434"
MODELO = os.getenv("OLLAMA_SMOKE_MODEL", "qwen3:8b")


def _ollama_rodando() -> bool:
    """Verifica se o Ollama esta respondendo."""
    try:
        with urllib.request.urlopen(OLLAMA_URL + "/api/tags", timeout=3) as resp:
            return resp.status == 200
    except (urllib.error.URLError, OSError):
        return False


pytestmark = pytest.mark.skipif(
    not _ollama_rodando(),
    reason="Ollama nao esta rodando em http://localhost:11434",
)


def _chamar(payload: dict) -> dict:
    dados = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        OLLAMA_URL + "/api/chat",
        data=dados,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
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


class TestSmokeOllama:
    """Testes de smoke com o Ollama real."""

    @pytest.mark.ollama
    def test_geracao_com_ollama_real(self):
        """Gera uma questao com o Ollama real e valida o JSON."""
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
                    "content": (
                        "Area: Matematica\nAssunto: Geometria\nTexto base: Um "
                        "triangulo retangulo tem catetos de 3 e 4. Qual e a "
                        "hipotenusa?\n/no_think"
                    ),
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

        # Thinking deve estar vazio (think:false)
        assert thinking == "", f"Thinking nao esta vazio: {thinking[:100]}"
        # Nao deve ser truncado por length
        assert done_reason != "length", f"Resposta truncada por length: {done_reason}"
        # JSON deve ser valido
        assert _json_valido(conteudo), f"JSON invalido: {conteudo[:200]}"
        # Deve conter campos obrigatorios
        dados_json = json.loads(conteudo[conteudo.find("{") : conteudo.rfind("}") + 1])
        assert str(dados_json.get("gabarito", "")).strip().upper() in (
            "A", "B", "C", "D", "E",
        )
        assert dados_json.get("area") in ("Matematica", "Linguagens", "Natureza", "Humanas")

    @pytest.mark.ollama
    def test_resolucao_com_ollama_real(self):
        """Resolve uma questão com o Ollama real e valida a letra A-E."""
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
                    "content": (
                        "/no_think\nArea: Matematica\nEnunciado: Um triangulo "
                        "retangulo tem catetos de 3 e 4. Qual e a hipotenusa?\n"
                        "Alternativas: A - 5; B - 4; C - 3; D - 2; E - 1"
                    ),
                },
            ],
            "stream": False,
            "think": False,
            "keep_alive": "30m",
            "options": {"temperature": 0.0, "num_predict": 16},
        }
        dados = _chamar(payload)
        conteudo = dados.get("message", {}).get("content", "") or ""
        done_reason = dados.get("done_reason")

        # Resposta nao pode estar vazia (vazio = falha, nao "?")
        assert conteudo.strip(), "Resolucao vazia (tratada como falha)"
        # done_reason nao pode ser vazio (deve ser stop ou length)
        assert done_reason in ("stop", "length"), f"done_reason inesperado: {done_reason}"
        # Se houver letra A-E, extrair; se nao, e falha de extracao do modelo
        match = re.search(r"\b([A-E])\b", conteudo.upper())
        if match:
            letra = match.group(1)
            assert letra in ("A", "B", "C", "D", "E")
        else:
            # Modelo nao retornou letra valida — falha de extracao, nao de vazio
            pytest.fail(f"Modelo nao retornou letra A-E: {conteudo[:100]}")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
