"""Testes de validacao da ligacao API <-> INEP (Etapa 2).

Usa payloads sintéticos para testar a logica de validacao de 98% de
coincidencia de gabaritos sem depender de dados reais do INEP.
"""


from src.data_enem import converter_para_schema
from src.inep_microdados import ligar_questoes_api_inep


def test_validar_ligacao_ano_aprovado():
    """Quando a ligacao é >= 98%, o ano deve ser aprovado."""
    # Simula questoes da API
    questoes_api = [
        {"index": 1, "discipline": "matematica", "correctAlternative": "A", "context": "Q1", "alternatives": [{"letter": "A", "text": "Alt A"}], "files": []},
        {"index": 2, "discipline": "matematica", "correctAlternative": "B", "context": "Q2", "alternatives": [{"letter": "B", "text": "Alt B"}], "files": []},
    ]
    questoes = [converter_para_schema(q, 2023) for q in questoes_api]

    # Simula itens do INEP com mesma posicao e gabarito
    questoes_inep = [
        {"codigo_item": "I1", "area": "Matematica", "posicao": 1, "gabarito": "A", "codigo_prova": "azul", "habilidade": "H1", "parametro_b": 0.5, "idioma": "portugues"},
        {"codigo_item": "I2", "area": "Matematica", "posicao": 2, "gabarito": "B", "codigo_prova": "azul", "habilidade": "H2", "parametro_b": 0.8, "idioma": "portugues"},
    ]

    questoes_ligadas = ligar_questoes_api_inep(questoes, questoes_inep)
    ligadas = sum(1 for q in questoes_ligadas if q.get("ligado_inep"))
    taxa = ligadas / len(questoes_ligadas)

    assert taxa >= 0.98, f"Taxa de ligacao muito baixa: {taxa*100:.1f}%"


def test_validar_ligacao_ano_reprovado():
    """Quando a ligacao é < 98%, o ano deve ser reprovado."""
    questoes_api = [
        {"index": 1, "discipline": "matematica", "correctAlternative": "A", "context": "Q1", "alternatives": [{"letter": "A", "text": "Alt A"}], "files": []},
        {"index": 2, "discipline": "matematica", "correctAlternative": "B", "context": "Q2", "alternatives": [{"letter": "B", "text": "Alt B"}], "files": []},
        {"index": 3, "discipline": "matematica", "correctAlternative": "C", "context": "Q3", "alternatives": [{"letter": "C", "text": "Alt C"}], "files": []},
    ]
    questoes = [converter_para_schema(q, 2023) for q in questoes_api]

    # Apenas 1 de 3 itens do INEP corresponde (taxa de 33%)
    questoes_inep = [
        {"codigo_item": "I1", "area": "Matematica", "posicao": 1, "gabarito": "A", "codigo_prova": "azul", "habilidade": "H1", "parametro_b": 0.5, "idioma": "portugues"},
    ]

    questoes_ligadas = ligar_questoes_api_inep(questoes, questoes_inep)
    ligadas = sum(1 for q in questoes_ligadas if q.get("ligado_inep"))
    taxa = ligadas / len(questoes_ligadas)

    assert taxa < 0.98, f"Esperado taxa abaixo de 98%, mas foi {taxa*100:.1f}%"
