"""Testes do banco de questões navegável."""

from __future__ import annotations

import json

import pytest

import src.quiz as quiz_mod
from src.web import create_app

QUESTOES = [
    {
        "id_questao": "q1",
        "ano": 2023,
        "numero": 1,
        "area": "Matematica",
        "assunto": "Porcentagem",
        "nivel": "facil",
        "habilidade": "1",
        "enunciado": "Quanto é 10% de 200?",
        "alternativa_a": "10",
        "alternativa_b": "20",
        "alternativa_c": "30",
        "alternativa_d": "40",
        "alternativa_e": "50",
        "gabarito": "B",
        "explicacao": "10% de 200 é 20.",
        "tem_imagem": False,
        "imagens": [],
    },
    {
        "id_questao": "q2",
        "ano": 2023,
        "numero": 2,
        "area": "Matematica",
        "assunto": "Geometria",
        "nivel": "medio",
        "habilidade": "2",
        "enunciado": "Qual é a área de um quadrado de lado 3?",
        "alternativa_a": "6",
        "alternativa_b": "9",
        "alternativa_c": "12",
        "alternativa_d": "15",
        "alternativa_e": "18",
        "gabarito": "B",
        "explicacao": "",
        "tem_imagem": False,
        "imagens": [],
    },
    {
        "id_questao": "q3",
        "ano": 2022,
        "numero": 3,
        "area": "Linguagens",
        "assunto": "Interpretação",
        "nivel": "dificil",
        "habilidade": "3",
        "enunciado": "O texto fala sobre a água e a seca no sertão.",
        "alternativa_a": "A água é o tema central.",
        "alternativa_b": "O texto fala de quilômetro e velocidade.",
        "alternativa_c": "O texto é sobre esportes.",
        "alternativa_d": "O texto é sobre música.",
        "alternativa_e": "O texto é sobre cinema.",
        "gabarito": "A",
        "explicacao": "A alternativa A retoma o tema do texto.",
        "tem_imagem": False,
        "imagens": [],
    },
    {
        "id_questao": "q4",
        "ano": 2022,
        "numero": 4,
        "area": "Humanas",
        "assunto": "História",
        "nivel": "nao_classificado",
        "habilidade": "",
        "enunciado": "Questão com <script>alert(1)</script> no enunciado.",
        "alternativa_a": "Primeira",
        "alternativa_b": "Segunda",
        "alternativa_c": "Terceira",
        "alternativa_d": "Quarta",
        "alternativa_e": "Quinta",
        "gabarito": "C",
        "explicacao": "",
        "tem_imagem": False,
        "imagens": [],
    },
    {
        "id_questao": "q5",
        "ano": 2021,
        "numero": 5,
        "area": "Natureza",
        "assunto": "Física",
        "nivel": "facil",
        "habilidade": "5",
        "enunciado": "Questão com figura sobre velocidade média.",
        "alternativa_a": "1 m/s",
        "alternativa_b": "2 m/s",
        "alternativa_c": "3 m/s",
        "alternativa_d": "4 m/s",
        "alternativa_e": "5 m/s",
        "gabarito": "D",
        "explicacao": "Basta dividir a distância pelo tempo.",
        "tem_imagem": True,
        "imagens": [],
    },
]


@pytest.fixture
def app(tmp_path, monkeypatch):
    processed = tmp_path / "processed"
    processed.mkdir()
    (processed / "questoes_2023.json").write_text(
        json.dumps(QUESTOES[:2], ensure_ascii=False),
        encoding="utf-8",
    )
    (processed / "questoes_2022.json").write_text(
        json.dumps(QUESTOES[2:4], ensure_ascii=False),
        encoding="utf-8",
    )
    (processed / "questoes_2021.json").write_text(
        json.dumps(QUESTOES[4:], ensure_ascii=False),
        encoding="utf-8",
    )
    user = tmp_path / "user"
    user.mkdir()

    monkeypatch.setattr(quiz_mod, "PROCESSED_DIR", processed)
    monkeypatch.setattr(quiz_mod, "USER_DIR", user)
    monkeypatch.setattr(quiz_mod, "QUESTOES_GERADAS_FILE", user / "questoes_geradas.json")

    return create_app({"TESTING": True, "SECRET_KEY": "teste"})


@pytest.fixture
def cliente(app):
    return app.test_client()


def test_busca_por_enunciado_ignora_acentos(cliente):
    resposta = cliente.get("/banco?q=agua")
    texto = resposta.get_data(as_text=True)
    assert resposta.status_code == 200
    assert "q3" in texto
    assert "q1" not in texto


def test_busca_por_alternativa(cliente):
    resposta = cliente.get("/banco?q=quilometro")
    texto = resposta.get_data(as_text=True)
    assert resposta.status_code == 200
    assert "q3" in texto
    assert "O texto fala de quilômetro" in texto


def test_filtros_combinados(cliente):
    resposta = cliente.get("/banco?ano=2023&area=Matematica&nivel=medio")
    texto = resposta.get_data(as_text=True)
    assert resposta.status_code == 200
    assert "q2" in texto
    assert "q1" not in texto
    assert "q3" not in texto


def test_filtros_preservados_no_formulario_e_no_atalho(cliente):
    texto = cliente.get(
        "/banco?q=agua&ano=2022&area=Linguagens&nivel=dificil"
    ).get_data(as_text=True)
    assert 'value="agua"' in texto
    assert 'value="2022" selected' in texto
    assert 'value="Linguagens" selected' in texto
    assert 'value="dificil" selected' in texto
    assert "ano=2022" in texto
    assert "area=Linguagens" in texto
    assert "nivel=dificil" in texto


def test_filtro_sem_classificacao(cliente):
    resposta = cliente.get("/banco?nivel=nao_classificado")
    texto = resposta.get_data(as_text=True)
    assert resposta.status_code == 200
    assert "q4" in texto
    assert "q1" not in texto


def test_paginacao_e_total(app):
    resultado = quiz_mod.buscar_questoes(por_pagina=2)
    assert resultado["total"] == 5
    assert resultado["total_paginas"] == 3
    assert len(resultado["itens"]) == 2

    segunda = quiz_mod.buscar_questoes(pagina=2, por_pagina=2)
    assert segunda["pagina"] == 2
    assert len(segunda["itens"]) == 2
    assert segunda["itens"][0]["id_questao"] == "q4"

    alem = quiz_mod.buscar_questoes(pagina=99, por_pagina=2)
    assert alem["pagina"] == 3
    assert len(alem["itens"]) == 1


def test_pagina_invalida_nao_quebra(cliente):
    for url in (
        "/banco?pagina=abc",
        "/banco?pagina=999",
        "/banco?ano=lixo",
        "/banco?area=Inexistente",
        "/banco?nivel=qualquer",
    ):
        resposta = cliente.get(url)
        assert resposta.status_code == 200


def test_enunciado_nao_executa_script(cliente):
    resposta = cliente.get("/banco?q=script")
    texto = resposta.get_data(as_text=True)
    assert resposta.status_code == 200
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in texto
    assert "<script>alert(1)</script>" not in texto


def test_gabarito_e_explicacao_so_no_detalhe(cliente):
    texto = cliente.get("/banco?q=200").get_data(as_text=True)
    antes, depois = texto.split("<details", 1)
    assert "Gabarito" not in antes
    assert "10% de 200 é 20." not in antes
    assert "Gabarito" in depois
    assert "10% de 200 é 20." in depois


def test_estatisticas_continuam_na_pagina(cliente):
    texto = cliente.get("/banco").get_data(as_text=True)
    assert "Cobertura do INEP" in texto
    assert "Questões por ano" in texto
    assert "Explorar o banco" in texto
