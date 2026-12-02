"""Testes do modo demonstracao e do onboarding sem banco oficial."""

from __future__ import annotations

import src.cli as cli_mod
import src.quiz as quiz_mod
from src.web import create_app


def _criar_app_demo():
    return create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "teste-demo",
            "ENEM_DEMO": True,
        }
    )


def test_demonstracao_tem_tres_questoes_normalizadas():
    questoes = quiz_mod.carregar_questoes(demo=True)
    assert len(questoes) == 3
    assert {questao["ano"] for questao in questoes} == {quiz_mod.DEMO_ANO}
    assert all(questao["origem"] == "demonstracao" for questao in questoes)
    assert {questao["nivel"] for questao in questoes} == {"facil", "medio"}


def test_estatisticas_do_modo_demo():
    stats = quiz_mod.estatisticas_banco(demo=True)
    assert stats["total"] == 3
    assert stats["anos"] == {quiz_mod.DEMO_ANO: 3}
    assert set(stats["areas"]) == {"Matematica", "Linguagens", "Natureza"}
    assert stats["niveis"]["facil"] == 1
    assert stats["niveis"]["medio"] == 2
    assert stats["com_habilidade"] == 0


def test_interface_abre_com_aviso_de_demonstracao():
    app = _criar_app_demo()
    cliente = app.test_client()

    home = cliente.get("/")
    texto = home.get_data(as_text=True)
    assert home.status_code == 200
    assert "Demonstração" in texto
    assert "3 questões de exemplo" in texto

    novo = cliente.get("/simulado/novo")
    assert novo.status_code == 200
    assert 'value="3"' in novo.get_data(as_text=True)

    contagem = cliente.get("/api/contagem?quantidade=3")
    assert contagem.status_code == 200
    assert contagem.get_json()["total"] == 3


def test_simulado_completo_no_modo_demo():
    app = _criar_app_demo()
    cliente = app.test_client()

    resposta = cliente.post(
        "/simulado/novo",
        data={
            "ano": "",
            "area": "",
            "nivel": "",
            "habilidade": "",
            "quantidade": "3",
            "embaralhar": "0",
        },
    )
    assert resposta.status_code == 302
    sessao_id = resposta.headers["Location"].rsplit("/", 1)[-1]
    sessao = app.extensions["enem_sessoes"].obter(sessao_id)
    assert sessao is not None
    assert sessao.total == 3
    assert all(questao["origem"] == "demonstracao" for questao in sessao.questoes)

    pagina = cliente.get(f"/simulado/{sessao_id}")
    assert pagina.status_code == 200
    assert "Questão" in pagina.get_data(as_text=True)


def test_demo_nao_grava_historico(monkeypatch):
    chamadas = []
    monkeypatch.setattr(
        "src.web.sessoes.Quiz.salvar_historico",
        lambda _self, _questoes_por_id, sessao_id=None: chamadas.append(sessao_id),
    )

    app = _criar_app_demo()
    cliente = app.test_client()
    resposta = cliente.post(
        "/simulado/novo",
        data={
            "ano": "",
            "area": "",
            "nivel": "",
            "habilidade": "",
            "quantidade": "3",
            "embaralhar": "0",
        },
    )
    sessao_id = resposta.headers["Location"].rsplit("/", 1)[-1]
    cliente.post(
        f"/simulado/{sessao_id}/responder",
        data={"alternativa": "A"},
    )
    cliente.post(f"/simulado/{sessao_id}/encerrar")

    assert chamadas == []


def test_geracao_de_ia_bloqueada_no_modo_demo():
    app = _criar_app_demo()
    cliente = app.test_client()

    for rota in ("/gerar", "/geradas"):
        resposta = cliente.get(rota)
        assert resposta.status_code == 302
        assert resposta.headers["Location"].endswith("/")


def test_cli_sem_banco_ensina_a_baixar(monkeypatch, capsys):
    monkeypatch.setattr(cli_mod, "carregar_questoes_quiz", lambda **_: [])
    cli_mod.executar_simulado()
    texto = capsys.readouterr().out
    assert "Nenhuma questao encontrada" in texto
    assert "python -m src.data_enem 2023" in texto
    assert "simulado --demo" in texto
