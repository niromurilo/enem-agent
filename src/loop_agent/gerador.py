"""Gerador de questoes usando IA (Ollama/Groq) dentro do loop de agentes.

Inspirado no padrao Orchestrator-Workers da Anthropic: o orquestrador decide o
topico, o gerador executa a criacao da questao.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from src.loop_agent.contratos import QuestaoGerada
from src.loop_agent.llm import chamar_llm_json
from src.loop_agent.estado import hash_questao, salvar_estado, ler_estado

SISTEMA_GERADOR = (
    "Voce e um professor de cursinho do ENEM. Crie UMA questao de multipla "
    "escolha, em portugues do Brasil, com texto-base curto, enunciado, 5 "
    "alternativas plausiveis (só uma correta), o gabarito, a habilidade e a "
    "explicacao. Responda APENAS com um objeto JSON valido, sem texto "
    "adicional, sem tags think, sem blocos de codigo."
)


class _QuestaoSaida(BaseModel):
    """Schema intermediario para forcar o modelo a devolver JSON valido."""
    enunciado: str
    alternativa_a: str
    alternativa_b: str
    alternativa_c: str
    alternativa_d: str
    alternativa_e: str
    gabarito: str
    explicacao: str
    assunto: str


def gerar_questao_loop(
    topico: str,
    area: str,
    assunto: str,
    chamar_llm_json_fn,
    estado: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Gera uma questao dentro do loop de agentes.

    Retorna um dicionario pronto para ser inserido no banco de questoes
    geradas, com campos padronizados (id_questao, origem, verificada, status).
    """
    if estado is None:
        estado = ler_estado()

    usuario = (
        f"Topico: {topico}\n"
        f"Area: {area}\n"
        f"Assunto: {assunto}\n"
        "Gere uma questao completa seguindo o schema pedido."
    )

    objeto, erro = chamar_llm_json_fn(
        sistema=SISTEMA_GERADOR,
        usuario=usuario,
        modelo_classe=_QuestaoSaida,
        think=False,
        num_predict=900,
        temperatura=0.2,
        tentativas=2,
    )

    if objeto is None:
        return {
            "sucesso": False,
            "erro": erro or "falha desconhecida ao gerar",
            "questao": None,
        }

    # Monta a questao padronizada
    alternativas = [
        objeto.alternativa_a,
        objeto.alternativa_b,
        objeto.alternativa_c,
        objeto.alternativa_d,
        objeto.alternativa_e,
    ]
    h = hash_questao(objeto.enunciado, alternativas)

    questao = {
        "id_questao": "gerada-" + hash_questao(objeto.enunciado, alternativas)[:12],
        "ano": 2027,
        "caderno": None,
        "numero": None,
        "area": area,
        "area_inep": {
            "Matematica": "MT",
            "Linguagens": "LC",
            "Natureza": "CN",
            "Humanas": "CH",
        }.get(area),
        "assunto": assunto or objeto.assunto,
        "dificuldade": "nao_classificado",
        "comando_questao": "Escolha a alternativa correta.",
        "habilidade": None,
        "nivel": "nao_classificado",
        "parametro_b": None,
        "fonte": "gerada",
        "enunciado": objeto.enunciado,
        "alternativa_a": objeto.alternativa_a,
        "alternativa_b": objeto.alternativa_b,
        "alternativa_c": objeto.alternativa_c,
        "alternativa_d": objeto.alternativa_d,
        "alternativa_e": objeto.alternativa_e,
        "gabarito": str(objeto.gabarito).strip().upper(),
        "explicacao": objeto.explicacao,
        "tem_imagem": False,
        "imagens": [],
        "origem": "gerada",
        "verificada": "nao",
        "status": "rascunho",
        "_hash": h,
    }

    # Verifica duplicata antes de retornar
    if h in estado.get("hashes_vistos", []):
        return {
            "sucesso": False,
            "erro": "questao duplicada detectada",
            "questao": questao,
        }

    return {
        "sucesso": True,
        "erro": None,
        "questao": questao,
        "_hash": h,
    }


def aprovar_questao(id_questao: str) -> dict[str, Any] | None:
    """Marca uma questao gerada como aprovada pelo humano.

    Atualiza o estado local para que a questao entre no simulado.
    """
    estado = ler_estado()
    for q in estado.get("questoes_aprovadas", []):
        if q.get("id_questao") == id_questao:
            q["status"] = "aprovada_humana"
            q["verificada"] = "sim"
            salvar_estado(estado)
            return q
    return None


def rejeitar_questao(id_questao: str) -> dict[str, Any] | None:
    """Marca uma questao como rejeitada."""
    estado = ler_estado()
    for q in estado.get("questoes_aprovadas", []):
        if q.get("id_questao") == id_questao:
            q["status"] = "rejeitada"
            salvar_estado(estado)
            return q
    return None
