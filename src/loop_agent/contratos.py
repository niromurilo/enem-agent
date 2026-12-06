"""Contratos de dados (Pydantic) para o loop de agentes.

Contratos sao o "contrato" entre os agentes: se o JSON nao bate, e rejeitado.
Inspirado no padrao Orchestrator-Workers da Anthropic.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class Tarefa(BaseModel):
    """Uma unidade de trabalho no loop de agentes."""

    id: str
    titulo: str
    descricao: str
    criterio_aceite: list[str] = Field(default_factory=list)
    status: Literal["todo", "doing", "review", "done", "blocked"] = "todo"
    responsavel: Literal["opencode", "hermes", "humano"] = "opencode"
    idas_e_vindas: int = 0
    branch: str | None = None
    topico: str | None = None
    meta_aprovadas: int = 1


class Parecer(BaseModel):
    """Avaliacao do validador sobre uma questao gerada."""

    aprovado: bool
    problemas: list[str] = Field(default_factory=list)
    justificativa: str


class Resultado(BaseModel):
    """Resultado de execucao de uma tarefa ou ciclo."""

    tarefa_id: str
    sucesso: bool
    mensagem: str
    status: Literal["concluido", "incompleto", "bloqueado", "interrompido"] = (
        "incompleto"
    )
    artifacts: list[str] = Field(default_factory=list)
    questoes_aprovadas: list[dict] = Field(default_factory=list)


class QuestaoGerada(BaseModel):
    """Estrutura de uma questao gerada pelo loop."""

    id_questao: str
    topico: str
    area: str
    assunto: str
    enunciado: str
    alternativa_a: str
    alternativa_b: str
    alternativa_c: str
    alternativa_d: str
    alternativa_e: str
    gabarito: Literal["A", "B", "C", "D", "E"]
    explicacao: str
    habilidade: str | None = None
    nivel: str = "nao_classificado"
    origem: Literal["inep", "gerada"] = "gerada"
    verificada: Literal["nao", "sim"] = "nao"
    status: Literal[
        "rascunho",
        "validada_auto",
        "aprovada_auto",
        "aprovada_humana",
        "rejeitada",
    ] = "rascunho"
