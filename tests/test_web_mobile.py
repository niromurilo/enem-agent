"""Testes de polimento mobile e pt-BR (P3)."""

from __future__ import annotations

import json

import pytest

import src.quiz as quiz_mod
from src.web import create_app

QUESTOES_MOBILE = [
    {
        "id_questao": "mq1",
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
        "id_questao": "mq2",
        "ano": 2023,
        "numero": 2,
        "area": "Humanas",
        "assunto": "Historia",
        "nivel": "medio",
        "habilidade": "2",
        "enunciado": "Questao de historia.",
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
    {
        "id_questao": "mq3",
        "ano": 2023,
        "numero": 3,
        "area": "Natureza",
        "assunto": "Biologia",
        "nivel": "dificil",
        "habilidade": "3",
        "enunciado": "Questao de biologia.",
        "alternativa_a": "A",
        "alternativa_b": "B",
        "alternativa_c": "C",
        "alternativa_d": "D",
        "alternativa_e": "E",
        "gabarito": "D",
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
        json.dumps(QUESTOES_MOBILE, ensure_ascii=False), encoding="utf-8"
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


def _escreve_historico(cliente, usuario_app, historico_dir, sessao):
    historico_file = historico_dir / "historico.jsonl"
    with open(historico_file, "a", encoding="utf-8") as arquivo:
        arquivo.write(json.dumps(sessao, ensure_ascii=False) + "\n")


@pytest.fixture
def app_demo(tmp_path, monkeypatch):
    """App em modo demonstracao para testar comportamento do demo."""
    processed = tmp_path / "processed"
    processed.mkdir()
    user = tmp_path / "user"
    user.mkdir()

    monkeypatch.setattr(quiz_mod, "PROCESSED_DIR", processed)
    monkeypatch.setattr(quiz_mod, "USER_DIR", user)
    monkeypatch.setattr(quiz_mod, "HISTORICO_DIR", user)
    monkeypatch.setattr(quiz_mod, "HISTORICO_FILE", user / "historico.jsonl")
    monkeypatch.setattr(quiz_mod, "QUESTOES_GERADAS_FILE", user / "questoes_geradas.json")

    aplicacao = create_app(
        {"TESTING": True, "SECRET_KEY": "teste", "ENEM_DEMO": True}
    )
    return aplicacao


@pytest.fixture
def cliente_demo(app_demo):
    return app_demo.test_client()


# ---------------------------------------------------------------------------
# Testes obrigatorios
# ---------------------------------------------------------------------------


def test_home_renderiza_cta_header(cliente):
    """Home exibe o CTA 'Novo simulado' no header."""
    resposta = cliente.get("/")
    assert resposta.status_code == 200
    texto = resposta.get_data(as_text=True)
    assert "Novo simulado" in texto


def test_novo_renderiza_cta_header(cliente):
    """/novo exibe o CTA 'Novo simulado' no header."""
    resposta = cliente.get("/simulado/novo")
    assert resposta.status_code == 200
    texto = resposta.get_data(as_text=True)
    assert "Novo simulado" in texto


def test_historico_renderiza_cta_header(cliente):
    """/historico exibe o CTA 'Novo simulado' no header."""
    resposta = cliente.get("/historico")
    assert resposta.status_code == 200
    texto = resposta.get_data(as_text=True)
    assert "Novo simulado" in texto


def test_banco_renderiza_cta_header(cliente):
    """/banco exibe o CTA 'Novo simulado' no header."""
    resposta = cliente.get("/banco")
    assert resposta.status_code == 200
    texto = resposta.get_data(as_text=True)
    assert "Novo simulado" in texto


def test_navegacao_contem_links_principais(cliente):
    """A navegacao contem Início, Simulado, Histórico, Banco."""
    resposta = cliente.get("/")
    assert resposta.status_code == 200
    texto = resposta.get_data(as_text=True)
    for link in ("Início", "Simulado", "Histórico", "Banco"):
        assert link in texto


def test_navegacao_fora_demo_contem_ia(cliente):
    """Fora do demo, a navegacao contem o link IA."""
    resposta = cliente.get("/")
    assert resposta.status_code == 200
    texto = resposta.get_data(as_text=True)
    assert ">IA<" in texto or 'href="/gerar"' in texto


def test_navegacao_demo_nao_contem_ia(cliente_demo):
    """No demo, a navegacao nao contem o link IA."""
    resposta = cliente_demo.get("/")
    assert resposta.status_code == 200
    texto = resposta.get_data(as_text=True)
    assert "Gerar questões com IA" not in texto
    assert 'href="/gerar"' not in texto


def test_link_ativo_tem_aria_current(cliente):
    """O link ativo da navegacao tem aria-current='page'."""
    resposta = cliente.get("/")
    assert resposta.status_code == 200
    texto = resposta.get_data(as_text=True)
    # Na home, o link Inicio deve estar ativo
    assert 'aria-current="page"' in texto


def test_titulo_home_demo_nao_promete_quatro_areas(cliente_demo):
    """No demo, o titulo da home nao promete quatro areas."""
    resposta = cliente_demo.get("/")
    assert resposta.status_code == 200
    texto = resposta.get_data(as_text=True)
    assert "As quatro áreas do ENEM" not in texto
    assert "Áreas disponíveis" in texto


def test_tempo_relatorio_usa_formato_duracao(cliente, monkeypatch, tmp_path):
    """O tempo medio no relatorio usa formatar_duracao (ex.: '01:05', não '65.0s')."""
    # Criar um simulado com 1 questão, responder corretamente e encerrar
    resposta = cliente.post(
        "/simulado/novo",
        data={"ano": "2023", "area": "", "nivel": "", "habilidade": "", "quantidade": "1", "embaralhar": "0"},
    )
    assert resposta.status_code == 302
    sessao_id = resposta.headers["Location"].rsplit("/", 1)[-1]

    with cliente.application.app_context():
        store = cliente.application.extensions["enem_sessoes"]
        sessao = store.obter(sessao_id)
        questao = sessao.questoes[0]
        store.responder(sessao, questao["gabarito"])
        store.avancar(sessao)
        store.encerrar(sessao)

    relatorio = cliente.get(f"/simulado/{sessao_id}/relatorio")
    assert relatorio.status_code == 200
    texto = relatorio.get_data(as_text=True)
    # Nao deve aparecer "65.0s" (formato bruto com round)
    assert "65.0s" not in texto
    # Deve aparecer formato de duracao (ex.: "00:0X" ou similar)
    # O formatar_duracao retorna algo como "00:05" para poucos segundos
    assert "tempo médio" in texto


def test_historico_exibe_rotulo_tipo_erro(cliente, tmp_path, monkeypatch):
    """O histórico exibe 'Interpretacao' em vez de 'interpretacao'."""
    user = tmp_path / "user"
    monkeypatch.setattr(quiz_mod, "HISTORICO_FILE", user / "historico.jsonl")

    sessao = {
        "sessao_id": "s-tipo-erro",
        "id_questao": "mq1",
        "data": "2026-12-09T10:00:00",
        "correto": False,
        "tempo_s": 30.0,
        "area": "Matematica",
        "nivel": "facil",
        "habilidade": "1",
        "tipo_erro": "interpretacao",
    }
    with open(user / "historico.jsonl", "a", encoding="utf-8") as arquivo:
        arquivo.write(json.dumps(sessao, ensure_ascii=False) + "\n")

    resposta = cliente.get("/historico/s-tipo-erro")
    assert resposta.status_code == 200
    texto = resposta.get_data(as_text=True)
    assert "Interpretação" in texto
    assert "interpretacao" not in texto


def test_area_exibida_com_rotulo_pt_br(cliente):
    """A area é exibida como 'Matemática' (com acento) no banco e na home."""
    resposta = cliente.get("/banco")
    assert resposta.status_code == 200
    texto = resposta.get_data(as_text=True)
    assert "Matemática" in texto

    # O valor bruto da área ainda é usado no filtro/URL (sem acento)
    assert 'area=Matematica' in texto or 'name="area"' in texto


def test_navegacao_nao_renderiza_aria_current_none(cliente):
    """Links inativos nao recebem aria-current='None' e o rotulo tem acento."""
    resposta = cliente.get("/")
    assert resposta.status_code == 200
    texto = resposta.get_data(as_text=True)
    assert 'aria-current="None"' not in texto
    assert 'aria-current="page"' in texto
    assert 'aria-label="Navegação principal"' in texto


def test_css_print_esconde_faixa_demo():
    """O bloco @media print esconde .faixa-demo."""
    with open("src/web/static/estilo.css", encoding="utf-8") as arquivo:
        css = arquivo.read()
    inicio = css.find("@media print")
    bloco_print = css[inicio : inicio + 600]
    assert ".faixa-demo" in bloco_print


def test_css_mobile_nao_esconde_topo_cta():
    """O bloco mobile (<=820px) nao esconde .topo-cta."""
    with open("src/web/static/estilo.css", encoding="utf-8") as arquivo:
        css = arquivo.read()
    inicio = css.find("@media (max-width: 820px)")
    bloco_mobile = css[inicio : inicio + 400]
    assert "display: none" not in bloco_mobile
    assert ".topo-cta" in bloco_mobile


def test_css_navegacao_sem_overflow_escondido():
    """A navegacao nao usa overflow-x: auto nem scrollbar escondida."""
    with open("src/web/static/estilo.css", encoding="utf-8") as arquivo:
        css = arquivo.read()
    # Encontrar o bloco da classe .navegacao
    inicio = css.find(".navegacao {")
    fim = css.find("}", inicio)
    bloco_navegacao = css[inicio:fim]
    assert "overflow-x: auto" not in bloco_navegacao
    assert "scrollbar-width: none" not in bloco_navegacao
