"""Testes do módulo de revisão (revisao.py) e integração com o relatório."""

from __future__ import annotations

import json

import pytest

import src.quiz as quiz_mod
from src.web import create_app
from src.web.revisao import indice_de_questoes, montar_revisao

# Fixtures iguais às de test_web.py
QUESTOES = [
    {
        "id_questao": "q1",
        "ano": 2023,
        "numero": 1,
        "area": "Matematica",
        "assunto": "Porcentagem",
        "nivel": "facil",
        "habilidade": "1",
        "enunciado": "Quanto é 10% de 200?",
        "alternativa_a": "10",
        "alternativa_b": "20",
        "alternativa_c": "30",
        "alternativa_d": "40",
        "alternativa_e": "50",
        "gabarito": "B",
        "explicacao": "10% de 200 é 20.",
        "tem_imagem": False,
        "imagens": [],
    },
    {
        "id_questao": "q2",
        "ano": 2023,
        "numero": 2,
        "area": "Matematica",
        "assunto": "Geometria",
        "nivel": "medio",
        "habilidade": "2",
        "enunciado": "Qual é a área de um quadrado de lado 3?",
        "alternativa_a": "6",
        "alternativa_b": "9",
        "alternativa_c": "12",
        "alternativa_d": "15",
        "alternativa_e": "18",
        "gabarito": "B",
        "explicacao": "Área = lado² = 9.",
        "tem_imagem": False,
        "imagens": [],
    },
    {
        "id_questao": "q3",
        "ano": 2023,
        "numero": 3,
        "area": "Humanas",
        "assunto": "Historia",
        "nivel": "dificil",
        "habilidade": "3",
        "enunciado": "Questão de história.",
        "alternativa_a": "A",
        "alternativa_b": "B",
        "alternativa_c": "C",
        "alternativa_d": "D",
        "alternativa_e": "E",
        "gabarito": "C",
        "explicacao": "",
        "tem_imagem": False,
        "imagens": [],
    },
]


@pytest.fixture
def app(tmp_path, monkeypatch):
    processed = tmp_path / "processed"
    processed.mkdir()
    (processed / "questoes_2023.json").write_text(
        json.dumps(QUESTOES, ensure_ascii=False), encoding="utf-8"
    )
    user = tmp_path / "user"
    user.mkdir()

    monkeypatch.setattr(quiz_mod, "PROCESSED_DIR", processed)
    monkeypatch.setattr(quiz_mod, "USER_DIR", user)
    monkeypatch.setattr(quiz_mod, "HISTORICO_DIR", user)
    monkeypatch.setattr(quiz_mod, "HISTORICO_FILE", user / "historico.jsonl")
    monkeypatch.setattr(quiz_mod, "QUESTOES_GERADAS_FILE", user / "questoes_geradas.json")

    aplicacao = create_app({"TESTING": True, "SECRET_KEY": "teste"})
    return aplicacao


@pytest.fixture
def cliente(app):
    return app.test_client()


# ---------------------------------------------------------------------------
# Testes unitários de montar_revisao
# ---------------------------------------------------------------------------


def test_montar_revisao_acerto_e_erro():
    """Testa montar_revisao com duas respostas: uma acerto, uma erro."""
    questoes_por_id = {q["id_questao"]: q for q in QUESTOES}

    respostas = [
        {
            "id_questao": "q1",
            "resposta_usuario": "B",
            "gabarito": "B",
            "acertou": True,
            "tipo_erro": None,
            "tempo_s": 30.5,
        },
        {
            "id_questao": "q2",
            "resposta_usuario": "A",
            "gabarito": "B",
            "acertou": False,
            "tipo_erro": "calculo",
            "tempo_s": 45.2,
        },
    ]

    revisao = montar_revisao(respostas, questoes_por_id)

    assert len(revisao) == 2

    # Primeira: acerto
    item1 = revisao[0]
    assert item1["numero"] == 1
    assert item1["id_questao"] == "q1"
    assert item1["acertou"] is True
    assert item1["resposta_usuario"] == "B"
    assert item1["gabarito"] == "B"
    assert item1["tipo_erro"] is None
    assert item1["rotulo_tipo_erro"] == "Não informado"
    assert item1["tempo_s"] == 30.5
    assert item1["encontrada"] is True
    assert item1["area"] == "Matematica"
    assert item1["nivel"] == "facil"
    assert item1["habilidade"] == "1"
    assert item1["enunciado"] == "Quanto é 10% de 200?"
    assert item1["explicacao"] == "10% de 200 é 20."
    assert len(item1["alternativas"]) == 5
    # Gabarito marcado
    alt_b = next(a for a in item1["alternativas"] if a["letra"] == "B")
    assert alt_b["correta"] is True
    # Resposta do usuário marcada
    assert alt_b["letra"] == item1["resposta_usuario"]

    # Segunda: erro
    item2 = revisao[1]
    assert item2["numero"] == 2
    assert item2["id_questao"] == "q2"
    assert item2["acertou"] is False
    assert item2["resposta_usuario"] == "A"
    assert item2["gabarito"] == "B"
    assert item2["tipo_erro"] == "calculo"
    assert item2["rotulo_tipo_erro"] == "Cálculo"
    assert item2["tempo_s"] == 45.2
    assert item2["encontrada"] is True
    assert item2["explicacao"] == "Área = lado² = 9."


def test_montar_revisao_questao_ausente():
    """Testa montar_revisao com questão que não existe no banco."""
    questoes_por_id = {q["id_questao"]: q for q in QUESTOES}

    respostas = [
        {
            "id_questao": "q999",
            "resposta_usuario": "A",
            "gabarito": "B",
            "acertou": False,
            "tipo_erro": "conhecimento",
            "tempo_s": 10.0,
        }
    ]

    revisao = montar_revisao(respostas, questoes_por_id)

    assert len(revisao) == 1
    item = revisao[0]
    assert item["id_questao"] == "q999"
    assert item["encontrada"] is False
    assert item["enunciado"] == ""
    assert item["alternativas"] == []
    assert item["explicacao"] == ""
    assert item["area"] is None
    assert item["nivel"] is None
    assert item["habilidade"] is None
    assert item["rotulo_tipo_erro"] == "Conhecimento"


def test_indice_de_questoes_cache(app):
    """Testa que indice_de_questoes carrega e cacheia corretamente."""
    with app.app_context():
        # Primeira chamada
        idx1 = indice_de_questoes(demo=False)
        # Segunda chamada (deve vir do cache)
        idx2 = indice_de_questoes(demo=False)

        assert idx1 is idx2  # mesmo objeto (lru_cache)
        assert "q1" in idx1
        assert "q2" in idx1
        assert "q3" in idx1
        assert idx1["q1"]["area"] == "Matematica"


# ---------------------------------------------------------------------------
# Testes de integração: relatório ao vivo
# ---------------------------------------------------------------------------


def test_relatorio_ao_vivo_com_revisao(app, cliente):
    """Testa que o relatório ao vivo inclui a seção de revisão com enunciado, gabarito, explicação."""
    resposta = cliente.post(
        "/simulado/novo",
        data={"ano": "2023", "area": "", "nivel": "", "habilidade": "", "quantidade": "2", "embaralhar": "0"},
    )
    assert resposta.status_code == 302
    sessao_id = resposta.headers["Location"].rsplit("/", 1)[-1]

    # Responder primeira questão (acertar)
    with app.app_context():
        sessao = app.extensions["enem_sessoes"].obter(sessao_id)
        primeira = sessao.questoes[0]
    cliente.post(
        f"/simulado/{sessao_id}/responder",
        data={"alternativa": primeira["gabarito"]},
        follow_redirects=True,
    )

    # Avançar para a segunda questão
    cliente.post(
        f"/simulado/{sessao_id}/proxima",
        follow_redirects=True,
    )

    # Responder segunda questão (errar + classificar erro)
    with app.app_context():
        sessao = app.extensions["enem_sessoes"].obter(sessao_id)
        segunda = sessao.questoes[1]
    errada = next(letra for letra in "ABCDE" if letra != segunda["gabarito"])
    cliente.post(
        f"/simulado/{sessao_id}/responder",
        data={"alternativa": errada},
        follow_redirects=True,
    )
    cliente.post(
        f"/simulado/{sessao_id}/erro",
        data={"tipo": "calculo"},
        follow_redirects=False,
    )

    # Acessar relatório
    relatorio = cliente.get(f"/simulado/{sessao_id}/relatorio")
    assert relatorio.status_code == 200
    texto = relatorio.get_data(as_text=True)

    # Verificar seção de revisão
    assert "Revisar questões" in texto
    assert "2 de 2 questão" in texto or "2 de 2 questões" in texto

    # Enunciados
    assert "Quanto é 10% de 200?" in texto
    assert "Qual é a área de um quadrado de lado 3?" in texto

    # Gabaritos (selos)
    assert "Gabarito" in texto
    assert "Sua resposta" in texto

    # Explicação
    assert "10% de 200 é 20" in texto
    assert "Área = lado² = 9" in texto

    # Tipo de erro
    assert "Cálculo" in texto


# ---------------------------------------------------------------------------
# Testes de integração: relatório do histórico
# ---------------------------------------------------------------------------


def test_relatorio_historico_reconstroi_do_banco(app, cliente):
    """Testa que o relatório do histórico reconstrói a revisão pelo banco."""
    resposta = cliente.post(
        "/simulado/novo",
        data={"ano": "2023", "area": "", "nivel": "", "habilidade": "", "quantidade": "2", "embaralhar": "0"},
    )
    assert resposta.status_code == 302
    sessao_id = resposta.headers["Location"].rsplit("/", 1)[-1]

    with app.app_context():
        sessao = app.extensions["enem_sessoes"].obter(sessao_id)
        primeira = sessao.questoes[0]

    cliente.post(
        f"/simulado/{sessao_id}/responder",
        data={"alternativa": primeira["gabarito"]},
        follow_redirects=True,
    )
    cliente.post(f"/simulado/{sessao_id}/encerrar", follow_redirects=True)

    # Acessar relatório do histórico
    historico = cliente.get(f"/historico/{sessao_id}")
    assert historico.status_code == 200
    texto = historico.get_data(as_text=True)

    assert "Revisar questões" in texto
    assert "Quanto é 10% de 200?" in texto
    assert "Gabarito" in texto
    assert "Sua resposta" in texto


# ---------------------------------------------------------------------------
# Testes: questão ausente no banco (status 200, aviso exibido)
# ---------------------------------------------------------------------------


def test_relatorio_historico_questao_ausente_mostra_aviso(app, cliente):
    """Testa que questão ausente no banco mostra aviso e não quebra a página (200)."""
    # Escrever histórico manual com id_questao que não existe no banco
    import src.quiz as quiz_mod

    with app.app_context():
        quiz_mod.HISTORICO_FILE.write_text(
            json.dumps(
                {
                    "sessao_id": "s-ausente",
                    "id_questao": "q-inexistente",
                    "data": "2026-01-01T10:00:00",
                    "correto": False,
                    "tempo_s": 5.0,
                    "area": "Matematica",
                    "nivel": "facil",
                    "habilidade": "1",
                    "tipo_erro": "conhecimento",
                },
                ensure_ascii=False,
            )
            + "\n",
            encoding="utf-8",
        )

    resposta = cliente.get("/historico/s-ausente")
    assert resposta.status_code == 200
    texto = resposta.get_data(as_text=True)

    assert "Revisar questões" in texto
    assert "Questão não está mais no banco local" in texto
    assert "q-inexistente" in texto
    assert "Conhecimento" in texto  # rotulo_tipo_erro


def test_relatorio_ao_vivo_questao_ausente_mostra_aviso(app, cliente):
    """Testa que se a sessão tem resposta com id_questao que não está nas questões da sessão, o relatório ao vivo mostra aviso."""
    # Criar simulado normal
    resposta = cliente.post(
        "/simulado/novo",
        data={"ano": "2023", "area": "", "nivel": "", "habilidade": "", "quantidade": "1", "embaralhar": "0"},
    )
    assert resposta.status_code == 302
    sessao_id = resposta.headers["Location"].rsplit("/", 1)[-1]

    # Manipular a sessão: responder normalmente, depois trocar o id_questao da resposta
    # para um que não existe nas questões da sessão
    with app.app_context():
        store = app.extensions["enem_sessoes"]
        sessao = store.obter(sessao_id)
        questao_original = sessao.questoes[0]
        # Responder a questão original
        acertou = store.responder(sessao, questao_original["gabarito"])
        assert acertou
        # Avançar e finalizar (só tem 1 questão)
        store.avancar(sessao)
        assert sessao.estado == "finalizada"
        # Agora trocar o id_questao da resposta para simular questão que sumiu
        sessao.respostas[0]["id_questao"] = "q-inexistente"

    relatorio = cliente.get(f"/simulado/{sessao_id}/relatorio")
    assert relatorio.status_code == 200
    texto = relatorio.get_data(as_text=True)

    assert "Questão não está mais no banco local" in texto
