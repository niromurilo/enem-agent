"""Testes de retomada de simulado (persistencia e cookie auxiliar)."""

from __future__ import annotations

import json
import time
from datetime import datetime, timedelta

import pytest

import src.quiz as quiz_mod
import src.web.sessoes as sessoes_mod
from src.web import create_app

QUESTOES = [
    {
        "id_questao": "q1",
        "ano": 2023,
        "numero": 1,
        "area": "Matematica",
        "assunto": "Porcentagem",
        "nivel": "facil",
        "habilidade": "1",
        "enunciado": "Quanto e 10% de 200?",
        "alternativa_a": "10",
        "alternativa_b": "20",
        "alternativa_c": "30",
        "alternativa_d": "40",
        "alternativa_e": "50",
        "gabarito": "B",
        "explicacao": "10% de 200 e 20.",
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
        "enunciado": "Qual e a area de um quadrado de lado 3?",
        "alternativa_a": "6",
        "alternativa_b": "9",
        "alternativa_c": "12",
        "alternativa_d": "15",
        "alternativa_e": "18",
        "gabarito": "B",
        "explicacao": "",
        "tem_imagem": False,
        "imagens": [],
    },
]


@pytest.fixture(autouse=True)
def _historico_isolado(tmp_path, monkeypatch):
    """Impede que testes de store finalizem no historico real."""
    monkeypatch.setattr(quiz_mod, "HISTORICO_FILE", tmp_path / "historico.jsonl")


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

    aplicacao = create_app({"TESTING": True, "SECRET_KEY": "teste", "ENEM_SESSOES_DIR": tmp_path / "sessoes_ativas"})
    return aplicacao


@pytest.fixture
def cliente(app):
    return app.test_client()


def _criar_simulado(cliente, quantidade: int = 2, **extras):
    dados = {
        "ano": "2023",
        "area": "",
        "nivel": "",
        "habilidade": "",
        "quantidade": str(quantidade),
        "embaralhar": "0",
    }
    dados.update(extras)
    return cliente.post("/simulado/novo", data=dados)


def test_store_persiste_e_restaura(tmp_path):
    """Store persiste e restaura respostas apos criar nova instancia com mesmo diretorio."""
    store1 = sessoes_mod.SessaoStore(diretorio=tmp_path)
    sessao = store1.criar(QUESTOES, {"demo": False})
    store1.responder(sessao, "B")  # acerta q1
    store1.avancar(sessao)
    store1.responder(sessao, "B")  # acerta q2
    # Nao encerra - sessao ativa deve ser restaurada
    sessao_id = sessao.id

    # Nova instancia com mesmo diretorio
    store2 = sessoes_mod.SessaoStore(diretorio=tmp_path)
    restaurada = store2.obter(sessao_id)
    assert restaurada is not None
    assert restaurada.respondidas == 2
    assert restaurada.indice == 1  # apos responder q2, indice fica em 1 (ultima questao)
    assert restaurada.estado == "correta"  # ultima resposta foi correta
    assert all(r["acertou"] for r in restaurada.respostas)


def test_store_ttl_expira(tmp_path):
    """Snapshot expirado pelo TTL nao e restaurado."""
    store1 = sessoes_mod.SessaoStore(ttl_segundos=1, diretorio=tmp_path)
    sessao = store1.criar(QUESTOES, {"demo": False})
    store1.responder(sessao, "B")
    sessao_id = sessao.id

    # Espera o TTL expirar
    time.sleep(1.1)

    # Nova instancia: sessao expirada nao deve ser restaurada
    store2 = sessoes_mod.SessaoStore(ttl_segundos=1, diretorio=tmp_path)
    restaurada = store2.obter(sessao_id)
    assert restaurada is None

    # Arquivo de snapshot deve ter sido removido
    assert not (tmp_path / f"{sessao_id}.json").exists()


def test_store_json_corrompido_ignorado(tmp_path):
    """JSON corrompido e ignorado sem quebrar."""
    # Cria arquivo JSON invalido
    (tmp_path / "corrompido.json").write_text("{ nao e json valido }", encoding="utf-8")
    # Cria arquivo JSON valido mas com campos faltando
    (tmp_path / "incompleto.json").write_text('{"id": "x"}', encoding="utf-8")
    # Cria arquivos com tipos inesperados na raiz
    (tmp_path / "lista.json").write_text("[]", encoding="utf-8")
    (tmp_path / "texto.json").write_text('"texto"', encoding="utf-8")

    # Nao deve levantar excecao
    store = sessoes_mod.SessaoStore(diretorio=tmp_path)
    assert len(store._sessoes) == 0


def test_store_demo_nao_persiste(tmp_path):
    """Sessao demo nao e persistida em disco."""
    store = sessoes_mod.SessaoStore(diretorio=tmp_path)
    sessao = store.criar(QUESTOES, {"demo": True})
    store.responder(sessao, "B")
    sessao_id = sessao.id

    # Nao deve existir arquivo de snapshot
    assert not (tmp_path / f"{sessao_id}.json").exists()

    # Nova instancia nao deve restaurar
    store2 = sessoes_mod.SessaoStore(diretorio=tmp_path)
    assert store2.obter(sessao_id) is None


def test_home_mostra_continuar_com_cookie_auxiliar(cliente):
    """Home mostra 'Continuar simulado' com o cookie auxiliar e link correto."""
    resposta = _criar_simulado(cliente, 2)
    assert resposta.status_code == 302
    sessao_id = resposta.headers["Location"].rsplit("/", 1)[-1]

    # Responde uma questao para ter progresso
    sessao = cliente.application.extensions["enem_sessoes"].obter(sessao_id)
    primeira = sessao.questoes[0]
    cliente.post(
        f"/simulado/{sessao_id}/responder",
        data={"alternativa": primeira["gabarito"]},
        follow_redirects=True,
    )

    # Acessa a home com o cookie auxiliar
    home = cliente.get("/")
    assert home.status_code == 200
    texto = home.get_data(as_text=True)
    assert "Simulado em andamento" in texto
    assert "Continuar simulado" in texto
    assert f"/simulado/{sessao_id}" in texto
    assert "1 de 2" in texto  # progresso


def test_home_sem_cookie_nao_mostra_card(cliente):
    """Home sem cookie (ou sessao finalizada) nao mostra o card."""
    # Cliente novo sem cookies
    home = cliente.get("/")
    assert home.status_code == 200
    texto = home.get_data(as_text=True)
    assert "Simulado em andamento" not in texto
    assert "Continuar simulado" not in texto


def test_cookie_auxiliar_path_raiz_e_cookie_sessao_restrito(cliente):
    """Cookie auxiliar tem Path=/ e cookie de autorizacao continua restrito."""
    resposta = _criar_simulado(cliente, 2)
    assert resposta.status_code == 302

    cookies = resposta.headers.getlist("Set-Cookie")
    cookie_sid = next(c for c in cookies if c.startswith("enem_sid="))
    cookie_aux = next(c for c in cookies if c.startswith("enem_ultima_sessao="))

    assert "Path=/simulado/" in cookie_sid
    assert "Path=/" in cookie_aux
    assert "HttpOnly" in cookie_aux
    assert "SameSite=Lax" in cookie_aux


def test_encerrar_remove_snapshot(tmp_path):
    """Encerrar remove o snapshot do disco."""
    store = sessoes_mod.SessaoStore(diretorio=tmp_path)
    sessao = store.criar(QUESTOES, {"demo": False})
    store.responder(sessao, "B")
    sessao_id = sessao.id

    # Snapshot existe
    assert (tmp_path / f"{sessao_id}.json").exists()

    store.encerrar(sessao)

    # Snapshot removido
    assert not (tmp_path / f"{sessao_id}.json").exists()


def test_avancar_apos_ultima_resposta_remove_snapshot(tmp_path):
    """Finalizar pela ultima resposta tambem remove o snapshot."""
    store = sessoes_mod.SessaoStore(diretorio=tmp_path)
    sessao = store.criar(QUESTOES, {"demo": False})
    store.responder(sessao, "B")
    store.avancar(sessao)
    store.responder(sessao, "B")
    caminho = tmp_path / f"{sessao.id}.json"

    assert caminho.exists()

    store.avancar(sessao)

    assert sessao.estado == "finalizada"
    assert not caminho.exists()


def test_create_app_sem_diretorio_fica_em_memoria(tmp_path, monkeypatch):
    """Sem ENEM_SESSOES_DIR, os testes nao tocam no diretorio real."""
    monkeypatch.chdir(tmp_path)
    aplicacao = create_app({"TESTING": True, "SECRET_KEY": "teste"})

    store = aplicacao.extensions["enem_sessoes"]
    assert store._diretorio is None


def test_home_limpa_cookie_se_sessao_finalizada(app, cliente):
    """Home limpa o cookie auxiliar se a sessao ja foi finalizada."""
    resposta = _criar_simulado(cliente, 2)
    sessao_id = resposta.headers["Location"].rsplit("/", 1)[-1]

    # Finaliza a sessao
    sessao = app.extensions["enem_sessoes"].obter(sessao_id)
    primeira = sessao.questoes[0]
    cliente.post(
        f"/simulado/{sessao_id}/responder",
        data={"alternativa": primeira["gabarito"]},
        follow_redirects=True,
    )
    cliente.post(f"/simulado/{sessao_id}/proxima", follow_redirects=True)
    sessao = app.extensions["enem_sessoes"].obter(sessao_id)
    segunda = sessao.questoes[1]
    cliente.post(
        f"/simulado/{sessao_id}/responder",
        data={"alternativa": segunda["gabarito"]},
        follow_redirects=True,
    )
    # Encerrar SEM follow_redirects para ver o cookie ser limpo na resposta 302
    encerrar_resp = cliente.post(f"/simulado/{sessao_id}/encerrar")
    assert encerrar_resp.status_code == 302
    cookies = encerrar_resp.headers.getlist("Set-Cookie")
    cookie_aux = next((c for c in cookies if c.startswith("enem_ultima_sessao=")), None)
    assert cookie_aux is not None
    assert "Max-Age=0" in cookie_aux or "max-age=0" in cookie_aux.lower()

    # Agora acessa home: cookie ja foi limpo, home nao deve tentar limpar novamente
    home = cliente.get("/")
    assert home.status_code == 200
    # O cookie auxiliar nao deve estar presente na resposta (ja foi limpo)
    cookies = home.headers.getlist("Set-Cookie")
    cookie_aux = next((c for c in cookies if c.startswith("enem_ultima_sessao=")), None)
    assert cookie_aux is None


def test_home_limpa_cookie_se_sessao_expirada(app, cliente, monkeypatch):
    """Home limpa o cookie auxiliar se a sessao expirou."""
    resposta = _criar_simulado(cliente, 2)
    sessao_id = resposta.headers["Location"].rsplit("/", 1)[-1]

    # Simula expiracao alterando criada_em para 7 horas atras
    sessao = app.extensions["enem_sessoes"].obter(sessao_id)
    sessao.criada_em = datetime.now() - timedelta(hours=7)

    # Acessa home: cookie deve ser limpo
    home = cliente.get("/")
    assert home.status_code == 200
    cookies = home.headers.getlist("Set-Cookie")
    cookie_aux = next((c for c in cookies if c.startswith("enem_ultima_sessao=")), None)
    assert cookie_aux is not None
    assert "Max-Age=0" in cookie_aux or "max-age=0" in cookie_aux.lower()


def test_fluxo_responder_recarregar_continuar_preserva_respostas(cliente):
    """Fluxo de responder, recarregar e continuar preserva respostas e indice."""
    resposta = _criar_simulado(cliente, 2)
    sessao_id = resposta.headers["Location"].rsplit("/", 1)[-1]

    # Responde primeira questao
    sessao = cliente.application.extensions["enem_sessoes"].obter(sessao_id)
    primeira = sessao.questoes[0]
    cliente.post(
        f"/simulado/{sessao_id}/responder",
        data={"alternativa": primeira["gabarito"]},
        follow_redirects=True,
    )

    # Apos responder, estado e "correta" mas indice so avanca com "proxima"
    sessao = cliente.application.extensions["enem_sessoes"].obter(sessao_id)
    assert sessao.respondidas == 1
    assert sessao.indice == 0  # ainda na primeira questao, aguardando avancar
    assert sessao.estado == "correta"
    assert sessao.respostas[0]["acertou"] is True

    # Avança para a proxima
    cliente.post(f"/simulado/{sessao_id}/proxima", follow_redirects=True)
    sessao = cliente.application.extensions["enem_sessoes"].obter(sessao_id)
    assert sessao.indice == 1
    assert sessao.estado == "respondendo"

    # Responde segunda questao
    segunda = sessao.questoes[1]
    cliente.post(
        f"/simulado/{sessao_id}/responder",
        data={"alternativa": segunda["gabarito"]},
        follow_redirects=True,
    )

    sessao = cliente.application.extensions["enem_sessoes"].obter(sessao_id)
    assert sessao.respondidas == 2
    assert all(r["acertou"] for r in sessao.respostas)
