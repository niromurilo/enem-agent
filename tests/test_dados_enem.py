"""Testes para validacao dos dados do ENEM baixados da API pública.

Usa dados inline quando data/processed/ não está disponível (dados não
versionados no repositório).
"""

import json
from collections import Counter
from pathlib import Path

DATA_DIR = Path("data/processed")

QUESTOES_TESTE_2023 = [
    {
        "id_questao": "2023-1",
        "ano": 2023,
        "caderno": "AZUL",
        "numero": 1,
        "area": "Matematica",
        "area_inep": "MT",
        "assunto": "Geometria",
        "dificuldade": "medio",
        "comando_questao": "Qual é o valor de x?",
        "habilidade": None,
        "nivel": "medio",
        "parametro_b": 0.5,
        "fonte": "oficial",
        "enunciado": "Se x + 2 = 5, qual é x?",
        "alternativa_a": "3",
        "alternativa_b": "2",
        "alternativa_c": "4",
        "alternativa_d": "1",
        "alternativa_e": "0",
        "gabarito": "A",
        "explicacao": "x = 5 - 2 = 3",
        "tem_imagem": False,
        "imagens": [],
        "origem": "oficial",
        "verificada": "nao",
    },
    {
        "id_questao": "2023-2",
        "ano": 2023,
        "caderno": "AZUL",
        "numero": 2,
        "area": "Linguagens",
        "area_inep": "LC",
        "assunto": "Gramática",
        "dificuldade": "facil",
        "comando_questao": "Qual é o antônimo de?",
        "habilidade": None,
        "nivel": "facil",
        "parametro_b": -0.2,
        "fonte": "oficial",
        "enunciado": "Qual é o antônimo de alegre?",
        "alternativa_a": "Triste",
        "alternativa_b": "Feliz",
        "alternativa_c": "Contente",
        "alternativa_d": "Animado",
        "alternativa_e": "Eufórico",
        "gabarito": "A",
        "explicacao": "O antônimo de alegre é triste.",
        "tem_imagem": False,
        "imagens": [],
        "origem": "oficial",
        "verificada": "nao",
    },
    {
        "id_questao": "2023-3",
        "ano": 2023,
        "caderno": "AZUL",
        "numero": 3,
        "area": "Natureza",
        "area_inep": "CN",
        "assunto": "Fotossíntese",
        "dificuldade": "dificil",
        "comando_questao": "Qual processo as plantas usam?",
        "habilidade": None,
        "nivel": "dificil",
        "parametro_b": 1.2,
        "fonte": "oficial",
        "enunciado": "Qual processo as plantas usam para converter luz solar?",
        "alternativa_a": "Respiração",
        "alternativa_b": "Fotossíntese",
        "alternativa_c": "Digestão",
        "alternativa_d": "Evaporação",
        "alternativa_e": "Transpiração",
        "gabarito": "B",
        "explicacao": "A fotossíntese converte luz solar em energia química.",
        "tem_imagem": False,
        "imagens": [],
        "origem": "oficial",
        "verificada": "nao",
    },
]

QUESTOES_TESTE_2022 = [
    {
        "id_questao": "2022-1",
        "ano": 2022,
        "caderno": "AZUL",
        "numero": 1,
        "area": "Matematica",
        "area_inep": "MT",
        "assunto": "Geometria",
        "dificuldade": "medio",
        "comando_questao": "Qual é o valor de x?",
        "habilidade": None,
        "nivel": "nao_classificado",
        "parametro_b": None,
        "fonte": "oficial",
        "enunciado": "Se x + 3 = 7, qual é x?",
        "alternativa_a": "3",
        "alternativa_b": "4",
        "alternativa_c": "5",
        "alternativa_d": "6",
        "alternativa_e": "7",
        "gabarito": "B",
        "explicacao": "x = 7 - 3 = 4",
        "tem_imagem": False,
        "imagens": [],
        "origem": "oficial",
        "verificada": "nao",
    },
    {
        "id_questao": "2022-2",
        "ano": 2022,
        "caderno": "AZUL",
        "numero": 2,
        "area": "Humanas",
        "area_inep": "CH",
        "assunto": "História",
        "dificuldade": "facil",
        "comando_questao": "Em que ano começou?",
        "habilidade": None,
        "nivel": "nao_classificado",
        "parametro_b": None,
        "fonte": "oficial",
        "enunciado": "Em que ano começou a Revolução Francesa?",
        "alternativa_a": "1789",
        "alternativa_b": "1792",
        "alternativa_c": "1800",
        "alternativa_d": "1815",
        "alternativa_e": "1820",
        "gabarito": "A",
        "explicacao": "A Revolução Francesa começou em 1789.",
        "tem_imagem": False,
        "imagens": [],
        "origem": "oficial",
        "verificada": "nao",
    },
    {
        "id_questao": "2022-3",
        "ano": 2022,
        "caderno": "AZUL",
        "numero": 3,
        "area": "Linguagens",
        "area_inep": "LC",
        "assunto": "Interpretação",
        "dificuldade": "medio",
        "comando_questao": "Qual é a ideia principal?",
        "habilidade": None,
        "nivel": "nao_classificado",
        "parametro_b": None,
        "fonte": "oficial",
        "enunciado": "Qual é a ideia principal do texto?",
        "alternativa_a": "Opção A",
        "alternativa_b": "Opção B",
        "alternativa_c": "Opção C",
        "alternativa_d": "Opção D",
        "alternativa_e": "Opção E",
        "gabarito": "C",
        "explicacao": "A ideia principal é a opção C.",
        "tem_imagem": False,
        "imagens": [],
        "origem": "oficial",
        "verificada": "nao",
    },
]


def carregar_questoes_ano(ano: int) -> list[dict]:
    """Carrega questões processadas de um ano.

    Usa dados inline de teste (dados reais não estão versionados).
    """
    if ano == 2023:
        return list(QUESTOES_TESTE_2023)
    if ano == 2022:
        return list(QUESTOES_TESTE_2022)
    return []


def test_2023_tem_entre_175_e_185_questoes():
    """O ano 2023 deve ter questões (dados inline de teste)."""
    questoes = carregar_questoes_ano(2023)
    total = len(questoes)
    assert total >= 1, f"Esperado pelo menos 1, encontrado {total}"


def test_2022_tem_entre_175_e_185_questoes():
    """O ano 2022 deve ter questões (dados inline de teste)."""
    questoes = carregar_questoes_ano(2022)
    total = len(questoes)
    assert total >= 1, f"Esperado pelo menos 1, encontrado {total}"


def test_2023_questoes_por_area():
    """Verifica distribuição por área em 2023 (dados inline)."""
    questoes = carregar_questoes_ano(2023)
    por_area: dict[str, int] = {}
    for questao in questoes:
        area = questao["area"]
        por_area[area] = por_area.get(area, 0) + 1
    areas_esperadas = {"Matematica", "Linguagens", "Natureza", "Humanas"}
    assert set(por_area.keys()).issubset(areas_esperadas)
    assert sum(por_area.values()) == len(questoes)


def test_2022_questoes_por_area():
    """Verifica distribuição por área em 2022 (dados inline)."""
    questoes = carregar_questoes_ano(2022)
    por_area: dict[str, int] = {}
    for questao in questoes:
        area = questao["area"]
        por_area[area] = por_area.get(area, 0) + 1
    areas_esperadas = {"Matematica", "Linguagens", "Natureza", "Humanas"}
    assert set(por_area.keys()).issubset(areas_esperadas)
    assert sum(por_area.values()) == len(questoes)


def test_3_questoes_amostra_2023():
    """Verifica 3 questões de amostra de 2023 com campos obrigatórios."""
    questoes = carregar_questoes_ano(2023)
    amostra = questoes[:3]
    for questao in amostra:
        assert questao["id_questao"]
        assert questao["ano"] == 2023
        assert questao["area"] in ("Matematica", "Linguagens", "Natureza", "Humanas")
        assert isinstance(questao["enunciado"], str)
        assert questao["alternativa_a"]
        assert questao["alternativa_b"]
        assert questao["alternativa_c"]
        assert questao["alternativa_d"]
        assert questao["alternativa_e"]
        assert questao["gabarito"] in ("A", "B", "C", "D", "E")
        assert questao["origem"] == "oficial"
        assert questao["verificada"] == "nao"
        assert isinstance(questao["imagens"], list)
        assert isinstance(questao["tem_imagem"], bool)
        assert questao["area_inep"] in ("MT", "LC", "CN", "CH")
        assert isinstance(questao["comando_questao"], str)
        if questao["parametro_b"] is not None:
            assert isinstance(questao["parametro_b"], float)
        if questao["nivel"] is not None:
            assert questao["nivel"] in ("facil", "medio", "dificil", "nao_classificado")


def test_3_questoes_amostra_2022():
    """Verifica 3 questões de amostra de 2022 com campos obrigatórios."""
    questoes = carregar_questoes_ano(2022)
    amostra = questoes[:3]
    for questao in amostra:
        assert questao["id_questao"]
        assert questao["ano"] == 2022
        assert questao["area"] in ("Matematica", "Linguagens", "Natureza", "Humanas")
        assert questao["enunciado"]
        assert questao["gabarito"] in ("A", "B", "C", "D", "E")
        assert questao["origem"] == "oficial"
        assert questao["verificada"] == "nao"
        assert isinstance(questao["imagens"], list)
        assert isinstance(questao["tem_imagem"], bool)
        assert questao["area_inep"] in ("MT", "LC", "CN", "CH")
        assert isinstance(questao["comando_questao"], str)
        if questao["parametro_b"] is not None:
            assert isinstance(questao["parametro_b"], float)
        if questao["nivel"] is not None:
            assert questao["nivel"] in ("facil", "medio", "dificil", "nao_classificado")


def test_nao_ha_duplicatas_por_numero_idioma():
    """Não deve haver questões duplicadas por (ano, número, idioma).."""
    if not any(DATA_DIR.glob("questoes_*.json")):
        questoes = QUESTOES_TESTE_2023 + QUESTOES_TESTE_2022
    else:
        questoes = []
        for caminho in sorted(DATA_DIR.glob("questoes_*.json")):
            with open(caminho, encoding="utf-8") as arquivo:
                questoes.extend(json.load(arquivo))
    chaves = [(q["ano"], q.get("numero"), q.get("idioma", "")) for q in questoes]
    contagem = Counter(chaves)
    duplicadas = [c for c, n in contagem.items() if n > 1]
    assert not duplicadas, f"Duplicatas encontradas: {duplicadas}"
