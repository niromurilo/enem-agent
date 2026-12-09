"""Testes da avaliacao de acerto de gabarito (sem chamar modelos)."""

from __future__ import annotations

import pytest

from evals.avaliar_acerto import (
    _ler_registros,
    _slug,
    agregar,
    embaralhar_alternativas,
    extrair_letra,
    montar_prompt,
    selecionar_questoes,
)


def _questao(**alteracoes):
    base = {
        "id_questao": "2020-1",
        "ano": 2020,
        "area": "Matematica",
        "numero": 1,
        "enunciado": "Um texto base sobre porcentagem.",
        "comando_questao": "Qual e o valor final?",
        "alternativa_a": "R$ 100,00",
        "alternativa_b": "R$ 110,00",
        "alternativa_c": "R$ 120,00",
        "alternativa_d": "R$ 130,00",
        "alternativa_e": "R$ 140,00",
        "gabarito": "C",
    }
    base.update(alteracoes)
    return base


@pytest.mark.parametrize(
    ("resposta", "esperado"),
    [
        ("C", "C"),
        ("(C)", "C"),
        ("C) R$ 120,00", "C"),
        ("c.", "C"),
        ("Alternativa C", "C"),
        ("Alternativa escolhida: C", "C"),
        ("**Alternativa escolhida:** D", "D"),
        ("A alternativa escolhida é B.", "B"),
        ("A alternativa correta é a letra E.", "E"),
        ("A resposta correta é a letra D.", "D"),
        ("A resposta é C.", "C"),
        ("Resposta: E", "E"),
        ("Letra: a", "A"),
        ("B\n\nPorque a alternativa B e a unica correta.", "B"),
        ("```\nB\n```", "B"),
    ],
)
def test_extrair_letra_aceita_formatos_comuns(resposta, esperado):
    assert extrair_letra(resposta) == esperado


@pytest.mark.parametrize(
    "resposta",
    [
        "",
        "Nao sei.",
        "As alternativas A e B estao incorretas.",
        "A resposta correta nao e A, e C.",
        "A questao fala sobre porcentagem e juros.",
    ],
)
def test_extrair_letra_devolve_none_quando_ambiguo(resposta):
    assert extrair_letra(resposta) is None


def test_extrair_letra_reconhece_texto_integral_da_alternativa():
    alternativas = {
        "A": "R$ 100,00",
        "B": "R$ 110,00",
        "C": "R$ 120,00",
        "D": "R$ 130,00",
        "E": "R$ 140,00",
    }

    assert extrair_letra("R$ 120,00", alternativas) == "C"


def test_embaralhar_preserva_alternativas_e_remaps_gabarito():
    questao = _questao()
    originais = {
        letra: questao[f"alternativa_{letra.lower()}"] for letra in "ABCDE"
    }

    for seed in (1, 42, 2026):
        novas, novo_gabarito = embaralhar_alternativas(questao, seed)
        assert set(novas.values()) == set(originais.values())
        assert len(novas) == 5
        assert novas[novo_gabarito] == originais["C"]


def test_selecionar_questoes_e_deterministica():
    questoes = [
        _questao(id_questao=f"2020-{numero}", numero=numero) for numero in range(1, 11)
    ]

    primeira = selecionar_questoes(questoes, 3, seed=42)
    segunda = selecionar_questoes(questoes, 3, seed=42)

    assert [q["id_questao"] for q in primeira] == [q["id_questao"] for q in segunda]
    assert len(primeira) == 3
    assert all(q in questoes for q in primeira)


def test_selecionar_questoes_equilibra_areas():
    questoes = []
    for area in ("Matematica", "Linguagens", "Natureza", "Humanas"):
        for numero in range(1, 4):
            questoes.append(
                _questao(
                    id_questao=f"{area}-{numero}",
                    area=area,
                    numero=numero,
                )
            )

    selecionadas = selecionar_questoes(questoes, 4, seed=42)

    assert len({q["area"] for q in selecionadas}) == 4


def test_montar_prompt_inclui_enunciado_comando_e_alternativas():
    questao = _questao()
    alternativas = {
        letra: questao[f"alternativa_{letra.lower()}"] for letra in "ABCDE"
    }

    prompt = montar_prompt(questao, alternativas)

    assert "Um texto base sobre porcentagem." in prompt
    assert "Qual e o valor final?" in prompt
    assert "A) R$ 100,00" in prompt
    assert "E) R$ 140,00" in prompt
    assert "Responda apenas com a letra" in prompt


def test_montar_prompt_formato_livre_pede_o_formato_do_sistema():
    questao = _questao()
    alternativas = {
        letra: questao[f"alternativa_{letra.lower()}"] for letra in "ABCDE"
    }

    prompt = montar_prompt(questao, alternativas, pedir_apenas_letra=False)

    assert "Responda apenas com a letra" not in prompt
    assert "formato de saída pedido nas instruções do sistema" in prompt


def test_agregar_calcula_acuracia_e_separa_falhas():
    registros = [
        {
            "id_questao": "1",
            "area": "Matematica",
            "ano": 2020,
            "correto": True,
            "letra": "C",
            "tempo_s": 10.0,
        },
        {
            "id_questao": "2",
            "area": "Matematica",
            "ano": 2020,
            "correto": False,
            "letra": "A",
            "tempo_s": 20.0,
        },
        {
            "id_questao": "3",
            "area": "Linguagens",
            "ano": 2021,
            "correto": False,
            "letra": None,
            "tempo_s": 30.0,
        },
        {
            "id_questao": "4",
            "area": "Linguagens",
            "ano": 2021,
            "correto": False,
            "letra": None,
            "erro": "timeout",
            "tempo_s": 40.0,
        },
    ]

    resumo = agregar(registros)

    assert resumo["total"] == 4
    assert resumo["acertos"] == 1
    assert resumo["erros"] == 1
    assert resumo["sem_letra"] == 1
    assert resumo["falhas_tecnicas"] == 1
    assert resumo["respondidas"] == 2
    assert resumo["acuracia"] == 0.25
    assert resumo["acuracia_respondidas"] == 0.5
    assert resumo["taxa_resposta"] == 0.5
    assert resumo["acuracia_ic95"][0] <= 0.25 <= resumo["acuracia_ic95"][1]
    assert resumo["por_area"]["Matematica"]["acertos"] == 1
    assert resumo["por_ano"]["2021"]["total"] == 2


def test_ler_registros_ignora_linhas_invalidas(tmp_path):
    caminho = tmp_path / "progresso.jsonl"
    caminho.write_text(
        '{"id_questao": "1", "correto": true}\n'
        "linha invalida\n"
        '{"id_questao": "2", "correto": false}\n',
        encoding="utf-8",
    )

    registros = _ler_registros(caminho)

    assert set(registros) == {"1", "2"}
    assert registros["1"]["correto"] is True


def test_slug_gera_nome_seguro():
    assert _slug("nvidia/nemotron:free") == "nvidia-nemotron-free"
    assert _slug(None) == "modelo"
