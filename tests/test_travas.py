"""Testes das travas globais do ciclo (T-014)."""

from __future__ import annotations

import json
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from src.config import BASE_DIR
from src.loop_agent import estado as estado_mod
from src.loop_agent import orquestrador


@pytest.fixture
def ambiente(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """Isola config, estado, eventos, trava e relatorios em tmp_path."""
    config_path = tmp_path / "config.json"
    monkeypatch.setattr(orquestrador, "CONFIG_FILE", config_path)
    monkeypatch.setattr(orquestrador, "VAULT_RELATORIOS", tmp_path / "relatorios")
    monkeypatch.setattr(estado_mod, "DADOS_DIR", tmp_path)
    monkeypatch.setattr(estado_mod, "ESTADO_FILE", tmp_path / "estado.json")
    monkeypatch.setattr(estado_mod, "EVENTOS_FILE", tmp_path / "eventos.jsonl")
    monkeypatch.setattr(estado_mod, "TRAVA_FILE", tmp_path / "loop.lock")
    return SimpleNamespace(tmp_path=tmp_path, config_path=config_path)


def _escrever_config(ambiente: SimpleNamespace, **overrides) -> dict:
    config = {
        "modelo": "fake",
        "meta_aprovadas": 1,
        "max_tentativas_por_tarefa": 10,
        "max_rodadas": 3,
        "sem_progresso_limite": 3,
        "timeout_s": 5,
        "orcamento_chamadas_dia": 100,
        "parar_flag": str(ambiente.tmp_path / "parar.flag"),
    }
    config.update(overrides)
    ambiente.config_path.write_text(
        json.dumps(config, ensure_ascii=False), encoding="utf-8"
    )
    return config


def _questao(topico: str) -> dict:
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


def _gerador_falha(chamadas: list[str], erro: str = "mesmo erro"):
    def fn(topico, area, assunto, chamar_llm_texto_fn, estado):
        chamadas.append(topico)
        return {"sucesso": False, "erro": erro, "questao": None}

    return fn


def _gerador_sucesso(chamadas: list[str] | None = None, ao_gerar=None):
    def fn(topico, area, assunto, chamar_llm_texto_fn, estado):
        if chamadas is not None:
            chamadas.append(topico)
        if ao_gerar is not None:
            ao_gerar()
        return {
            "sucesso": True,
            "erro": None,
            "questao": _questao(topico),
            "_hash": f"hash-{topico}",
        }

    return fn


def _validar_ok(questao, estado, chamar_llm_json, sistema_validador):
    return True, [], "OK"


def _validar_nao_deveria_ser_chamado(questao, estado, chamar_llm_json, sistema_validador):
    raise AssertionError("o validador nao deveria ser chamado depois do parar.flag")


def test_config_canonico_tem_travas():
    config = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))

    assert config["max_rodadas"] == 3
    assert "max_rodadas_por_ciclo" not in config
    assert config["sem_progresso_limite"] == 3
    assert config["orcamento_chamadas_dia"] > 0
    assert config["parar_flag"] == "parar.flag"


def test_config_aceita_nome_antigo_de_rodadas(ambiente):
    ambiente.config_path.write_text(
        json.dumps({"max_rodadas_por_ciclo": 7}), encoding="utf-8"
    )

    config = orquestrador._carregar_config()

    assert config["max_rodadas"] == 7
    assert config["sem_progresso_limite"] == 3


def test_parar_flag_interrompe_antes_da_tentativa(
    ambiente, monkeypatch: pytest.MonkeyPatch
):
    config = _escrever_config(ambiente)
    Path(config["parar_flag"]).write_text("pare", encoding="utf-8")
    chamadas: list[str] = []
    monkeypatch.setattr(
        orquestrador._gerador_mod, "gerar_questao_loop", _gerador_falha(chamadas)
    )

    resultado = orquestrador.orquestrar("topico", max_tentativas=3)

    assert resultado.status == "interrompido"
    assert chamadas == []
    eventos = estado_mod.ler_eventos()
    assert any(
        e["evento"] == "interrompido_por_parar_flag"
        and e.get("etapa") == "antes_da_tentativa"
        for e in eventos
    )


def test_parar_flag_interrompe_entre_etapas(
    ambiente, monkeypatch: pytest.MonkeyPatch
):
    config = _escrever_config(ambiente)
    flag = Path(config["parar_flag"])
    chamadas: list[str] = []

    def criar_flag():
        flag.write_text("pare", encoding="utf-8")

    monkeypatch.setattr(
        orquestrador._gerador_mod,
        "gerar_questao_loop",
        _gerador_sucesso(chamadas, ao_gerar=criar_flag),
    )
    monkeypatch.setattr(orquestrador, "validar_questao", _validar_nao_deveria_ser_chamado)

    resultado = orquestrador.orquestrar("topico", max_tentativas=3)

    assert resultado.status == "interrompido"
    assert len(chamadas) == 1
    eventos = estado_mod.ler_eventos()
    assert any(
        e["evento"] == "interrompido_por_parar_flag" and e.get("etapa") == "apos_geracao"
        for e in eventos
    )


def test_orcamento_diario_persiste_e_para(ambiente, monkeypatch: pytest.MonkeyPatch):
    _escrever_config(
        ambiente, orcamento_chamadas_dia=2, sem_progresso_limite=10
    )
    chamadas: list[str] = []
    monkeypatch.setattr(
        orquestrador._gerador_mod, "gerar_questao_loop", _gerador_falha(chamadas)
    )

    resultado = orquestrador.orquestrar("topico", max_tentativas=10)

    assert len(chamadas) == 2
    assert resultado.status == "interrompido"
    assert "Orcamento diario" in resultado.mensagem

    estado = estado_mod.ler_estado()
    assert estado["orcamento"]["data"] == time.strftime("%Y-%m-%d")
    assert estado["orcamento"]["chamadas"] == 2

    eventos = estado_mod.ler_eventos()
    assert any(e["evento"] == "orcamento_esgotado" for e in eventos)


def test_orcamento_reseta_em_outro_dia(ambiente, monkeypatch: pytest.MonkeyPatch):
    _escrever_config(
        ambiente, orcamento_chamadas_dia=1, sem_progresso_limite=10
    )
    estado_mod.salvar_estado(
        {
            "questoes_aprovadas": [],
            "hashes_vistos": [],
            "orcamento": {"data": "2000-01-01", "chamadas": 99},
        }
    )
    chamadas: list[str] = []
    monkeypatch.setattr(
        orquestrador._gerador_mod, "gerar_questao_loop", _gerador_falha(chamadas)
    )

    resultado = orquestrador.orquestrar("topico", max_tentativas=10)

    assert len(chamadas) == 1
    assert resultado.status == "interrompido"

    estado = estado_mod.ler_estado()
    assert estado["orcamento"]["data"] == time.strftime("%Y-%m-%d")
    assert estado["orcamento"]["chamadas"] == 1


def test_sem_progresso_bloqueia_o_ciclo(ambiente, monkeypatch: pytest.MonkeyPatch):
    _escrever_config(
        ambiente,
        sem_progresso_limite=3,
        max_tentativas_por_tarefa=10,
        orcamento_chamadas_dia=100,
    )
    chamadas: list[str] = []
    monkeypatch.setattr(
        orquestrador._gerador_mod,
        "gerar_questao_loop",
        _gerador_falha(chamadas, erro="falha repetida"),
    )

    resultado = orquestrador.orquestrar("topico", max_tentativas=10)

    assert len(chamadas) == 3
    assert resultado.status == "bloqueado"
    assert "Bloqueado" in resultado.mensagem

    eventos = estado_mod.ler_eventos()
    assert any(
        e["evento"] == "sem_progresso" and e.get("repeticoes") == 3
        for e in eventos
    )


def test_erros_diferentes_nao_bloqueiam(ambiente, monkeypatch: pytest.MonkeyPatch):
    _escrever_config(
        ambiente, sem_progresso_limite=2, orcamento_chamadas_dia=100
    )
    chamadas: list[str] = []

    def alterna_erros(topico, area, assunto, chamar_llm_texto_fn, estado):
        chamadas.append(topico)
        erro = "erro A" if len(chamadas) % 2 else "erro B"
        return {"sucesso": False, "erro": erro, "questao": None}

    monkeypatch.setattr(
        orquestrador._gerador_mod, "gerar_questao_loop", alterna_erros
    )

    resultado = orquestrador.orquestrar("topico", max_tentativas=4)

    assert len(chamadas) == 4
    assert resultado.status == "incompleto"


def test_gerar_varios_topicos_respeita_max_rodadas(
    ambiente, monkeypatch: pytest.MonkeyPatch
):
    _escrever_config(ambiente, max_rodadas=2, orcamento_chamadas_dia=100)
    chamadas: list[str] = []
    monkeypatch.setattr(
        orquestrador._gerador_mod,
        "gerar_questao_loop",
        _gerador_sucesso(chamadas),
    )
    monkeypatch.setattr(orquestrador, "validar_questao", _validar_ok)

    topicos = [
        ("topico-a", "Matematica", "A"),
        ("topico-b", "Matematica", "B"),
        ("topico-c", "Matematica", "C"),
    ]
    resultados = orquestrador.gerar_varios_topicos(topicos)

    assert len(resultados) == 2
    assert chamadas == ["topico-a", "topico-b"]
    assert all(r.status == "concluido" for r in resultados)


def test_gerar_varios_topicos_para_apos_bloqueio(
    ambiente, monkeypatch: pytest.MonkeyPatch
):
    _escrever_config(
        ambiente,
        max_rodadas=3,
        sem_progresso_limite=1,
        orcamento_chamadas_dia=100,
    )
    chamadas: list[str] = []
    monkeypatch.setattr(
        orquestrador._gerador_mod, "gerar_questao_loop", _gerador_falha(chamadas)
    )

    topicos = [
        ("topico-a", "Matematica", "A"),
        ("topico-b", "Matematica", "B"),
        ("topico-c", "Matematica", "C"),
    ]
    resultados = orquestrador.gerar_varios_topicos(topicos)

    assert len(resultados) == 1
    assert resultados[0].status == "bloqueado"
    assert chamadas == ["topico-a"]
