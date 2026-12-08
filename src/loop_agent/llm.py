"""Chamada de IA com JSON schema, fallback entre provedores e conserto de resposta.

Envolve o LLMClient existente (src/llm_client.py) para fornecer uma interface
simples e padronizada para os agentes do loop. Em ``auto``, a chamada percorre
Groq, OpenRouter e Ollama; um provedor explicito restringe a tentativa.
"""

from __future__ import annotations

import contextlib
import re
import time
from typing import Any, TypeVar

from pydantic import BaseModel

from src.llm_client import LLMClient
from src.texto import redigir_segredos, sanitizar_para_terminal

Modelo = TypeVar("Modelo", bound=BaseModel)

# Exemplos de JSON valido para few-shot prompting
FEW_SHOT_EXEMPLO = """Exemplo de resposta valida:
{
  "enunciado": "Quanto e 2 + 2?",
  "alternativa_a": "3",
  "alternativa_b": "4",
  "alternativa_c": "5",
  "alternativa_d": "6",
  "alternativa_e": "7",
  "gabarito": "B",
  "explicacao": "2 + 2 = 4.",
  "assunto": "Aritmetica"
}"""


def chamar_llm_json(
    sistema: str,
    usuario: str,
    modelo_classe: type[Modelo],
    think: bool | None = None,
    num_predict: int = 1500,
    temperatura: float = 0.1,
    tentativas: int = 3,
    provider: str | None = None,
    modelo_alternativo: str | None = None,
    modelo: str | None = None,
) -> tuple[Modelo | None, str | None]:
    """Chama o modelo e tenta extrair um objeto Pydantic valido.

    Retorna (objeto_validado, None) em caso de sucesso, ou
    (None, mensagem_de_erro) em caso de falha apos todas as tentativas.

    ``think=None`` respeita ``LLM_THINK``; passe True/False para forcar.
    ``modelo`` sobrescreve o modelo do provedor (util para testar um modelo
    especifico do Ollama).

    O conserto funciona assim:
    1. Remove tags <think> e blocos de codigo ```json...```
    2. Extrai o JSON entre o primeiro { e o ultimo }
    3. Valida com Pydantic
    4. Se falhar, adiciona aviso ao prompt e tenta novamente
    """
    cliente = LLMClient(modelo=modelo, provider=provider)
    if think is not None:
        cliente.think = think
    aviso = ""
    erro_ultimo: str | None = None
    schema = modelo_classe.model_json_schema()

    # Adiciona few-shot ao sistema se nao estiver presente
    sistema_com_exemplo = sistema
    if "Exemplo de resposta valida" not in sistema:
        sistema_com_exemplo = sistema + "\n\n" + FEW_SHOT_EXEMPLO

    for tentativa in range(1, tentativas + 1):
        try:
            resposta_bruta, _ = cliente.chamar_mensagens(
                [
                    {"role": "system", "content": sistema_com_exemplo},
                    {"role": "user", "content": usuario + aviso},
                ],
                timeout=cliente.timeout,
                schema=schema,
                temperature=temperatura,
                num_predict=num_predict,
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
                "Devolva SOMENTE o objeto JSON pedido, sem texto adicional. "
                "Use apenas as chaves solicitadas no schema.)"
            )

    # Se esgotou tentativas e houver modelo alternativo, tenta ele
    if modelo_alternativo:
        with contextlib.suppress(Exception):
            cliente_alt = LLMClient(modelo=modelo_alternativo, provider=provider)
            if think is not None:
                cliente_alt.think = think
            for tentativa_alt in range(1, tentativas + 1):
                try:
                    resposta_bruta, _ = cliente_alt.chamar_mensagens(
                        [
                            {"role": "system", "content": sistema_com_exemplo},
                            {"role": "user", "content": usuario + aviso},
                        ],
                        timeout=cliente_alt.timeout,
                        schema=schema,
                        temperature=temperatura,
                        num_predict=num_predict,
                    )
                except Exception as exc:
                    erro_ultimo = (
                        f"alternativo tentativa {tentativa_alt}: "
                        f"{redigir_segredos(str(exc))}"
                    )
                    continue

                texto_limpo = _limpar_resposta(resposta_bruta)
                try:
                    objeto = modelo_classe.model_validate_json(texto_limpo)
                    return objeto, None
                except Exception as exc:
                    erro_ultimo = (
                        f"alternativo tentativa {tentativa_alt}: "
                        f"validacao falhou ({exc})"
                    )

    return None, erro_ultimo or "falha desconhecida"


def _limpar_resposta(texto: str, *, extrair_json: bool = True) -> str:
    """Remove blocos think e marcadores de codigo da resposta.

    Quando ``extrair_json`` e True, tambem recorta do primeiro ``{`` ao
    ultimo ``}`` (necessario para validar o schema Pydantic). No modo texto
    o conteudo e preservado inteiro: um enunciado pode conter chaves, como
    em ``{2, 3}``, e nao pode ser confundido com JSON.
    """
    if not texto:
        return ""

    # Extrair conteudo dentro de blocos ```json ... ``` (apenas modo JSON)
    if extrair_json:
        match = re.search(r"```json\s*(.*?)\s*```", texto, flags=re.DOTALL)
        if match:
            texto = match.group(1)

    # Remover tags <think>...</think>, inclusive variantes com atributos
    texto = re.sub(
        r"<think\b[^>]*>.*?</think\s*>",
        "",
        texto,
        flags=re.DOTALL | re.IGNORECASE,
    )
    texto = re.sub(r"</?think\b[^>]*>", "", texto, flags=re.IGNORECASE)

    # Remover blocos de codigo genericos
    texto = re.sub(r"```.*?```", "", texto, flags=re.DOTALL)
    texto = re.sub(r"```json\s*", "", texto)
    texto = re.sub(r"```", "", texto)

    texto = texto.strip()

    if not extrair_json:
        return texto

    # Extrai entre o primeiro { e o ultimo }
    inicio = texto.find("{")
    fim = texto.rfind("}")
    if inicio != -1 and fim != -1 and fim > inicio:
        texto = texto[inicio : fim + 1]

    return texto


def chamar_llm_texto(
    sistema: str,
    usuario: str,
    think: bool | None = None,
    num_predict: int = 1500,
    temperatura: float = 0.1,
    tentativas: int = 3,
    provider: str | None = None,
    modelo_alternativo: str | None = None,
    modelo: str | None = None,
) -> tuple[str | None, str | None]:
    """Chama o modelo e retorna o texto bruto, sem schema Pydantic.

    Usado quando o modelo gera texto estruturado (formato ENUNCIADO/A/B/...)
    ou uma recomendacao livre; nao exige que a resposta seja JSON.

    ``think=None`` respeita ``LLM_THINK``; passe True/False para forcar.
    """
    cliente = LLMClient(modelo=modelo, provider=provider)
    if think is not None:
        cliente.think = think
    aviso = ""
    erro_ultimo: str | None = None

    for tentativa in range(1, tentativas + 1):
        try:
            resposta_bruta, _ = cliente.chamar_mensagens(
                [
                    {"role": "system", "content": sistema},
                    {"role": "user", "content": usuario + aviso},
                ],
                timeout=cliente.timeout,
                schema=None,
                temperature=temperatura,
                num_predict=num_predict,
            )
        except Exception as exc:
            erro_ultimo = f"tentativa {tentativa}: {redigir_segredos(str(exc))}"
            continue

        texto_limpo = _limpar_resposta(resposta_bruta, extrair_json=False)

        if texto_limpo.strip():
            return texto_limpo, None

        erro_ultimo = f"tentativa {tentativa}: resposta vazia"

    if modelo_alternativo:
        with contextlib.suppress(Exception):
            cliente_alt = LLMClient(modelo=modelo_alternativo, provider=provider)
            if think is not None:
                cliente_alt.think = think
            for tentativa_alt in range(1, tentativas + 1):
                try:
                    resposta_bruta, _ = cliente_alt.chamar_mensagens(
                        [
                            {"role": "system", "content": sistema},
                            {"role": "user", "content": usuario + aviso},
                        ],
                        timeout=cliente_alt.timeout,
                        schema=None,
                        temperature=temperatura,
                        num_predict=num_predict,
                    )
                except Exception as exc:
                    erro_ultimo = (
                        f"alternativo tentativa {tentativa_alt}: "
                        f"{redigir_segredos(str(exc))}"
                    )
                    continue

                texto_limpo = _limpar_resposta(resposta_bruta, extrair_json=False)
                if texto_limpo.strip():
                    return texto_limpo, None

    return None, erro_ultimo or "falha desconhecida"


def resumo_erro(erro: str | None) -> str:
    """Devolve uma versao segura do erro para exibicao no terminal/logs."""
    if not erro:
        return ""
    return sanitizar_para_terminal(redigir_segredos(erro))


def testar_modelo_disponivel(modelo: str = "qwen3:8b") -> dict[str, Any]:
    """Testa se um modelo esta disponivel no Ollama e responde JSON valido.

    Retorna dicionario com:
    - disponivel: bool
    - json_valido: bool
    - tempo_s: float
    - erro: str | None
    """
    class TesteModelo(BaseModel):
        resposta: str

    inicio = time.time()

    try:
        objeto, erro = chamar_llm_json(
            sistema=(
                "Voce e um assistente. Responda apenas com JSON valido contendo "
                "a chave 'resposta' com o valor 'ok'."
            ),
            usuario="Diga ok em JSON.",
            modelo_classe=TesteModelo,
            think=False,
            num_predict=200,
            temperatura=0.1,
            tentativas=2,
            provider="ollama",
            modelo=modelo,
        )
        tempo = round(time.time() - inicio, 2)
        return {
            "disponivel": objeto is not None,
            "json_valido": objeto is not None,
            "tempo_s": tempo,
            "erro": erro,
            "modelo": modelo,
        }
    except Exception as exc:
        return {
            "disponivel": False,
            "json_valido": False,
            "tempo_s": round(time.time() - inicio, 2),
            "erro": str(exc),
            "modelo": modelo,
        }
