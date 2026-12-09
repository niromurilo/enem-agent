"""Loop de agentes para o enem-agent — inspirado na arquitetura da Anthropic.

Camadas:
- Orquestrador (código Python): decide a ordem, aplica limites, registra eventos.
- Gerador (IA via Groq/OpenRouter/Ollama): cria questoes em texto estruturado e as
  converte em dicionario.
- Validador (regras em codigo puro): valida formato, campos e duplicatas.
  O validador por IA permanece desabilitado.
- Estado (JSON com escrita atomica): memoria compartilhada entre os agentes.
"""

from __future__ import annotations

__version__ = "0.2.0"

__all__ = [
    "contratos",
    "estado",
    "fila",
    "gerador",
    "llm",
    "orquestrador",
    "relatorio",
    "simulado",
    "validador",
]
