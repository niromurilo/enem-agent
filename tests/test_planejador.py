"""Testes para o planejador de questoes baseado no relatorio (T-013)."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from src.loop_agent import planejador


@pytest.fixture
def vault_temp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Aponta VAULT_RELATORIOS para um diretorio temporario."""
    vault = tmp_path / "Segundo Cérebro" / "enem-agent" / "relatorios"
    monkeypatch.setattr(planejador, "VAULT_RELATORIOS", vault)
    vault.mkdir(parents=True, exist_ok=True)
    return vault


def test_listar_relatorios_vazio(vault_temp):
    """Nao ha relatorios: retorna lista vazia."""
    assert planejador._listar_relatorios() == []


def test_listar_relatorios_ordena_por_data(vault_temp, monkeypatch):
    """Relatorios sao listados do mais recente para o mais antigo."""
    arquivo1 = vault_temp / "2026-12-05_0900_teste.md"
    arquivo2 = vault_temp / "2026-12-05_1000_teste.md"
    arquivo1.write_text("---\ntipo: relatorio-simulado\n---\n# Teste 1\n", encoding="utf-8")
    arquivo2.write_text("---\ntipo: relatorio-simulado\n---\n# Teste 2\n", encoding="utf-8")

    relatorios = planejador._listar_relatorios()
    assert len(relatorios) == 2
    assert relatorios[0].name == "2026-12-05_1000_teste.md"
    assert relatorios[1].name == "2026-12-05_0900_teste.md"


def test_ler_relatorio_frontmatter(vault_temp):
    """Le o frontmatter YAML do relatorio."""
    caminho = vault_temp / "2026-12-05_0900_teste.md"
    caminho.write_text(
        "---\ntipo: relatorio-simulado\ndata: 2026-12-05\ntotal: 10\nacertos: 7\n---\n# Relatorio\n",
        encoding="utf-8",
    )

    dados = planejador._ler_relatorio(caminho)
    assert dados["tipo"] == "relatorio-simulado"
    assert dados["data"] == "2026-12-05"
    assert dados["total"] == "10"
    assert dados["acertos"] == "7"


def test_extrair_por_area():
    """Extrai estatísticas por área do corpo do relatório."""
    texto = """## Por Area

- Matematica: 3/5 (60%)
- Linguagens: 8/10 (80%)
- Natureza: 2/4 (50%)
"""
    resultado = planejador._extrair_por_area(texto)
    assert resultado["Matematica"] == {"acertos": 3, "total": 5}
    assert resultado["Linguagens"] == {"acertos": 8, "total": 10}
    assert resultado["Natureza"] == {"acertos": 2, "total": 4}


def test_extrair_por_habilidade():
    """Extrai estatísticas por habilidade do corpo do relatório."""
    texto = """## Por Habilidade

- Matematica · H01: 3/5 (60%)
- Matematica · H05: 1/4 (25%)
- Linguagens · H02: 8/10 (80%)
"""
    resultado = planejador._extrair_por_habilidade(texto)
    assert resultado["Matematica · H01"] == {
        "area": "Matematica",
        "habilidade": "H01",
        "acertos": 3,
        "total": 5,
    }
    assert resultado["Matematica · H05"] == {
        "area": "Matematica",
        "habilidade": "H05",
        "acertos": 1,
        "total": 4,
    }
    assert resultado["Linguagens · H02"] == {
        "area": "Linguagens",
        "habilidade": "H02",
        "acertos": 8,
        "total": 10,
    }


def test_selecionar_top_3_fracas():
    """Seleciona as 3 habilidades com menor taxa de acerto."""
    por_habilidade = {
        "A · H1": {"area": "A", "habilidade": "H1", "acertos": 8, "total": 10},
        "B · H2": {"area": "B", "habilidade": "H2", "acertos": 2, "total": 10},
        "C · H3": {"area": "C", "habilidade": "H3", "acertos": 5, "total": 10},
        "D · H4": {"area": "D", "habilidade": "H4", "acertos": 0, "total": 5},
        "E · H5": {"area": "E", "habilidade": "H5", "acertos": 9, "total": 10},
    }

    top3 = planejador._selecionar_top_3_fracas(por_habilidade)
    assert len(top3) == 3

    # Deve estar ordenado da pior para a melhor (entre as 3 piores)
    assert top3[0]["habilidade"] == "H4"  # 0/5 = 0%
    assert top3[1]["habilidade"] == "H2"  # 2/10 = 20%
    assert top3[2]["habilidade"] == "H3"  # 5/10 = 50%


def test_selecionar_top_3_fracas_ignora_zero_total():
    """Habilidades com total 0 nao entram na selecao."""
    por_habilidade = {
        "A · H1": {"area": "A", "habilidade": "H1", "acertos": 0, "total": 0},
        "B · H2": {"area": "B", "habilidade": "H2", "acertos": 2, "total": 10},
    }

    top3 = planejador._selecionar_top_3_fracas(por_habilidade)
    assert len(top3) == 1
    assert top3[0]["habilidade"] == "H2"


def test_executar_planejador_sem_relatorio_cria_topicos_padrao(vault_temp):
    """Sem relatorio: cria tarefas com topicos padrao."""
    resultado = planejador.executar_planejador()

    assert resultado["sucesso"] is True
    assert resultado["relatorio_usado"] is None
    assert resultado["habilidades_fracas"] == []
    assert resultado["total_tarefas"] == 3
    assert len(resultado["tarefas_criadas"]) == 3

    # Verifica que as tarefas foram criadas na fila
    from src.loop_agent.fila import listar_pendentes

    pendentes = listar_pendentes()
    assert len(pendentes) == 3

    # Limpa as tarefas criadas para nao afetar outros testes
    from src.loop_agent.fila import PENDENTE_DIR

    for arquivo in PENDENTE_DIR.glob("*.json"):
        arquivo.unlink()


def test_executar_planejador_com_relatorio_sem_habilidade(vault_temp):
    """Relatorio sem dados por habilidade: usa topicos padrao."""
    caminho = vault_temp / "2026-12-05_0900_teste.md"
    caminho.write_text(
        "---\ntipo: relatorio-simulado\ndata: 2026-12-05\ntotal: 10\nacertos: 7\n---\n# Relatorio\n## Por Area\n- Matematica: 3/5 (60%)\n",
        encoding="utf-8",
    )

    resultado = planejador.executar_planejador()

    assert resultado["sucesso"] is True
    assert resultado["relatorio_usado"] == str(caminho)
    assert resultado["habilidades_fracas"] == []
    assert resultado["total_tarefas"] == 3

    from src.loop_agent.fila import PENDENTE_DIR

    for arquivo in PENDENTE_DIR.glob("*.json"):
        arquivo.unlink()


def test_executar_planejador_com_relatorio_com_habilidade(vault_temp, monkeypatch):
    """Relatorio com habilidades: cria tarefas para as 3 mais fracas."""
    caminho = vault_temp / "2026-12-05_0900_teste.md"
    caminho.write_text(
        "---\ntipo: relatorio-simulado\ndata: 2026-12-05\ntotal: 10\nacertos: 7\n---\n# Relatorio\n## Por Habilidade\n- Matematica · H01: 8/10 (80%)\n- Matematica · H05: 1/4 (25%)\n- Linguagens · H02: 8/10 (80%)\n- Natureza · H03: 0/5 (0%)\n",
        encoding="utf-8",
    )

    resultado = planejador.executar_planejador()

    assert resultado["sucesso"] is True
    assert resultado["relatorio_usado"] == str(caminho)
    assert len(resultado["habilidades_fracas"]) == 3

    # Deve incluir Natureza H03 (0%), Matematica H05 (25%)
    habilidades = [h["habilidade"] for h in resultado["habilidades_fracas"]]
    assert "H03" in habilidades
    assert "H05" in habilidades

    # Deve ter criado 3 tarefas na fila
    assert resultado["total_tarefas"] == 3

    from src.loop_agent.fila import PENDENTE_DIR

    for arquivo in PENDENTE_DIR.glob("*.json"):
        arquivo.unlink()


def test_tarefa_criada_tem_schema_correto(vault_temp):
    """Tarefa criada tem os campos obrigatorios do schema."""
    caminho = vault_temp / "2026-12-05_0900_teste.md"
    caminho.write_text(
        "---\ntipo: relatorio-simulado\ndata: 2026-12-05\ntotal: 10\nacertos: 7\n---\n# Relatorio\n## Por Habilidade\n- Matematica · H01: 1/4 (25%)\n",
        encoding="utf-8",
    )

    planejador.executar_planejador()

    from src.loop_agent.fila import listar_pendentes

    pendentes = listar_pendentes()
    assert len(pendentes) == 1

    tarefa = pendentes[0]
    assert "id" in tarefa
    assert "titulo" in tarefa
    assert "descricao" in tarefa
    assert "status" in tarefa
    assert tarefa["status"] == "pendente"
    assert "criado_em" in tarefa
    assert "dados" in tarefa
    assert tarefa["dados"]["area"] == "Matematica"
    assert tarefa["dados"]["habilidade"] == "H01"
    assert tarefa["dados"]["origem"] == "planejador"
    assert "meta_aprovadas" in tarefa["dados"]

    from src.loop_agent.fila import PENDENTE_DIR

    for arquivo in PENDENTE_DIR.glob("*.json"):
        arquivo.unlink()
