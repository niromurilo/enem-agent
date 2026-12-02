"""Testes para o simulado da Etapa 3 conforme PROMPT 5.

Usa monkeypatch para simular entrada do usuario e testar:
- Selecao e filtros de questoes
- Registro no historico (historico.jsonl)
- Letra invalida (rejeitada)
- Tempo e chute
- Relatorio de desempenho
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.quiz import (
    Quiz,
    aplicar_simulado,
    carregar_questoes,
)
from src.report import gerar_relatorio_texto


class TestSelecaoEFiltros:
    """Testes de selecao e filtros de questoes."""

    def setup_method(self):
        """Cria dados temporários no PROCESSED_DIR para cada teste."""
        import json
        import tempfile

        import src.quiz as quiz_mod

        self.tmpdir = tempfile.mkdtemp()
        self.processed = Path(self.tmpdir) / "data" / "processed"
        self.processed.mkdir(parents=True)
        questoes = [
            {
                "id_questao": "q1",
                "ano": 2023,
                "area": "Matematica",
                "assunto": "Geometria",
                "gabarito": "C",
                "enunciado": "Questão de teste 1",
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
                "enunciado": "Questão de teste 2",
                "alternativa_a": "A",
                "alternativa_b": "B",
                "alternativa_c": "C",
                "alternativa_d": "D",
                "alternativa_e": "E",
                "tem_imagem": False,
            },
            {
                "id_questao": "q3",
                "ano": 2023,
                "area": "Linguagens",
                "assunto": "Gramática",
                "gabarito": "B",
                "enunciado": "Questão de linguagens",
                "alternativa_a": "A",
                "alternativa_b": "B",
                "alternativa_c": "C",
                "alternativa_d": "D",
                "alternativa_e": "E",
                "tem_imagem": False,
            },
            {
                "id_questao": "q4",
                "ano": 2023,
                "area": "Natureza",
                "assunto": "Biologia",
                "gabarito": "D",
                "enunciado": "Questão de natureza",
                "alternativa_a": "A",
                "alternativa_b": "B",
                "alternativa_c": "C",
                "alternativa_d": "D",
                "alternativa_e": "E",
                "tem_imagem": False,
            },
        ]
        with open(self.processed / "questoes_2023.json", "w", encoding="utf-8") as f:
            json.dump(questoes, f, ensure_ascii=False)
        quiz_mod.PROCESSED_DIR = self.processed
        quiz_mod.QUESTOES_GERADAS_FILE = Path(self.tmpdir) / "questoes_geradas.json"

    def teardown_method(self):
        """Limpa o diretório temporário."""
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_carregar_questoes_por_ano(self):
        """Deve carregar questoes filtradas por ano."""
        questoes = carregar_questoes(ano=2023)
        assert len(questoes) > 0
        for q in questoes:
            assert q["ano"] == 2023

    def test_carregar_questoes_por_area(self):
        """Deve carregar questoes filtradas por area."""
        questoes = carregar_questoes(area="Matematica")
        assert len(questoes) > 0
        for q in questoes:
            assert q["area"] == "Matematica"

    def test_carregar_questoes_por_ano_e_area(self):
        """Deve carregar questoes filtradas por ano e area."""
        questoes = carregar_questoes(ano=2023, area="Matematica")
        assert len(questoes) > 0
        for q in questoes:
            assert q["ano"] == 2023
            assert q["area"] == "Matematica"

    def test_carregar_questoes_com_quantidade(self):
        """Deve limitar o numero de questoes quando quantidade e especificado."""
        questoes = carregar_questoes(quantidade=5)
        assert len(questoes) == 4  # apenas 4 questoes disponíveis

    def test_carregar_questoes_sem_figuras_por_padrao(self):
        """Por padrao, questoes com figura devem ser excluídas."""
        questoes_com_figura = carregar_questoes(com_figuras=True)
        assert questoes_com_figura
        questoes_sem_figura = carregar_questoes(com_figuras=False)
        for q in questoes_sem_figura:
            assert not q.get("tem_imagem")

    def test_carregar_apenas_questoes_geradas_verificadas(self):
        """Questoes pendentes nao entram no simulado antes da revisao humana."""
        import src.quiz as quiz_mod

        questoes_geradas = [
            {
                "id_questao": "gerada-pendente",
                "ano": 2027,
                "area": "Matematica",
                "tem_imagem": False,
                "alternativa_a": "A",
                "alternativa_b": "B",
                "alternativa_c": "C",
                "alternativa_d": "D",
                "alternativa_e": "E",
                "verificada": "nao",
            },
            {
                "id_questao": "gerada-verificada",
                "ano": 2027,
                "area": "Matematica",
                "tem_imagem": False,
                "alternativa_a": "A",
                "alternativa_b": "B",
                "alternativa_c": "C",
                "alternativa_d": "D",
                "alternativa_e": "E",
                "verificada": "sim",
            },
        ]
        with open(quiz_mod.QUESTOES_GERADAS_FILE, "w", encoding="utf-8") as arquivo:
            json.dump(questoes_geradas, arquivo)

        questoes = carregar_questoes(ano=2027)
        assert [questao["id_questao"] for questao in questoes] == ["gerada-verificada"]


class TestRegistroHistorico:
    """Testes de registro no historico (historico.jsonl)."""

    def test_salvar_historico_cria_arquivo(self, tmp_path):
        """Deve criar o arquivo historico.jsonl ao salvar."""
        # Usar diretorio temporario
        import src.quiz as quiz_mod
        quiz_mod.HISTORICO_DIR = tmp_path / "data" / "user"
        quiz_mod.HISTORICO_FILE = quiz_mod.HISTORICO_DIR / "historico.jsonl"

        questoes = [
            {
                "id_questao": "2023-1",
                "ano": 2023,
                "area": "Matematica",
                "nivel": "facil",
                "gabarito": "A",
                "enunciado": "Questao teste",
                "alternativa_a": "Opcao A",
                "alternativa_b": "Opcao B",
                "alternativa_c": "Opcao C",
                "alternativa_d": "Opcao D",
                "alternativa_e": "Opcao E",
                "tem_imagem": False,
                "imagens": [],
            }
        ]
        quiz = Quiz(questoes)
        quiz.registrar_resposta(
            id_questao="2023-1",
            resposta_usuario="A",
            gabarito="A",
            tempo_s=5.5,
        )
        questoes_por_id = {"2023-1": questoes[0]}
        quiz.salvar_historico(questoes_por_id)

        assert quiz_mod.HISTORICO_FILE.exists()
        with open(quiz_mod.HISTORICO_FILE, encoding="utf-8") as f:
            linha = f.readline()
            dados = json.loads(linha)
            assert dados["id_questao"] == "2023-1"
            assert dados["correto"] is True
            assert dados["tempo_s"] == 5.5
            assert dados["ano"] == 2023
            assert dados["area"] == "Matematica"


class TestLetraInvalida:
    """Testes de rejeicao de letra invalida."""

    def test_ler_resposta_rejeita_letra_invalida(self, monkeypatch):
        """Deve rejeitar letras fora de A-E."""
        import src.quiz as quiz_mod

        # Simular entrada invalida seguida de valida
        entradas = iter(["Z", "A"])
        monkeypatch.setattr("builtins.input", lambda _: next(entradas))

        resposta, _ = quiz_mod.ler_resposta()
        assert resposta == "A"


class TestTempoEChute:
    """Testes de tempo de resposta e chute."""

    def test_aplicar_simulado_registra_tempo(self, monkeypatch):
        """Deve registrar o tempo de resposta."""

        questoes = [
            {
                "id_questao": "2023-1",
                "ano": 2023,
                "area": "Matematica",
                "nivel": "facil",
                "gabarito": "A",
                "enunciado": "Quanto e 2+2?",
                "alternativa_a": "4",
                "alternativa_b": "5",
                "alternativa_c": "6",
                "alternativa_d": "7",
                "alternativa_e": "8",
                "tem_imagem": False,
                "imagens": [],
            }
        ]

        # Simular entrada: resposta correta
        entradas = iter(["A"])
        monkeypatch.setattr("builtins.input", lambda _: next(entradas))

        # Simular time.time para retornar tempos fixos
        tempos = [10.0, 15.5]  # inicio, fim
        chamadas = iter(tempos)
        monkeypatch.setattr("time.time", lambda: next(chamadas))

        quiz = aplicar_simulado(questoes)
        assert quiz.total_respondidas() == 1
        assert quiz.respostas[0]["tempo_s"] == 5.5  # 15.5 - 10.0


class TestRelatorio:
    """Testes de relatorio de desempenho."""

    def test_gerar_relatorio_texto(self):
        """Deve gerar relatorio em formato de texto."""
        respostas = [
            {
                "id_questao": "2023-1",
                "resposta_usuario": "A",
                "gabarito": "A",
                "acertou": True,
                "tipo_erro": None,
                "tempo_s": 5.0,
                "chute": False,
            },
            {
                "id_questao": "2023-2",
                "resposta_usuario": "B",
                "gabarito": "A",
                "acertou": False,
                "tipo_erro": "conhecimento",
                "tempo_s": 10.0,
                "chute": True,
            },
        ]
        questoes_por_id = {
            "2023-1": {
                "id_questao": "2023-1",
                "ano": 2023,
                "area": "Matematica",
                "nivel": "facil",
                "gabarito": "A",
                "enunciado": "Q1",
                "alternativa_a": "4",
                "alternativa_b": "5",
                "alternativa_c": "6",
                "alternativa_d": "7",
                "alternativa_e": "8",
                "tem_imagem": False,
                "imagens": [],
            },
            "2023-2": {
                "id_questao": "2023-2",
                "ano": 2023,
                "area": "Matematica",
                "nivel": "medio",
                "gabarito": "A",
                "enunciado": "Q2",
                "alternativa_a": "4",
                "alternativa_b": "5",
                "alternativa_c": "6",
                "alternativa_d": "7",
                "alternativa_e": "8",
                "tem_imagem": False,
                "imagens": [],
            },
        }

        relatorio = gerar_relatorio_texto(respostas, questoes_por_id)
        assert "RELATÓRIO DO SIMULADO" in relatorio
        assert "Total de questões: 2" in relatorio
        assert "Acertos: 1" in relatorio
        assert "Percentual de acertos: 50.0%" in relatorio
        assert "POR ÁREA:" in relatorio
        assert "TIPOS DE ERRO:" in relatorio
        assert "Conhecimento: 1" in relatorio


if __name__ == "__main__":
    import pytest

    pytest.main([__file__, "-v"])
