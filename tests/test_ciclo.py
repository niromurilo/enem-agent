"""Testes do ciclo autonomo (T-015a/T-015b)."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

import src.cli as cli
import src.llm_client as llm_client
from src.loop_agent import estado as estado_mod
from src.loop_agent import orquestrador, planejador, simulado
from src.loop_agent.contratos import Resultado


def _questao(topico: str = "topico") -> dict:
    return {
        "id_questao": f"gerada-{topico}",
        "topico": topico,
        "area": "Matematica",
        "assunto": "Aritmetica",
        "enunciado": (
            "Quanto e 2 + 2? Esta e uma questao de teste com tamanho "
            "suficiente para passar na validacao de regras."
        ),
        "alternativa_a": "2",
        "alternativa_b": "3",
        "alternativa_c": "4",
        "alternativa_d": "5",
        "alternativa_e": "6",
        "gabarito": "C",
        "explicacao": "2 + 2 = 4.",
        "origem": "gerada",
        "verificada": "nao",
        "status": "rascunho",
    }


def _argumentos_ciclo() -> SimpleNamespace:
    return SimpleNamespace(
        topico="topico",
        area="Matematica",
        assunto="Aritmetica",
        meta=1,
    )


@pytest.fixture
def ambiente(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """Isola config, estado, trava, relatorios e fila em tmp_path."""
    config_path = tmp_path / "config.json"
    config_path.write_text(
        json.dumps(
            {
                "modelo": "fake",
                "meta_aprovadas": 1,
                "max_tentativas_por_tarefa": 3,
                "max_rodadas": 1,
                "sem_progresso_limite": 3,
                "orcamento_chamadas_dia": 10,
                "parar_flag": str(tmp_path / "parar.flag"),
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(orquestrador, "CONFIG_FILE", config_path)
    monkeypatch.setattr(orquestrador, "VAULT_RELATORIOS", tmp_path / "relatorios")
    monkeypatch.setattr(estado_mod, "DADOS_DIR", tmp_path)
    monkeypatch.setattr(estado_mod, "ESTADO_FILE", tmp_path / "estado.json")
    monkeypatch.setattr(estado_mod, "EVENTOS_FILE", tmp_path / "eventos.jsonl")
    monkeypatch.setattr(estado_mod, "TRAVA_FILE", tmp_path / "loop.lock")
    return SimpleNamespace(tmp_path=tmp_path, config_path=config_path)


def _gerador_falso():
    def fn(topico, area, assunto, chamar_llm_texto_fn, estado):
        return {
            "sucesso": True,
            "erro": None,
            "questao": _questao(topico),
            "_hash": f"hash-{topico}",
        }

    return fn


def _validar_falso(questao, estado, chamar_llm_json, sistema_validador):
    return True, [], "OK"


def test_ciclo_marca_aprovada_auto_e_chama_planejador(monkeypatch, capsys):
    questao = _questao()
    resultado = Resultado(
        tarefa_id="ciclo-teste",
        sucesso=True,
        status="concluido",
        mensagem="1 questao aprovada.",
        questoes_aprovadas=[questao],
    )
    salvos: list[dict] = []
    planejamentos: list[bool] = []

    monkeypatch.setattr(cli, "orquestrar", lambda **_: resultado)
    monkeypatch.setattr(cli, "salvar_questao_gerada", salvos.append)

    def planejar() -> dict:
        planejamentos.append(True)
        return {"total_tarefas": 2, "relatorio_usado": None}

    monkeypatch.setattr(cli, "executar_planejador", planejar)
    monkeypatch.setattr(
        "builtins.input",
        lambda *_: (_ for _ in ()).throw(AssertionError("o ciclo nao deve pedir input")),
    )

    cli._executar_comando_ciclo(_argumentos_ciclo())

    assert len(salvos) == 1
    assert salvos[0]["status"] == "aprovada_auto"
    assert salvos[0]["verificada"] == "nao"
    assert planejamentos == [True]
    saida = capsys.readouterr().out
    assert "aprovada_auto" in saida
    assert "nao entram no simulado" in saida


def test_ciclo_completo_com_modelo_falso(ambiente, monkeypatch):
    """T-015b: ciclo real com modelo falso, sem simulado interativo."""
    monkeypatch.setattr(
        orquestrador._gerador_mod, "gerar_questao_loop", _gerador_falso()
    )
    monkeypatch.setattr(orquestrador, "validar_questao", _validar_falso)

    salvos: list[dict] = []
    planejamentos: list[bool] = []
    monkeypatch.setattr(cli, "salvar_questao_gerada", salvos.append)

    def planejar() -> dict:
        planejamentos.append(True)
        return {"total_tarefas": 1, "relatorio_usado": None}

    monkeypatch.setattr(cli, "executar_planejador", planejar)
    monkeypatch.setattr(
        "builtins.input",
        lambda *_: (_ for _ in ()).throw(AssertionError("o ciclo nao deve pedir input")),
    )

    cli._executar_comando_ciclo(_argumentos_ciclo())

    assert len(salvos) == 1
    assert salvos[0]["status"] == "aprovada_auto"
    assert salvos[0]["verificada"] == "nao"
    assert planejamentos == [True]

    estado = estado_mod.ler_estado()
    assert estado["questoes_aprovadas"][0]["status"] == "validada_auto"

    relatorios = list((ambiente.tmp_path / "relatorios").glob("*.md"))
    assert len(relatorios) == 1
    assert "tipo: relatorio-geracao" in relatorios[0].read_text(encoding="utf-8")


def test_parar_flag_interrompe_o_ciclo(ambiente, monkeypatch):
    """T-015b: parar.flag interrompe o ciclo antes de gerar ou planejar."""
    flag = Path(json.loads(ambiente.config_path.read_text(encoding="utf-8"))["parar_flag"])
    flag.write_text("pare", encoding="utf-8")

    salvos: list[dict] = []
    planejamentos: list[bool] = []
    monkeypatch.setattr(
        orquestrador._gerador_mod,
        "gerar_questao_loop",
        lambda **_: (_ for _ in ()).throw(
            AssertionError("o gerador nao deveria ser chamado com parar.flag")
        ),
    )
    monkeypatch.setattr(cli, "salvar_questao_gerada", salvos.append)

    def planejar() -> dict:
        planejamentos.append(True)
        return {"total_tarefas": 0}

    monkeypatch.setattr(cli, "executar_planejador", planejar)

    with pytest.raises(SystemExit) as excinfo:
        cli._executar_comando_ciclo(_argumentos_ciclo())

    assert excinfo.value.code == 1
    assert salvos == []
    assert planejamentos == []


def test_aprovada_auto_nao_entra_no_simulado(tmp_path, monkeypatch):
    arquivo = tmp_path / "questoes_geradas.json"
    monkeypatch.setattr(simulado, "QUESTOES_GERADAS_FILE", arquivo)
    arquivo.write_text(
        json.dumps(
            [
                {
                    **_questao("auto"),
                    "status": "aprovada_auto",
                    "verificada": "nao",
                },
                {
                    **_questao("humana"),
                    "status": "aprovada_humana",
                    "verificada": "sim",
                },
            ]
        ),
        encoding="utf-8",
    )

    aprovadas = simulado._carregar_questoes_aprovadas_humana()

    assert [q["id_questao"] for q in aprovadas] == ["gerada-humana"]


def test_salvar_questao_gerada_atualiza_sem_duplicar(tmp_path, monkeypatch):
    monkeypatch.setattr(llm_client, "GERACOES_DIR", tmp_path)
    monkeypatch.setattr(
        llm_client, "QUESTOES_GERADAS_FILE", tmp_path / "questoes_geradas.json"
    )

    llm_client.salvar_questao_gerada(_questao("g1"))
    atualizada = {**_questao("g1"), "status": "aprovada_humana", "verificada": "sim"}
    llm_client.salvar_questao_gerada(atualizada)

    questoes = llm_client.listar_questoes_geradas()
    assert len(questoes) == 1
    assert questoes[0]["status"] == "aprovada_humana"


def test_planejador_ignora_relatorio_de_geracao(tmp_path, monkeypatch):
    monkeypatch.setattr(planejador, "VAULT_RELATORIOS", tmp_path)
    simulado_md = tmp_path / "2026-12-05_0900_simulado.md"
    simulado_md.write_text(
        "---\ntipo: relatorio-simulado\n---\n# Simulado\n", encoding="utf-8"
    )
    geracao_md = tmp_path / "2026-12-05_1000_geracao.md"
    geracao_md.write_text(
        "---\ntipo: relatorio-geracao\n---\n# Geracao\n", encoding="utf-8"
    )

    assert planejador._listar_relatorios() == [simulado_md]
