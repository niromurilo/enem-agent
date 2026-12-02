"""Formato e validacao de questoes do enem-agent.

Este modulo define a estrutura de dados de uma questao de multipla escolha
e funcoes para validar e converter entre objetos e dicionarios.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

AreaConhecimento = Literal["Matematica", "Linguagens", "Natureza", "Humanas"]
OrigemQuestao = Literal["gerada", "oficial"]
StatusVerificacao = Literal["sim", "nao"]
LetraAlternativa = Literal["A", "B", "C", "D", "E"]
CorCaderno = Literal[
    "amarelo",
    "azul",
    "branco",
    "cinza",
    "rosa",
    "verde",
    "amarelo-claro",
    "azul-claro",
]
FonteQuestao = Literal["enem_dev", "manual", "gerada"]


@dataclass(frozen=True)
class Questao:
    """Representa uma questao de multipla escolha do ENEM."""

    id_questao: str
    ano: int
    caderno: CorCaderno | None
    numero: int | None
    area: AreaConhecimento
    assunto: str
    dificuldade: str
    habilidade: str | None
    nivel: str | None
    parametro_b: float | None
    fonte: FonteQuestao
    enunciado: str
    alternativa_a: str
    alternativa_b: str
    alternativa_c: str
    alternativa_d: str
    alternativa_e: str
    gabarito: LetraAlternativa
    explicacao: str
    tem_imagem: bool
    imagens: list[str]
    origem: OrigemQuestao
    verificada: StatusVerificacao

    def alternativas(self) -> dict[str, str]:
        """Retorna todas as alternativas em um dicionario."""
        return {
            "A": self.alternativa_a,
            "B": self.alternativa_b,
            "C": self.alternativa_c,
            "D": self.alternativa_d,
            "E": self.alternativa_e,
        }

    def gabarito_letra(self) -> str:
        """Retorna a letra do gabarito em maiusculo."""
        return self.gabarito.upper()


def validar_questao(questao: Questao) -> list[str]:
    """Valida uma questao e retorna lista de erros, se houver.

    Retorna lista vazia se a questao estiver valida.
    """
    erros: list[str] = []

    if not questao.id_questao.strip():
        erros.append("id_questao nao pode estar vazio")

    if questao.area not in ("Matematica", "Linguagens", "Natureza", "Humanas"):
        erros.append(f"area invalida: {questao.area}")

    if not questao.assunto.strip():
        erros.append("assunto nao pode estar vazio")

    if not questao.enunciado.strip():
        erros.append("enunciado nao pode estar vazio")

    alternativas = questao.alternativas()
    for letra, texto in alternativas.items():
        if not texto.strip():
            erros.append(f"alternativa {letra} nao pode estar vazia")

    if questao.gabarito_letra() not in ("A", "B", "C", "D", "E"):
        erros.append(f"gabarito invalido: {questao.gabarito}")

    if not questao.explicacao.strip():
        erros.append("explicacao nao pode estar vazia")

    if questao.origem not in ("gerada", "oficial"):
        erros.append(f"origem invalida: {questao.origem}")

    if questao.verificada not in ("sim", "nao"):
        erros.append(f"verificada invalida: {questao.verificada}")

    if questao.fonte not in ("enem_dev", "manual", "gerada"):
        erros.append(f"fonte invalida: {questao.fonte}")

    if questao.ano < 2000 or questao.ano > 2100:
        erros.append(f"ano invalido: {questao.ano}")

    if questao.caderno is not None and questao.caderno not in (
        "amarelo", "azul", "branco", "cinza", "rosa", "verde",
        "amarelo-claro", "azul-claro",
    ):
        erros.append(f"caderno invalido: {questao.caderno}")

    if questao.tem_imagem and not questao.imagens:
        erros.append("tem_imagem verdadeiro mas imagens esta vazia")

    if not isinstance(questao.imagens, list):
        erros.append("imagens deve ser uma lista")

    return erros


def questao_para_dicionario(questao: Questao) -> dict:
    """Converte uma Questao em dicionario para serializacao JSON."""
    return {
        "id_questao": questao.id_questao,
        "ano": questao.ano,
        "caderno": questao.caderno,
        "numero": questao.numero,
        "area": questao.area,
        "assunto": questao.assunto,
        "dificuldade": questao.dificuldade,
        "habilidade": questao.habilidade,
        "nivel": questao.nivel,
        "parametro_b": questao.parametro_b,
        "fonte": questao.fonte,
        "enunciado": questao.enunciado,
        "alternativa_a": questao.alternativa_a,
        "alternativa_b": questao.alternativa_b,
        "alternativa_c": questao.alternativa_c,
        "alternativa_d": questao.alternativa_d,
        "alternativa_e": questao.alternativa_e,
        "gabarito": questao.gabarito,
        "explicacao": questao.explicacao,
        "tem_imagem": questao.tem_imagem,
        "imagens": questao.imagens,
        "origem": questao.origem,
        "verificada": questao.verificada,
    }


def dicionario_para_questao(dados: dict) -> Questao:
    """Converte um dicionario em objeto Questao."""
    return Questao(
        id_questao=dados["id_questao"],
        ano=dados["ano"],
        caderno=dados.get("caderno"),
        numero=dados.get("numero"),
        area=dados["area"],
        assunto=dados["assunto"],
        dificuldade=dados["dificuldade"],
        habilidade=dados.get("habilidade"),
        nivel=dados.get("nivel"),
        parametro_b=dados.get("parametro_b"),
        fonte=dados["fonte"],
        enunciado=dados["enunciado"],
        alternativa_a=dados["alternativa_a"],
        alternativa_b=dados["alternativa_b"],
        alternativa_c=dados["alternativa_c"],
        alternativa_d=dados["alternativa_d"],
        alternativa_e=dados["alternativa_e"],
        gabarito=dados["gabarito"],
        explicacao=dados["explicacao"],
        tem_imagem=dados.get("tem_imagem", False),
        imagens=dados.get("imagens", []),
        origem=dados["origem"],
        verificada=dados["verificada"],
    )
