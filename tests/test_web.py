"""Testes da interface web local."""

from __future__ import annotations

import json

import pytest

import src.llm_client as llm_mod
import src.quiz as quiz_mod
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
    {
        "id_questao": "q3",
        "ano": 2023,
        "numero": 3,
        "area": "Humanas",
        "assunto": "Historia",
        "nivel": "dificil",
        "habilidade": "3",
        "enunciado": "Questao de historia com <script>alert(1)</script> no texto.",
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
        "id_questao": "q4",
        "ano": 2023,
        "numero": 4,
        "area": "Linguagens",
        "assunto": "Interpretacao",
        "nivel": None,
        "habilidade": None,
        "enunciado": "Questao sem classificacao.",
        "alternativa_a": "A",
        "alternativa_b": "B",
        "alternativa_c": "C",
        "alternativa_d": "D",
        "alternativa_e": "E",
        "gabarito": "A",
        "explicacao": "",
        "tem_imagem": False,
        "imagens": [],
    },
    {
        "id_questao": "q5",
        "ano": 2023,
        "numero": 5,
        "area": "Natureza",
        "assunto": "Biologia",
        "nivel": "nao_classificado",
        "habilidade": None,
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
    {
        "id_questao": "q6",
        "ano": 2023,
        "numero": 6,
        "area": "Matematica",
        "assunto": "Algebra",
        "nivel": "facil",
        "habilidade": "1",
        "enunciado": "Quanto e 2 + 2?",
        "alternativa_a": "3",
        "alternativa_b": "4",
        "alternativa_c": "5",
        "alternativa_d": "6",
        "alternativa_e": "7",
        "gabarito": "B",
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
        json.dumps(QUESTOES, ensure_ascii=False),
        encoding="utf-8",
    )
    user = tmp_path / "user"
    user.mkdir()

    monkeypatch.setattr(quiz_mod, "PROCESSED_DIR", processed)
    monkeypatch.setattr(quiz_mod, "USER_DIR", user)
    monkeypatch.setattr(quiz_mod, "HISTORICO_DIR", user)
    monkeypatch.setattr(quiz_mod, "HISTORICO_FILE", user / "historico.jsonl")
    monkeypatch.setattr(quiz_mod, "QUESTOES_GERADAS_FILE", user / "questoes_geradas.json")
    monkeypatch.setattr(llm_mod, "GERACOES_DIR", user)
    monkeypatch.setattr(llm_mod, "GERACOES_FILE", user / "geracoes.jsonl")
    monkeypatch.setattr(llm_mod, "QUESTOES_GERADAS_FILE", user / "questoes_geradas.json")

    aplicacao = create_app({"TESTING": True, "SECRET_KEY": "teste"})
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


def test_pagina_inicial(cliente):
    resposta = cliente.get("/")
    assert resposta.status_code == 200
    assert "enem-agent" in resposta.get_data(as_text=True)
    assert "questões oficiais" in resposta.get_data(as_text=True)


def test_pagina_novo_simulado_explica_conceitos(cliente):
    resposta = cliente.get("/simulado/novo")
    texto = resposta.get_data(as_text=True)
    assert resposta.status_code == 200
    assert "Monte seu simulado" in texto
    assert "sem classificação" in texto.lower()
    assert "habilidade" in texto.lower()


def test_criar_simulado_define_cookie(cliente):
    resposta = _criar_simulado(cliente, 2)
    assert resposta.status_code == 302
    assert "enem_sid" in resposta.headers.get("Set-Cookie", "")
    local = resposta.headers["Location"]
    pagina = cliente.get(local)
    assert pagina.status_code == 200
    assert "Questão" in pagina.get_data(as_text=True)


def test_fluxo_completo_ate_relatorio(app, cliente):
    resposta = _criar_simulado(cliente, 2)
    sessao_id = resposta.headers["Location"].rsplit("/", 1)[-1]
    sessao = app.extensions["enem_sessoes"].obter(sessao_id)
    assert sessao is not None

    primeira = sessao.questoes[0]
    resposta = cliente.post(
        f"/simulado/{sessao_id}/responder",
        data={"alternativa": primeira["gabarito"]},
        follow_redirects=True,
    )
    assert resposta.status_code == 200
    assert "Você acertou" in resposta.get_data(as_text=True)

    resposta = cliente.post(
        f"/simulado/{sessao_id}/proxima",
        follow_redirects=True,
    )
    assert resposta.status_code == 200

    sessao = app.extensions["enem_sessoes"].obter(sessao_id)
    segunda = sessao.questoes[1]
    errada = next(letra for letra in "ABCDE" if letra != segunda["gabarito"])
    resposta = cliente.post(
        f"/simulado/{sessao_id}/responder",
        data={"alternativa": errada},
        follow_redirects=True,
    )
    assert resposta.status_code == 200
    assert "Quase lá" in resposta.get_data(as_text=True)

    resposta = cliente.post(
        f"/simulado/{sessao_id}/erro",
        data={"tipo": "calculo"},
        follow_redirects=False,
    )
    assert resposta.status_code == 302
    relatorio = cliente.get(f"/simulado/{sessao_id}/relatorio")
    assert relatorio.status_code == 200
    assert "Seu relatório de desempenho" in relatorio.get_data(as_text=True)

    historico = quiz_mod.HISTORICO_FILE.read_text(encoding="utf-8").splitlines()
    assert len(historico) == 2
    registros = [json.loads(linha) for linha in historico]
    assert any(registro["tipo_erro"] == "calculo" for registro in registros)
    assert all(registro["sessao_id"] == sessao_id for registro in registros)


def test_resposta_invalida_nao_registra(app, cliente):
    resposta = _criar_simulado(cliente, 1)
    sessao_id = resposta.headers["Location"].rsplit("/", 1)[-1]
    sessao = app.extensions["enem_sessoes"].obter(sessao_id)
    assert sessao.respondidas == 0

    cliente.post(
        f"/simulado/{sessao_id}/responder",
        data={"alternativa": "Z"},
        follow_redirects=True,
    )
    assert sessao.respondidas == 0
    assert sessao.estado == "respondendo"


def test_post_cross_site_e_bloqueado(cliente):
    resposta = cliente.post(
        "/simulado/novo",
        data={"quantidade": "5"},
        headers={"Origin": "https://exemplo-malicioso.test"},
    )
    assert resposta.status_code == 403


def test_post_com_origem_da_propria_interface_e_aceito(cliente):
    # O navegador envia o Origin em todo POST de formulario. A politica de
    # referrer precisa permitir isso, senao o Chromium envia "null".
    resposta = cliente.post(
        "/simulado/novo",
        data={"quantidade": "5"},
        headers={"Origin": "http://localhost"},
    )
    assert resposta.status_code == 302
    assert "enem_sid" in resposta.headers.get("Set-Cookie", "")


def test_post_com_origem_nula_e_bloqueado(cliente):
    resposta = cliente.post(
        "/simulado/novo",
        data={"quantidade": "5"},
        headers={"Origin": "null"},
    )
    assert resposta.status_code == 403


def test_enunciado_nao_executa_html(cliente):
    resposta = _criar_simulado(cliente, 1, area="Humanas")
    local = resposta.headers["Location"]
    # A primeira questao de Humanas e a q3, que contem <script>.
    pagina = cliente.get(local)
    texto = pagina.get_data(as_text=True)
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in texto
    assert "<script>alert(1)</script>" not in texto


def test_api_contagem(cliente):
    resposta = cliente.get("/api/contagem?ano=2023&quantidade=5")
    assert resposta.status_code == 200
    assert resposta.get_json()["total"] == len(QUESTOES)

    invalida = cliente.get("/api/contagem?ano=1999")
    assert invalida.status_code == 400
    assert "erro" in invalida.get_json()


def test_headers_de_seguranca(cliente):
    resposta = cliente.get("/")
    assert resposta.headers["X-Content-Type-Options"] == "nosniff"
    assert resposta.headers["X-Frame-Options"] == "DENY"
    # "no-referrer" faria o navegador enviar Origin: null em POSTs de
    # formulario, derrubando a propria interface. "same-origin" mantem a
    # privacidade sem quebrar a protecao cross-site.
    assert resposta.headers["Referrer-Policy"] == "same-origin"
    assert "default-src 'self'" in resposta.headers["Content-Security-Policy"]


def test_historico_apos_encerrar(app, cliente):
    resposta = _criar_simulado(cliente, 2)
    sessao_id = resposta.headers["Location"].rsplit("/", 1)[-1]
    sessao = app.extensions["enem_sessoes"].obter(sessao_id)
    primeira = sessao.questoes[0]
    cliente.post(
        f"/simulado/{sessao_id}/responder",
        data={"alternativa": primeira["gabarito"]},
        follow_redirects=True,
    )
    cliente.post(f"/simulado/{sessao_id}/encerrar", follow_redirects=True)
    pagina = cliente.get("/historico")
    assert pagina.status_code == 200
    assert "Interface web" in pagina.get_data(as_text=True)


def test_relatorio_sem_respostas(cliente):
    resposta = _criar_simulado(cliente, 2)
    sessao_id = resposta.headers["Location"].rsplit("/", 1)[-1]
    encerrar = cliente.post(
        f"/simulado/{sessao_id}/encerrar",
        follow_redirects=True,
    )
    assert encerrar.status_code == 200
    assert "Nenhuma questão respondida" in encerrar.get_data(as_text=True)


def test_filtro_de_habilidade_infere_area(app, cliente):
    resposta = _criar_simulado(cliente, 1, area="", habilidade="1")
    assert resposta.status_code == 302
    sessao_id = resposta.headers["Location"].rsplit("/", 1)[-1]
    sessao = app.extensions["enem_sessoes"].obter(sessao_id)
    assert sessao.total == 1
    assert all(questao["area"] == "Matematica" for questao in sessao.questoes)
    assert all(questao["habilidade"] == "1" for questao in sessao.questoes)


def test_filtro_sem_classificacao(app, cliente):
    resposta = _criar_simulado(cliente, 5, nivel="nao_classificado")
    assert resposta.status_code == 302
    sessao_id = resposta.headers["Location"].rsplit("/", 1)[-1]
    sessao = app.extensions["enem_sessoes"].obter(sessao_id)
    assert sessao.total == 2
    assert all(
        questao.get("nivel") in (None, "", "nao_classificado")
        for questao in sessao.questoes
    )


def test_todas_as_areas_do_banco(cliente):
    for caminho in ["/banco", "/historico", "/geradas", "/gerar"]:
        resposta = cliente.get(caminho)
        assert resposta.status_code == 200, caminho


def test_aprovar_questao_gerada(cliente):
    questao = dict(QUESTOES[0])
    questao["id_questao"] = "gerada-teste"
    questao["verificada"] = "nao"
    questao["origem"] = "gerada"
    llm_mod.QUESTOES_GERADAS_FILE.write_text(
        json.dumps([questao], ensure_ascii=False),
        encoding="utf-8",
    )

    pagina = cliente.get("/geradas")
    assert pagina.status_code == 200
    assert "gerada-teste" in pagina.get_data(as_text=True)

    resposta = cliente.post(
        "/geradas/verificar",
        data={"id_questao": "gerada-teste"},
        follow_redirects=True,
    )
    assert resposta.status_code == 200
    salvas = json.loads(llm_mod.QUESTOES_GERADAS_FILE.read_text(encoding="utf-8"))
    assert salvas[0]["verificada"] == "sim"


def test_gerar_valida_texto_curto(cliente):
    resposta = cliente.post(
        "/gerar",
        data={
            "area": "Matematica",
            "assunto": "Porcentagem",
            "texto": "curto",
            "quantidade": "1",
            "provider": "auto",
        },
    )
    assert resposta.status_code == 400
    assert "pelo menos 20 caracteres" in resposta.get_data(as_text=True)


def test_gerar_com_cliente_falso(cliente, monkeypatch):
    class ClienteFalso:
        def __init__(self, modelo=None, provider=None):
            self.modelo = modelo
            self.provider = provider

        def gerar_questao(self, _texto, _area, _assunto):
            questao = dict(QUESTOES[0])
            questao["id_questao"] = "gerada-falsa"
            questao["verificada"] = "nao"
            questao["origem"] = "gerada"
            return {
                "questao": questao,
                "erro": None,
                "modelo": "falso",
                "provider": "falso",
            }

        def salvar_historico(self, _resultado):
            return None

    monkeypatch.setattr("src.web.rotas.geracao.LLMClient", ClienteFalso)
    resposta = cliente.post(
        "/gerar",
        data={
            "area": "Matematica",
            "assunto": "Porcentagem",
            "texto": "Um texto de estudo com mais de vinte caracteres.",
            "quantidade": "1",
            "provider": "auto",
        },
    )
    assert resposta.status_code == 200
    assert "gerada-falsa" in resposta.get_data(as_text=True)
    salvas = json.loads(llm_mod.QUESTOES_GERADAS_FILE.read_text(encoding="utf-8"))
    assert salvas[0]["id_questao"] == "gerada-falsa"


def test_pagina_inexistente(cliente):
    resposta = cliente.get("/nao-existe")
    assert resposta.status_code == 404
    assert "Página não encontrada" in resposta.get_data(as_text=True)
