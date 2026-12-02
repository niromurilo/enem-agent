"""Exemplo didatico: gerador + validador + orquestrador (Ollama local).

Uso:  python exemplos/loop_minimo.py "funcoes do 2o grau"

Requer:
    pip install -U ollama pydantic
    ollama serve
    ollama pull qwen3:4b

Este arquivo demonstra o padroes da Anthropic:
- Orchestrator-Workers: o orquestrador (codigo) decide a ordem, delega para
  workers (gerador, validador).
- Evaluator-Optimizer: gerador cria, validador avalia sem ver o gabarito,
  devolve feedback, repete ate aprovar ou estourar o limite.
- Human-in-the-Loop: questoes geradas so entram no simulado apos aprovacao
  humana (status aprovada_humana).
"""

from __future__ import annotations

import sys
from pathlib import Path

# Adiciona a raiz do repositorio ao path para importar src.loop_agent
RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from src.loop_agent.orquestrador import orquestrar  # noqa: E402


def main() -> None:
    tema = " ".join(sys.argv[1:]) or "interpretacao de texto"
    print(f"Gerando questoes para o topico: {tema}")
    print("Aguarde... (pode levar alguns minutos por questao)\n")

    resultado = orquestrar(
        topico=tema,
        area="Matematica",
        assunto="Geral",
    )

    print("\n" + "=" * 50)
    print("RESULTADO")
    print("=" * 50)
    print(f"Sucesso: {resultado.sucesso}")
    print(f"Mensagem: {resultado.mensagem}")
    print(f"Artifacts: {resultado.artifacts}")
    print(f"Questoes aprovadas: {len(resultado.questoes_aprovadas)}")
    for q in resultado.questoes_aprovadas:
        print(f"  - {q['id_questao']}: {q['enunciado'][:60]}...")


if __name__ == "__main__":
    main()
