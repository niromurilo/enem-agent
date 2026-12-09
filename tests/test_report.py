"""Testes das agregacoes do relatorio de desempenho."""

from __future__ import annotations

from src.report import Report

QUESTOES = {
    "q1": {"area": "Matematica", "nivel": "facil", "habilidade": "H1"},
    "q2": {"area": "Matematica", "nivel": "dificil", "habilidade": "H2"},
    "q3": {"area": "Humanas", "nivel": "facil", "habilidade": "H3"},
}

RESPOSTAS = [
    {"id_questao": "q1", "acertou": True, "tipo_erro": None},
    {"id_questao": "q2", "acertou": False, "tipo_erro": "calculo"},
    {"id_questao": "q3", "acertou": False, "tipo_erro": "interpretacao"},
]


def test_acertos_por_area() -> None:
    resultado = Report.acertos_por_area(RESPOSTAS, QUESTOES)
    assert resultado["Matematica"] == {"acertos": 1, "total": 2}
    assert resultado["Humanas"] == {"acertos": 0, "total": 1}


def test_acertos_por_nivel() -> None:
    resultado = Report.acertos_por_nivel(RESPOSTAS, QUESTOES)
    assert resultado["facil"] == {"acertos": 1, "total": 2}
    assert resultado["dificil"] == {"acertos": 0, "total": 1}


def test_tempo_medio_tolera_valores_invalidos() -> None:
    respostas = [
        {
            "id_questao": "q1",
            "acertou": True,
            "tipo_erro": None,
            "tempo_s": "invalido",
        },
        {
            "id_questao": "q2",
            "acertou": False,
            "tipo_erro": "calculo",
            "tempo_s": 10.0,
        },
        {"id_questao": "q3", "acertou": True, "tipo_erro": None},
    ]

    assert Report(respostas).tempo_medio() == 5.0


def test_acertos_por_habilidade() -> None:
    resultado = Report.acertos_por_habilidade(RESPOSTAS, QUESTOES)
    assert resultado["H1"] == {"acertos": 1, "total": 1}
    assert resultado["H2"] == {"acertos": 0, "total": 1}


def test_acertos_por_habilidade_separa_areas() -> None:
    questoes = {
        "q1": {"area": "Humanas", "habilidade": "1"},
        "q2": {"area": "Natureza", "habilidade": "1"},
    }
    respostas = [
        {"id_questao": "q1", "acertou": True, "tipo_erro": None},
        {"id_questao": "q2", "acertou": False, "tipo_erro": "conhecimento"},
    ]
    resultado = Report.acertos_por_habilidade_area(respostas, questoes)
    assert resultado[("Humanas", "1")] == {"acertos": 1, "total": 1}
    assert resultado[("Natureza", "1")] == {"acertos": 0, "total": 1}


def test_tipos_erro_frequentes() -> None:
    resultado = Report(RESPOSTAS).tipos_erro_frequentes()
    assert resultado == {"calculo": 1, "interpretacao": 1}


def test_sugerir_revisao_inclui_tipo_de_erro() -> None:
    sugestoes = Report.sugerir_revisao(RESPOSTAS, QUESTOES)
    assert any("Tipo de erro mais frequente" in sugestao for sugestao in sugestoes)


def test_sugerir_revisao_usa_rotulo_de_area_e_plural_correto() -> None:
    sugestoes = Report.sugerir_revisao(RESPOSTAS, QUESTOES)
    assert any("Revisar Matemática" in sugestao for sugestao in sugestoes)
    assert any("1 ocorrência)" in sugestao for sugestao in sugestoes)

    respostas = [
        *RESPOSTAS,
        {"id_questao": "q2", "acertou": False, "tipo_erro": "calculo"},
    ]
    sugestoes = Report.sugerir_revisao(respostas, QUESTOES)
    assert any("2 ocorrências)" in sugestao for sugestao in sugestoes)


def test_sugerir_revisao_tolera_nivel_none() -> None:
    questoes = {
        "q1": {"area": "Matematica", "nivel": None, "habilidade": "H1"},
        "q2": {"area": "Matematica", "nivel": "facil", "habilidade": "H2"},
    }
    respostas = [
        {"id_questao": "q1", "acertou": False, "tipo_erro": "conteudo"},
        {"id_questao": "q2", "acertou": False, "tipo_erro": "conteudo"},
    ]

    sugestoes = Report.sugerir_revisao(respostas, questoes)

    assert any("Revisar nível Fácil" in sugestao for sugestao in sugestoes)
