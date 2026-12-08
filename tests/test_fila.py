"""Testes para a fila de tarefas com travas (T-011)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.loop_agent import fila


@pytest.fixture
def fila_temp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Aponta a fila para um diretorio temporario."""
    fila_dir = tmp_path / "data" / "fila"
    monkeypatch.setattr(fila, "BASE_DIR", tmp_path)
    monkeypatch.setattr(fila, "FILA_DIR", fila_dir)
    monkeypatch.setattr(fila, "PENDENTE_DIR", fila_dir / "pendente")
    monkeypatch.setattr(fila, "EM_ANDAMENTO_DIR", fila_dir / "em_andamento")
    monkeypatch.setattr(fila, "CONCLUIDO_DIR", fila_dir / "concluido")
    monkeypatch.setattr(fila, "FALHOU_DIR", fila_dir / "falhou")
    monkeypatch.setattr(fila, "TRAVA_FILE", tmp_path / "data" / "fila.lock")
    fila._inicializar_pastas()
    return fila_dir


def test_criar_e_listar_pendentes(fila_temp):
    id1 = fila.criar_tarefa("Tarefa 1", "Descricao 1")
    id2 = fila.criar_tarefa("Tarefa 2", "Descricao 2")

    pendentes = fila.listar_pendentes()
    assert len(pendentes) == 2
    ids = [t["id"] for t in pendentes]
    assert id1 in ids
    assert id2 in ids
    for t in pendentes:
        assert t["status"] == "pendente"


def test_pegar_tarefa_move_para_em_andamento(fila_temp):
    id_tarefa = fila.criar_tarefa("Tarefa X", "Descricao X")

    tarefa = fila.pegar_tarefa()
    assert tarefa is not None
    assert tarefa["id"] == id_tarefa
    assert tarefa["status"] == "em_andamento"
    assert tarefa["iniciado_em"] is not None

    # Nao deve ficar mais em pendente
    pendentes = fila.listar_pendentes()
    assert len(pendentes) == 0


def test_pegar_tarefa_sem_pendentes_retorna_none(fila_temp):
    assert fila.pegar_tarefa() is None


def test_json_corrompido_nao_vira_tarefa_fantasma(fila_temp):
    (fila_temp / "pendente" / "quebrado.json").write_text(
        "{nao-e-json", encoding="utf-8"
    )

    assert fila.listar_pendentes() == []
    assert fila.pegar_tarefa() is None


def test_concluir_tarefa_corrompida_nao_apaga_arquivo(fila_temp):
    caminho = fila_temp / "em_andamento" / "quebrada.json"
    caminho.write_text("{nao-e-json", encoding="utf-8")

    assert fila.concluir_tarefa("quebrada") is False
    assert caminho.exists()


def test_nao_pega_duas_tarefas_simultaneamente(fila_temp):
    fila.criar_tarefa("A", "Desc A")
    fila.criar_tarefa("B", "Desc B")

    primeira = fila.pegar_tarefa()
    assert primeira is not None

    # Enquanto houver uma em andamento, nao pega outra
    segunda = fila.pegar_tarefa()
    assert segunda is None


def test_concluir_tarefa_move_para_concluido(fila_temp):
    id_tarefa = fila.criar_tarefa("Tarefa C", "Desc C")
    fila.pegar_tarefa()

    assert fila.concluir_tarefa(id_tarefa, resultado={"ok": True})

    concluidos = list((fila_temp / "concluido").glob("*.json"))
    assert len(concluidos) == 1

    em_andamento = list((fila_temp / "em_andamento").glob("*.json"))
    assert len(em_andamento) == 0


def test_concluir_tarefa_inexistente_retorna_falso(fila_temp):
    assert not fila.concluir_tarefa("id-inexistente")


def test_falhar_tarefa_move_para_falhou(fila_temp):
    id_tarefa = fila.criar_tarefa("Tarefa F", "Desc F")
    fila.pegar_tarefa()

    assert fila.falhar_tarefa(id_tarefa, erro="erro de teste")

    falhados = list((fila_temp / "falhou").glob("*.json"))
    assert len(falhados) == 1

    conteudo = json.loads(falhados[0].read_text(encoding="utf-8"))
    assert conteudo["erro"] == "erro de teste"


def test_contar_por_status(fila_temp):
    fila.criar_tarefa("P1", "Desc P1")
    fila.criar_tarefa("P2", "Desc P2")
    fila.pegar_tarefa()  # uma vai para em_andamento
    fila.concluir_tarefa("concluido-inexistente")  # nao faz nada

    contagem = fila.contar_por_status()
    assert contagem["pendente"] == 1
    assert contagem["em_andamento"] == 1
    assert contagem["concluido"] == 0
    assert contagem["falhou"] == 0


def test_limpar_em_andamento_antigo_reenfileira(fila_temp):
    id_tarefa = fila.criar_tarefa("Antiga", "Desc antiga")
    fila.pegar_tarefa()

    # Forca a tarefa a ser antiga alterando o arquivo diretamente
    caminho = fila_temp / "em_andamento" / f"{id_tarefa}.json"
    tarefa = json.loads(caminho.read_text(encoding="utf-8"))
    tarefa["iniciado_em"] = 0  # tempo antigo
    caminho.write_text(json.dumps(tarefa), encoding="utf-8")

    reenfileiradas = fila.limpar_em_andamento_antigo(maximo_segundos=1)
    assert reenfileiradas == 1

    pendentes = fila.listar_pendentes()
    assert len(pendentes) == 1
    assert pendentes[0]["id"] == id_tarefa
    assert pendentes[0]["status"] == "pendente"
