"""Testes da evolucao no historico de simulados."""

from __future__ import annotations

import json

import pytest

import src.quiz as quiz_mod
from src.web import create_app
from src.web.historico import montar_evolucao


def _sessao(
    id_: str,
    data: str,
    percentual: object,
    acertos: int,
    total: int,
    areas: dict,
    origem: str = "web",
) -> dict:
    return {
        "id": id_,
        "data": data,
        "data_formatada": f"data {id_}",
        "percentual": percentual,
        "acertos": acertos,
        "total": total,
        "areas": areas,
        "origem": origem,
    }


def _area(total: int, acertos: int) -> dict:
    return {"total": total, "acertos": acertos}


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setattr(quiz_mod, "HISTORICO_FILE", tmp_path / "historico.jsonl")
    return create_app({"TESTING": True, "SECRET_KEY": "teste"})


def _escrever_historico(dados: list[tuple[str, str, list[tuple[bool, str]]]]) -> None:
    registros = []
    for sessao_id, data, resultados in dados:
        for correto, area in resultados:
            registros.append(
                json.dumps(
                    {
                        "sessao_id": sessao_id,
                        "data": data,
                        "correto": correto,
                        "area": area,
                        "tempo_s": 30,
                    },
                    ensure_ascii=False,
                )
            )
    quiz_mod.HISTORICO_FILE.write_text(
        "\n".join(registros) + "\n",
        encoding="utf-8",
    )


def test_montar_evolucao_ordena_e_compara():
    sessoes = [
        _sessao(
            "s3",
            "2026-12-08T10:00:00",
            80.0,
            4,
            5,
            {"Matemática": _area(5, 4)},
        ),
        _sessao(
            "s2",
            "2026-12-07T10:00:00",
            60.0,
            3,
            5,
            {
                "Matemática": _area(5, 2),
                "Linguagens": _area(4, 4),
            },
        ),
        _sessao("s1", "2026-12-06T10:00:00", 40.0, 2, 5, {}),
    ]

    evolucao = montar_evolucao(sessoes)

    assert [ponto["id"] for ponto in evolucao["serie"]] == ["s1", "s2", "s3"]
    assert evolucao["serie"][0]["data"] == "06/12"
    assert evolucao["ultimo"]["percentual"] == 80.0
    assert evolucao["anterior"]["percentual"] == 60.0
    assert evolucao["delta"] == 20.0
    assert evolucao["total"] == 3
    assert evolucao["streak"] == 2

    por_area = {item["area"]: item for item in evolucao["por_area"]}
    assert por_area["Matemática"]["atual"] == 80.0
    assert por_area["Matemática"]["anterior"] == 40.0
    assert por_area["Matemática"]["delta"] == 40.0
    assert por_area["Linguagens"]["atual"] is None
    assert por_area["Linguagens"]["delta"] is None


def test_montar_evolucao_com_uma_sessao():
    sessoes = [
        _sessao(
            "s1",
            "2026-12-08T10:00:00",
            50.0,
            1,
            2,
            {"Matemática": _area(2, 1)},
        )
    ]

    evolucao = montar_evolucao(sessoes)

    assert len(evolucao["serie"]) == 1
    assert evolucao["ultimo"]["id"] == "s1"
    assert evolucao["anterior"] is None
    assert evolucao["delta"] is None
    assert evolucao["por_area"] == []
    assert evolucao["streak"] == 0


def test_montar_evolucao_vazia():
    evolucao = montar_evolucao([])

    assert evolucao["serie"] == []
    assert evolucao["ultimo"] is None
    assert evolucao["anterior"] is None
    assert evolucao["delta"] is None
    assert evolucao["por_area"] == []
    assert evolucao["streak"] == 0
    assert evolucao["total"] == 0


def test_montar_evolucao_limita_a_dez_simulados():
    sessoes = [
        _sessao(
            f"s{indice}",
            f"2026-12-{indice:02d}T10:00:00",
            50.0,
            1,
            2,
            {},
        )
        for indice in range(12, 0, -1)
    ]

    evolucao = montar_evolucao(sessoes)

    assert len(evolucao["serie"]) == 10
    assert evolucao["serie"][0]["id"] == "s3"
    assert evolucao["serie"][-1]["id"] == "s12"


def test_montar_evolucao_tolera_percentual_invalido():
    sessoes = [
        _sessao("s1", "data-invalida", "invalido", 0, 0, {}),
    ]

    evolucao = montar_evolucao(sessoes)

    assert evolucao["ultimo"]["percentual"] == 0.0
    assert evolucao["serie"][0]["data"] == "—"
    assert evolucao["streak"] == 0


def test_rota_historico_mostra_evolucao(app):
    _escrever_historico(
        [
            ("s1", "2026-12-01T10:00:00", [(True, "Matemática"), (False, "Matemática")]),
            ("s2", "2026-12-04T10:00:00", [(True, "Matemática"), (False, "Matemática")]),
            (
                "s3",
                "2026-12-06T10:00:00",
                [
                    (True, "Matemática"),
                    (False, "Matemática"),
                    (True, "Linguagens"),
                    (True, "Linguagens"),
                ],
            ),
            (
                "s4",
                "2026-12-08T10:00:00",
                [(True, "Matemática"), (True, "Linguagens")],
            ),
        ]
    )

    resposta = app.test_client().get("/historico")
    texto = resposta.get_data(as_text=True)

    assert resposta.status_code == 200
    assert "Últimos simulados" in texto
    assert "25,0 p.p. vs anterior" in texto
    assert "Variação por área" in texto
    assert "50,0 p.p." in texto
    assert "↑" in texto
    assert "2 simulados seguidos com 60% ou mais" in texto
    assert "01/12" in texto
    assert "08/12" in texto
    for sessao_id in ("s1", "s2", "s3", "s4"):
        assert f"/historico/{sessao_id}" in texto


def test_rota_historico_com_uma_sessao_avisa(app):
    _escrever_historico(
        [("s1", "2026-12-08T10:00:00", [(True, "Matemática"), (False, "Matemática")])]
    )

    resposta = app.test_client().get("/historico")
    texto = resposta.get_data(as_text=True)

    assert resposta.status_code == 200
    assert "no último simulado" in texto
    assert "Faça mais um simulado para comparar" in texto
    assert "Variação por área" not in texto
    assert "Ver relatório" in texto


def test_rota_historico_vazio(app):
    resposta = app.test_client().get("/historico")
    texto = resposta.get_data(as_text=True)

    assert resposta.status_code == 200
    assert "Nenhum simulado no histórico ainda" in texto
    assert "Faça pelo menos dois" in texto
    assert "Últimos simulados" not in texto
    assert "Variação por área" not in texto
