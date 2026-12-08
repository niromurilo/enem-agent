"""Testes do parsing de texto estruturado feito por gerar_questao_loop."""

from __future__ import annotations

import src.loop_agent.gerador as gerador
from src.loop_agent.contratos import QuestaoGerada

RESPOSTA_QWEN = r"""ENUNCIADO: A função quadrática $ f(x) = -2x^2 + 8x - 3 $ representa o lucro de uma empresa. Qual é o valor máximo do lucro?

A) 5
B) 7
C) 9
D) 11
E) 13

GABARITO: A
EXPLICACAO: O vértice está em $ x = -\frac{b}{2a} $. Substituindo, f(2) = 5.
ASSUNTO: Equacoes do segundo grau"""


def test_parse_texto_do_qwen_com_latex(monkeypatch):
    """Chaves de LaTeX na explicacao nao podem quebrar o parsing do enunciado."""
    monkeypatch.setattr(
        gerador, "chamar_llm_texto", lambda **_: (RESPOSTA_QWEN, None)
    )

    resultado = gerador.gerar_questao_loop(
        "funcoes do 2o grau",
        "Matematica",
        "Equacoes do segundo grau",
        None,
        estado={},
    )

    assert resultado["sucesso"] is True
    questao = resultado["questao"]
    assert "lucro" in questao["enunciado"]
    assert questao["alternativa_a"] == "5"
    assert questao["alternativa_e"] == "13"
    assert questao["gabarito"] == "A"
    assert r"\frac{b}{2a}" in questao["explicacao"]


def test_parse_markdown_com_negrito_e_alternativas_entre_parenteses(monkeypatch):
    """Modelos costumam devolver **ENUNCIADO:** e **A)**; o parser deve aceitar."""
    resposta = """**ENUNCIADO:** Considere o conjunto {2, 3}. Qual é a soma?
**A)** 4
**B)** 5
**C)** 6
**D)** 7
**E)** 8
**GABARITO:** (B)
**EXPLICACAO:** 2 + 3 = 5.
**ASSUNTO:** Aritmetica"""
    monkeypatch.setattr(
        gerador, "chamar_llm_texto", lambda **_: (resposta, None)
    )

    resultado = gerador.gerar_questao_loop(
        "conjuntos", "Matematica", "Aritmetica", None, estado={}
    )

    assert resultado["sucesso"] is True
    questao = resultado["questao"]
    assert questao["enunciado"] == "Considere o conjunto {2, 3}. Qual é a soma?"
    assert questao["alternativa_b"] == "5"
    assert questao["gabarito"] == "B"
    assert questao["explicacao"] == "2 + 3 = 5."


def test_gerador_usa_funcao_de_texto_injetada(monkeypatch):
    """A funcao injetada precisa ser a chamada, e nao o cliente real."""
    chamadas: list[str] = []

    def texto_falso(**_kwargs):
        chamadas.append("injetada")
        return RESPOSTA_QWEN, None

    def texto_real(**_kwargs):
        raise AssertionError("o gerador nao deveria chamar chamar_llm_texto")

    monkeypatch.setattr(gerador, "chamar_llm_texto", texto_real)

    resultado = gerador.gerar_questao_loop(
        "funcoes do 2o grau",
        "Matematica",
        "Equacoes do segundo grau",
        texto_falso,
        estado={},
    )

    assert chamadas == ["injetada"]
    assert resultado["sucesso"] is True


def test_gerador_valida_saida_com_o_contrato(monkeypatch):
    """O contrato QuestaoGerada e aplicado de verdade ao resultado."""
    validados: list[dict] = []

    class ContratoEspiao:
        @staticmethod
        def model_validate(dados):
            validados.append(dados)
            return QuestaoGerada.model_validate(dados)

    monkeypatch.setattr(gerador, "QuestaoGerada", ContratoEspiao)
    monkeypatch.setattr(
        gerador, "chamar_llm_texto", lambda **_: (RESPOSTA_QWEN, None)
    )

    resultado = gerador.gerar_questao_loop(
        "funcoes do 2o grau",
        "Matematica",
        "Equacoes do segundo grau",
        estado={},
    )

    assert resultado["sucesso"] is True
    assert len(validados) == 1
    assert validados[0]["topico"] == "funcoes do 2o grau"
