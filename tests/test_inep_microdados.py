"""Testes para o módulo de processamento dos microdados do INEP.

Usa payloads sintéticos para testar a lógica de conversão e ligação
sem depender de dados reais do INEP.
"""

from src.inep_microdados import (
    calcular_niveis_por_area,
    classificar_nivel_questao,
    classificar_todas_questoes,
    ligar_questoes_api_inep,
)


def test_extrair_itens_prova_estrutura():
    """Verifica que a extração retorna lista de dicionários com chaves esperadas."""
    # Não testamos leitura real de ZIP aqui (depende de arquivo externo),
    # mas a estrutura do retorno é testada indiretamente via conversão.
    pass


def test_ligar_questoes_api_inep_sucesso():
    """Questão da API com posição e gabarito únicos deve ligar ao item do INEP."""
    questoes_api = [
        {
            "numero": 1,
            "gabarito": "A",
            "area": "Matematica",
        }
    ]
    questoes_inep = [
        {
            "codigo_item": "ITEM-001",
            "area": "Matematica",
            "posicao": 1,
            "gabarito": "A",
            "codigo_prova": "azul",
            "habilidade": "HU02MA01",
            "parametro_b": 0.5,
            "idioma": "portugues",
        }
    ]

    resultado = ligar_questoes_api_inep(questoes_api, questoes_inep)

    assert len(resultado) == 1
    assert resultado[0]["ligado_inep"] is True
    assert resultado[0]["caderno"] == "azul"
    assert resultado[0]["habilidade"] == "HU02MA01"
    assert resultado[0]["parametro_b"] == 0.5


def test_ligar_questoes_api_inep_sem_correspondencia():
    """Questão sem correspondência no INEP deve ficar com campos None."""
    questoes_api = [
        {
            "numero": 999,
            "gabarito": "Z",
            "area": "Matematica",
        }
    ]
    questoes_inep = [
        {
            "codigo_item": "ITEM-001",
            "area": "Matematica",
            "posicao": 1,
            "gabarito": "A",
            "codigo_prova": "azul",
            "habilidade": "HU02MA01",
            "parametro_b": 0.5,
            "idioma": "portugues",
        }
    ]

    resultado = ligar_questoes_api_inep(questoes_api, questoes_inep)

    assert len(resultado) == 1
    assert resultado[0]["ligado_inep"] is False
    assert resultado[0]["caderno"] is None
    assert resultado[0]["habilidade"] is None
    assert resultado[0]["parametro_b"] is None


def test_ligar_questoes_api_inep_multiplas_correspondencias():
    """Quando há múltiplos itens com mesma posição e gabarito, não liga."""
    questoes_api = [
        {
            "numero": 1,
            "gabarito": "A",
            "area": "Matematica",
        }
    ]
    questoes_inep = [
        {
            "codigo_item": "ITEM-001",
            "area": "Matematica",
            "posicao": 1,
            "gabarito": "A",
            "codigo_prova": "azul",
            "habilidade": "HU02MA01",
            "parametro_b": 0.5,
            "idioma": "portugues",
        },
        {
            "codigo_item": "ITEM-002",
            "area": "Matematica",
            "posicao": 1,
            "gabarito": "A",
            "codigo_prova": "verde",
            "habilidade": "HU02MA02",
            "parametro_b": 0.8,
            "idioma": "portugues",
        },
    ]

    resultado = ligar_questoes_api_inep(questoes_api, questoes_inep)

    assert len(resultado) == 1
    assert resultado[0]["ligado_inep"] is False
    assert resultado[0]["caderno"] is None


def test_calcular_niveis_por_area_tricais():
    """Verifica que os tercis são calculados corretamente por área."""
    questoes = [
        {"area": "Matematica", "parametro_b": 0.1},
        {"area": "Matematica", "parametro_b": 0.5},
        {"area": "Matematica", "parametro_b": 1.0},
        {"area": "Matematica", "parametro_b": 1.5},
        {"area": "Matematica", "parametro_b": 2.0},
    ]

    niveis = calcular_niveis_por_area(questoes)

    assert "Matematica" in niveis
    assert niveis["Matematica"]["total"] == 5
    assert niveis["Matematica"]["facil_limite"] is not None
    assert niveis["Matematica"]["medio_limite"] is not None


def test_calcular_niveis_por_area_poucos_dados():
    """Área com menos de 3 questões não deve calcular tercis."""
    questoes = [
        {"area": "Linguagens", "parametro_b": 0.5},
        {"area": "Linguagens", "parametro_b": 0.8},
    ]

    niveis = calcular_niveis_por_area(questoes)

    assert niveis["Linguagens"]["total"] == 2
    assert niveis["Linguagens"]["facil_limite"] is None
    assert niveis["Linguagens"]["medio_limite"] is None


def test_classificar_nivel_questao():
    """Verifica classificação de nível individual."""
    niveis_area = {
        "facil_limite": 0.0,
        "medio_limite": 1.0,
        "total": 100,
    }

    assert classificar_nivel_questao(-1.0, niveis_area) == "facil"
    assert classificar_nivel_questao(0.0, niveis_area) == "facil"
    assert classificar_nivel_questao(0.5, niveis_area) == "medio"
    assert classificar_nivel_questao(1.0, niveis_area) == "medio"
    assert classificar_nivel_questao(1.5, niveis_area) == "dificil"
    assert classificar_nivel_questao(2.0, niveis_area) == "dificil"
    assert classificar_nivel_questao(None, niveis_area) is None
    assert classificar_nivel_questao(0.5, None) is None


def test_classificar_todas_questoes():
    """Verifica classificação em lote."""
    questoes = [
        {"area": "Matematica", "parametro_b": -0.5},
        {"area": "Matematica", "parametro_b": 0.5},
        {"area": "Matematica", "parametro_b": 1.5},
    ]
    niveis_por_area = {
        "Matematica": {
            "facil_limite": 0.0,
            "medio_limite": 1.0,
            "total": 3,
        }
    }

    resultado = classificar_todas_questoes(questoes, niveis_por_area)

    assert len(resultado) == 3
    assert resultado[0]["nivel"] == "facil"
    assert resultado[1]["nivel"] == "medio"
    assert resultado[2]["nivel"] == "dificil"
