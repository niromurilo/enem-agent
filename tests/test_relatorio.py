"""Testes para o relatorio de simulado com IA (T-009)."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from src.loop_agent import relatorio


@pytest.fixture
def relatorio_temp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Aponta a pasta de relatorios para um diretorio temporario."""
    vault = tmp_path / "Segundo Cérebro" / "enem-agent" / "relatorios"
    monkeypatch.setattr(relatorio, "VAULT_RELATORIOS", vault)
    vault.mkdir(parents=True, exist_ok=True)
    return vault


def test_calcular_estatisticas_basico():
    respostas = [
        {"id_questao": "q1", "acertou": True, "tipo_erro": None, "tempo_s": 10.0},
        {"id_questao": "q2", "acertou": False, "tipo_erro": "interpretacao", "tempo_s": 20.0},
        {"id_questao": "q3", "acertou": True, "tipo_erro": None, "tempo_s": 15.0},
    ]
    questoes_por_id = {
        "q1": {"area": "Matematica"},
        "q2": {"area": "Matematica"},
        "q3": {"area": "Linguagens"},
    }

    estatisticas = relatorio._calcular_estatisticas(respostas, questoes_por_id)

    assert estatisticas["total"] == 3
    assert estatisticas["acertos"] == 2
    assert estatisticas["percentual"] == 66.7
    assert estatisticas["tempo_medio"] == 15.0
    assert estatisticas["por_area"]["Matematica"]["total"] == 2
    assert estatisticas["por_area"]["Matematica"]["acertos"] == 1
    assert estatisticas["por_area"]["Linguagens"]["total"] == 1
    assert estatisticas["por_area"]["Linguagens"]["acertos"] == 1
    assert estatisticas["tipos_erro"]["interpretacao"] == 1


def test_calcular_estatisticas_vazio():
    estatisticas = relatorio._calcular_estatisticas([], {})
    assert estatisticas["total"] == 0
    assert estatisticas["acertos"] == 0
    assert estatisticas["percentual"] == 0.0
    assert estatisticas["tempo_medio"] == 0.0


def test_prompt_recomendacao_contem_resultados():
    estatisticas = {
        "total": 10,
        "acertos": 6,
        "percentual": 60.0,
        "tempo_medio": 15.5,
        "por_area": {"Matematica": {"acertos": 3, "total": 5}},
        "tipos_erro": {"interpretacao": 2, "calculo": 1},
    }

    prompt = relatorio._prompt_recomendacao(estatisticas)
    assert "10" in prompt
    assert "6" in prompt
    assert "60.0" in prompt
    assert "Matematica" in prompt
    assert "interpretacao" in prompt


@patch("src.loop_agent.relatorio.chamar_llm_texto")
def test_gerar_relatorio_simulado_usa_ia(mock_chamar, relatorio_temp):
    mock_chamar.return_value = (
        "Revise matematica e pratique mais questoes de interpretacao de texto.",
        None,
    )

    respostas = [
        {"id_questao": "q1", "acertou": True, "tipo_erro": None, "tempo_s": 10.0},
        {"id_questao": "q2", "acertou": False, "tipo_erro": "interpretacao", "tempo_s": 20.0},
    ]
    questoes_por_id = {
        "q1": {"area": "Matematica"},
        "q2": {"area": "Matematica"},
    }

    caminho = relatorio.gerar_relatorio_simulado(
        respostas=respostas,
        questoes_por_id=questoes_por_id,
        sessao_id="sessao-teste",
    )

    arquivo = Path(caminho)
    assert arquivo.exists()
    conteudo = arquivo.read_text(encoding="utf-8")

    # Frontmatter
    assert "tipo: relatorio-simulado" in conteudo
    assert "sessao_id: sessao-teste" in conteudo
    assert "total: 2" in conteudo
    assert "acertos: 1" in conteudo
    assert "percentual: 50.0" in conteudo

    # Conteudo
    assert "Revise matematica" in conteudo
    assert "## Por Area" in conteudo
    assert "## Tipos de Erro" in conteudo
    assert "## Recomendacao do Professor" in conteudo

    # A IA foi chamada
    mock_chamar.assert_called_once()


@patch("src.loop_agent.relatorio.chamar_llm_texto")
def test_gerar_relatorio_falha_ia_usa_fallback(mock_chamar, relatorio_temp):
    mock_chamar.return_value = (None, "erro de conexao")

    respostas = [
        {"id_questao": "q1", "acertou": True, "tipo_erro": None, "tempo_s": 10.0},
    ]
    questoes_por_id = {"q1": {"area": "Natureza"}}

    caminho = relatorio.gerar_relatorio_simulado(
        respostas=respostas,
        questoes_por_id=questoes_por_id,
        sessao_id="sessao-falha",
    )

    conteudo = Path(caminho).read_text(encoding="utf-8")
    assert "Continue estudando" in conteudo
