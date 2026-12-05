"""Loop de agentes para o enem-agent — inspirado na arquitetura da Anthropic.

Camadas:
- Orquestrador (código Python): decide a ordem, aplica limites, registra eventos.
- Gerador (IA via Ollama/Groq): cria questoes em JSON.
- Validador (regras em codigo puro + IA avaliadora): valida formato e raciocínio.
- Estado (JSON com escrita atomica): memoria compartilhada entre os agentes.
"""

from __future__ import annotations

__version__ = "0.1.0"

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
