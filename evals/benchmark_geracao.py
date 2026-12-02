"""Benchmark focado do gerador: N geracoes por modelo/provedor.

Mede a taxa de JSON valido na primeira tentativa e apos ate 2 tentativas,
além do tempo medio por chamada. Serve para comparar Groq e Ollama com
numeros reais, sem depender da avaliacao longa de 50 questoes.

Uso:
    python evals/benchmark_geracao.py --provider ollama --quantidade 5
    python evals/benchmark_geracao.py --provider groq --quantidade 5
    python evals/benchmark_geracao.py --provider ollama --modelo qwen3:4b --modelo qwen3.5:4b
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.llm_client import LLMClient

EVALS_DIR = Path(__file__).resolve().parent

TEXTOS = [
    (
        "Matematica",
        "Porcentagem",
        "Uma loja oferece 20% de desconto em um produto de R$ 150,00. "
        "Qual e o valor final do produto?",
    ),
    (
        "Natureza",
        "Fotossintese",
        "A fotossintese converte luz solar em energia quimica nas plantas, "
        "liberando oxigenio para a atmosfera.",
    ),
    (
        "Humanas",
        "Revolucao Francesa",
        "A Revolucao Francesa teve inicio em 1789 com a tomada da Bastilha "
        "e alterou profundamente a politica europeia.",
    ),
    (
        "Linguagens",
        "Interpretacao de texto",
        "Ler com atencao exige identificar a ideia principal, o contexto e "
        "as intencoes do autor, nao apenas as palavras isoladas.",
    ),
    (
        "Matematica",
        "Probabilidade",
        "Em uma urna com 3 bolas vermelhas e 2 bolas azuis, qual e a "
        "probabilidade de retirar uma bola vermelha ao acaso?",
    ),
]

MODELOS_PADRAO = {
    "ollama": ["qwen3:4b", "qwen3.5:4b"],
    "groq": ["openai/gpt-oss-120b"],
}


def _nome_arquivo(provider: str, modelo: str) -> str:
    seguro = modelo.replace(":", "-").replace("/", "-")
    return f"benchmark_{provider}_{seguro}.json"


def executar(provider: str, modelos: list[str], quantidade: int) -> None:
    """Executa o benchmark para cada modelo e grava o resultado em JSON."""
    for modelo in modelos:
        cliente = LLMClient(modelo=modelo, provider=provider)
        provedor_real = cliente.provider_efetivo
        # Em benchmark, nao misturar provedores: o fallback mascararia falhas.
        cliente.fallback_ollama = False
        registros: list[dict] = []
        inicio_modelo = time.time()

        print(f"\n=== {provedor_real} / {modelo} ===", flush=True)
        for indice in range(quantidade):
            area, assunto, texto = TEXTOS[indice % len(TEXTOS)]
            print(
                f"  {indice + 1}/{quantidade}: {area} / {assunto}...",
                end=" ",
                flush=True,
            )
            inicio = time.time()
            resultado = cliente.gerar_questao(
                texto, area, assunto, tentativa_maxima=2, timeout=180
            )
            duracao = round(time.time() - inicio, 2)
            valida = resultado.get("questao") is not None
            primeira = valida and resultado.get("tentativa") == 1
            registros.append(
                {
                    "indice": indice + 1,
                    "area": area,
                    "assunto": assunto,
                    "valida": valida,
                    "valida_primeira": primeira,
                    "tentativas": resultado.get("tentativas_total"),
                    "tempo_s": duracao,
                    "erro": resultado.get("erro"),
                }
            )
            estado = "OK" if primeira else ("OK_2A" if valida else "FALHOU")
            print(f"{estado} ({duracao:.1f}s)", flush=True)

        validas = sum(1 for r in registros if r["valida"])
        primeira = sum(1 for r in registros if r["valida_primeira"])
        tempos = [r["tempo_s"] for r in registros]
        resumo = {
            "provider": provedor_real,
            "modelo": modelo,
            "data": datetime.now().isoformat(timespec="seconds"),
            "quantidade": quantidade,
            "validas": validas,
            "validas_primeira": primeira,
            "taxa_valida": round(validas / quantidade, 3),
            "taxa_primeira": round(primeira / quantidade, 3),
            "tempo_medio_s": round(sum(tempos) / len(tempos), 2),
            "tempo_min_s": min(tempos),
            "tempo_max_s": max(tempos),
            "tempo_total_s": round(time.time() - inicio_modelo, 2),
            "registros": registros,
        }
        destino = EVALS_DIR / _nome_arquivo(provedor_real, modelo)
        destino.write_text(
            json.dumps(resumo, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        print(
            f"  RESUMO: {validas}/{quantidade} validas "
            f"({validas / quantidade * 100:.0f}%), "
            f"{primeira}/{quantidade} na 1a tentativa, "
            f"media {resumo['tempo_medio_s']:.1f}s",
            flush=True,
        )
        print(f"  Salvo em {destino}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark do gerador de questoes")
    parser.add_argument(
        "--provider",
        choices=("auto", "groq", "ollama"),
        default="ollama",
        help="Provedor de IA a medir",
    )
    parser.add_argument(
        "--modelo",
        action="append",
        dest="modelos",
        help="Modelo a medir (pode repetir). Padrao depende do provedor.",
    )
    parser.add_argument(
        "--quantidade",
        type=int,
        default=5,
        help="Geracoes por modelo (padrao: 5)",
    )
    args = parser.parse_args()

    if args.quantidade < 1:
        parser.error("--quantidade deve ser maior que zero")

    modelos = args.modelos or MODELOS_PADRAO.get(args.provider, [])
    if not modelos:
        parser.error("informe --modelo para o provedor escolhido")

    executar(args.provider, modelos, args.quantidade)


if __name__ == "__main__":
    main()
