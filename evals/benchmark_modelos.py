"""Benchmark simplificado de modelos Ollama para a Etapa 4.

Testa cada modelo com chamadas individuais, medindo tempo e validade do JSON.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

import requests

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
TIMEOUT = 180

PROMPT_SISTEMA = (
    "Voce e um especialista em questoes do ENEM. Gere UMA questao de "
    "multipla escolha com 5 alternativas (A-E). Responda APENAS com um "
    "objeto JSON valido, sem texto adicional, sem tags think."
)
PROMPT_USUARIO = (
    "Area: Matematica\nAssunto: Geometria\nTexto base: Um triangulo retangulo "
    "tem catetos de 3 e 4. Qual e a hipotenusa?\n"
)
SCHEMA = {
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
    "required": ["area", "assunto", "dificuldade", "comando_questao", "enunciado",
                 "alternativa_a", "alternativa_b", "alternativa_c",
                 "alternativa_d", "alternativa_e", "gabarito", "explicacao"],
}

MODELOS = ["qwen3.5:4b", "qwen3:4b"]


def json_valido(texto: str) -> bool:
    try:
        ini = texto.find("{")
        fim = texto.rfind("}")
        if ini == -1 or fim == -1 or fim <= ini:
            return False
        json.loads(texto[ini:fim + 1])
        return True
    except (json.JSONDecodeError, ValueError):
        return False


def chamar(modelo: str, think: bool, usar_format: bool) -> dict[str, Any]:
    payload = {
        "model": modelo,
        "messages": [
            {"role": "system", "content": PROMPT_SISTEMA},
            {"role": "user", "content": PROMPT_USUARIO},
        ],
        "stream": False,
        "think": think,
        "keep_alive": "30m",
        "options": {"temperature": 0.2, "num_predict": 900},
    }
    if usar_format:
        payload["format"] = SCHEMA

    inicio = time.time()
    try:
        resp = requests.post(f"{OLLAMA_BASE_URL}/api/chat", json=payload, timeout=TIMEOUT)
        resp.raise_for_status()
        dados = resp.json()
        conteudo = dados.get("message", {}).get("content", "") or ""
        tempo = time.time() - inicio
        return {
            "tempo": round(tempo, 2),
            "conteudo": conteudo,
            "json_valido": json_valido(conteudo),
            "erro": None,
        }
    except Exception as exc:
        return {"tempo": round(time.time() - inicio, 2), "conteudo": "", "json_valido": False, "erro": str(exc)}


def main() -> None:
    linhas = []
    linhas.append("# Benchmark de Modelos - Etapa 4")
    linhas.append("")
    linhas.append("| Modelo | Think | Format | Tempo (s) | JSON válido | Erro |")
    linhas.append("|--------|-------|--------|-----------|-------------|------|")

    resumo = []
    for modelo in MODELOS:
        print(f"=== {modelo} ===")
        for think in (False, True):
            for usar_format in (True, False):
                r = chamar(modelo, think, usar_format)
                print(f"  think={think}, format={usar_format}: {r['tempo']}s, JSON={r['json_valido']}, erro={r['erro']}")
                linhas.append(
                    f"| {modelo} | {think} | {usar_format} | {r['tempo']} | {r['json_valido']} | {r['erro'] or '-'} |"
                )
                resumo.append({
                    "modelo": modelo, "think": think, "format": usar_format,
                    "tempo": r["tempo"], "json_valido": r["json_valido"], "erro": r["erro"],
                })
        linhas.append("")

    # Encontrar melhor configuração com JSON válido
    validos = [r for r in resumo if r["json_valido"]]
    if validos:
        melhor = min(validos, key=lambda r: r["tempo"])
        linhas.append("## Melhor configuração (JSON válido)")
        linhas.append("")
        linhas.append(f"- Modelo: {melhor['modelo']}")
        linhas.append(f"- Think: {melhor['think']}")
        linhas.append(f"- Format: {melhor['format']}")
        linhas.append(f"- Tempo: {melhor['tempo']}s")
        if melhor["tempo"] > 20:
            linhas.append(
                "- AVISO: tempo acima de 20s. Revisar a configuracao "
                "antes de usar em producao."
            )
    else:
        linhas.append("## Melhor configuração")
        linhas.append("")
        linhas.append("Nenhuma configuração retornou JSON válido.")

    arquivo = Path("evals/benchmark.md")
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    with open(arquivo, "w", encoding="utf-8") as f:
        f.write("\n".join(linhas))

    print(f"\nResultado salvo em {arquivo}")


if __name__ == "__main__":
    main()
