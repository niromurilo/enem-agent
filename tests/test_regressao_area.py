"""Testes de regressão para o bug 'Nenhuma questao encontrada' (filtro de área).

Verifica que o filtro de área é case-insensitive e ignora acentos:
- area = "Matematica" com filtro "matematica"
- area = "Matematica" com filtro "Matemática"
- area = "Matematica" com filtro "MATEMATICA"
"""

from __future__ import annotations

from src.quiz import carregar_questoes

QUESTOES_MATEMATICA = [
    {
        "id_questao": "q1",
        "ano": 2023,
        "area": "Matematica",
        "assunto": "Geometria",
        "gabarito": "C",
        "enunciado": "Questao de teste 1",
        "alternativa_a": "A",
        "alternativa_b": "B",
        "alternativa_c": "C",
        "alternativa_d": "D",
        "alternativa_e": "E",
        "tem_imagem": False,
    },
    {
        "id_questao": "q2",
        "ano": 2023,
        "area": "Matematica",
        "assunto": "Geometria",
        "gabarito": "A",
        "enunciado": "Questao de teste 2",
        "alternativa_a": "A",
        "alternativa_b": "B",
        "alternativa_c": "C",
        "alternativa_d": "D",
        "alternativa_e": "E",
        "tem_imagem": False,
    },
]

QUESTOES_OUTRA_AREA = [
    {
        "id_questao": "q3",
        "ano": 2023,
        "area": "Linguagens",
        "assunto": "Gramatica",
        "gabarito": "B",
        "enunciado": "Questao de linguagens",
        "alternativa_a": "A",
        "alternativa_b": "B",
        "alternativa_c": "C",
        "alternativa_d": "D",
        "alternativa_e": "E",
        "tem_imagem": False,
    },
]


def _monkeypatch_processed_dir(tmp_path, questoes):
    """Substitui PROCESSED_DIR do quiz para ler de um JSON temporário."""
    import src.quiz as quiz_mod

    processed = tmp_path / "data" / "processed"
    processed.mkdir(parents=True)
    import json

    with open(processed / "questoes_2023.json", "w", encoding="utf-8") as f:
        json.dump(questoes, f, ensure_ascii=False)
    quiz_mod.PROCESSED_DIR = processed


class TestRegressaoFiltroArea:
    """Regressão do bug: filtro de área sem acento e case-insensitive."""

    def test_filtro_area_minusculo_encontra_matematica(self, tmp_path):
        """Filtro 'matematica' (sem acento, minusculo) deve encontrar area 'Matematica'."""
        _monkeypatch_processed_dir(tmp_path, QUESTOES_MATEMATICA)
        resultado = carregar_questoes(area="matematica")
        assert len(resultado) == 2

    def test_filtro_area_com_acentos_encontra_matematica(self, tmp_path):
        """Filtro 'Matemática' (com acento) deve encontrar area 'Matematica'."""
        _monkeypatch_processed_dir(tmp_path, QUESTOES_MATEMATICA)
        resultado = carregar_questoes(area="Matemática")
        assert len(resultado) == 2

    def test_filtro_area_maiusculo_encontra_matematica(self, tmp_path):
        """Filtro 'MATEMATICA' (maiusculo) deve encontrar area 'Matematica'."""
        _monkeypatch_processed_dir(tmp_path, QUESTOES_MATEMATICA)
        resultado = carregar_questoes(area="MATEMATICA")
        assert len(resultado) == 2

    def test_filtro_area_nao_encontra_outra_area(self, tmp_path):
        """Filtro 'matematica' não deve retornar questões de Linguagens."""
        _monkeypatch_processed_dir(tmp_path, QUESTOES_OUTRA_AREA)
        resultado = carregar_questoes(area="matematica")
        assert len(resultado) == 0
