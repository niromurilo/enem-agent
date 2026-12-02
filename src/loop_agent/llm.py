"""Chamada ao modelo local (Ollama) com JSON schema e conserto de resposta.

Envolve o LLMClient existente (src/llm_client.py) para fornecer uma interface
simples e padronizada para os agentes do loop.
"""

from __future__ import annotations

import json
import re
from typing import Any, TypeVar

from pydantic import BaseModel

from src.llm_client import LLMClient
from src.texto import redigir_segredos, sanitizar_para_terminal

Modelo = TypeVar("Modelo", bound=BaseModel)


def chamar_llm_json(
    sistema: str,
    usuario: str,
    modelo_classe: type[Modelo],
    think: bool = False,
    num_predict: int = 900,
    temperatura: float = 0.2,
    tentativas: int = 2,
    provider: str | None = None,
) -> tuple[Modelo | None, str | None]:
    """Chama o modelo e tenta extrair um objeto Pydantic valido.

    Retorna (objeto_validado, None) em caso de sucesso, ou
    (None, mensagem_de_erro) em caso de falha apos todas as tentativas.

    O conserto funciona assim:
    1. Remove tags <think> e blocos de codigo ```json...```
    2. Extrai o JSON entre o primeiro { e o ultimo }
    3. Valida com Pydantic
    4. Se falhar, adiciona aviso ao prompt e tenta novamente
    """
    cliente = LLMClient(provider=provider)
    aviso = ""
    erro_ultimo: str | None = None

    for tentativa in range(1, tentativas + 1):
        try:
            # Usa a API nativa do Ollama com format=schema quando possivel
            schema = modelo_classe.model_json_schema()
            resposta_bruta = cliente._chamar_provider(
                cliente.provider_efetivo,
                [
                    {"role": "system", "content": sistema},
                    {"role": "user", "content": usuario + aviso},
                ],
                timeout=cliente.timeout,
                schema=schema,
            )
        except Exception as exc:
            erro_ultimo = f"tentativa {tentativa}: {redigir_segredos(str(exc))}"
            continue

        # Limpa a resposta: remove think, blocos de codigo, extrai JSON
        texto_limpo = _limpar_resposta(resposta_bruta)

        try:
            objeto = modelo_classe.model_validate_json(texto_limpo)
            return objeto, None
        except Exception as exc:
            erro_ultimo = f"tentativa {tentativa}: validacao falhou ({exc})"
            aviso = (
                "\n\n(A resposta anterior nao seguiu o formato JSON valido. "
                "Devolva SOMENTE o objeto JSON pedido, sem texto adicional.)"
            )

    return None, erro_ultimo or "falha desconhecida"


def _limpar_resposta(texto: str) -> str:
    """Remove blocos think, marcadores de codigo e extrai o JSON."""
    if not texto:
        return ""

    # Extrair conteudo dentro de blocos ```json ... ```
    match = re.search(r"```json\s*(.*?)\s*```", texto, flags=re.DOTALL)
    if match:
        texto = match.group(1)

    # Remover tags <think>...</think>
    texto = re.sub(r"<think>.*?</think>", "", texto, flags=re.DOTALL | re.IGNORECASE)

    # Remover blocos de codigo genericos
    texto = re.sub(r"```.*?```", "", texto, flags=re.DOTALL)
    texto = re.sub(r"```json\s*", "", texto)
    texto = re.sub(r"```", "", texto)

    texto = texto.strip()

    # Extrai entre o primeiro { e o ultimo }
    inicio = texto.find("{")
    fim = texto.rfind("}")
    if inicio != -1 and fim != -1 and fim > inicio:
        texto = texto[inicio : fim + 1]

    return texto


def resumo_erro(erro: str | None) -> str:
    """Devolve uma versao segura do erro para exibicao no terminal/logs."""
    if not erro:
        return ""
    return sanitizar_para_terminal(redigir_segredos(erro))
