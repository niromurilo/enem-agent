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
    cookie = resposta.headers.get("Set-Cookie", "")
    assert "enem_sid" in cookie
    assert "Path=/simulado/" in cookie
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


# ---------------------------------------------------------------------------
# Contagens, figuras, quantidade e historico (P1)
# ---------------------------------------------------------------------------


def _escrever_questoes(questoes: list[dict]) -> None:
    caminho = quiz_mod.PROCESSED_DIR / "questoes_2023.json"
    caminho.write_text(json.dumps(questoes, ensure_ascii=False), encoding="utf-8")


def _questao_com_figura() -> dict:
    questao = dict(QUESTOES[0])
    questao["id_questao"] = "com-figura"
    questao["tem_imagem"] = True
    questao["imagens"] = ["https://enem.dev/figura.png"]
    questao["enunciado"] = (
        "Observe a figura ![gráfico](https://enem.dev/figura.png) "
        "e responda à pergunta."
    )
    return questao


def test_contagens_de_filtro_refletem_questoes_carregadas(app, cliente):
    figura = _questao_com_figura()
    invalida = dict(QUESTOES[2])
    invalida["id_questao"] = "sem-alternativas"
    invalida["alternativa_e"] = ""
    _escrever_questoes([QUESTOES[0], figura, invalida])

    assert len(quiz_mod.carregar_questoes()) == 1
    assert len(quiz_mod.carregar_questoes(com_figuras=True)) == 2

    padrao = quiz_mod.estatisticas_filtros()
    com_figuras = quiz_mod.estatisticas_filtros(com_figuras=True)
    assert padrao["total"] == 1
    assert com_figuras["total"] == 2
    assert padrao["anos"] == {2023: 1}
    assert com_figuras["anos"] == {2023: 2}

    banco = quiz_mod.estatisticas_banco()
    assert banco["total"] == 2
    assert banco["total_bruto"] == 3
    assert banco["sem_alternativas"] == 1

    habilidades = quiz_mod.listar_habilidades_disponiveis()
    assert sum(item["total"] for item in habilidades) == 1
    habilidades_fig = quiz_mod.listar_habilidades_disponiveis(com_figuras=True)
    assert sum(item["total"] for item in habilidades_fig) == 2

    assert cliente.get("/api/contagem").get_json()["total"] == 1
    assert cliente.get("/api/contagem?com_figuras=1").get_json()["total"] == 2


def test_habilidade_de_questao_invalida_nao_aparece(app):
    invalida = dict(QUESTOES[1])
    invalida["id_questao"] = "invalida"
    invalida["habilidade"] = "99"
    invalida["alternativa_a"] = ""
    _escrever_questoes([QUESTOES[0], invalida])

    codigos = {item["codigo"] for item in quiz_mod.listar_habilidades_disponiveis()}
    assert "1" in codigos
    assert "99" not in codigos


def test_quantidade_pedida_e_limitada_ao_total(app, cliente):
    resposta = _criar_simulado(cliente, 50)
    assert resposta.status_code == 302
    sessao_id = resposta.headers["Location"].rsplit("/", 1)[-1]
    sessao = app.extensions["enem_sessoes"].obter(sessao_id)
    assert sessao.total == len(QUESTOES)

    texto = cliente.get(resposta.headers["Location"]).get_data(as_text=True)
    assert "Você pediu 50 questões" in texto
    assert f"{len(QUESTOES)} disponíveis" in texto


def test_quantidade_acima_do_limite_e_rejeitada(cliente):
    resposta = _criar_simulado(cliente, 51)
    assert resposta.status_code == 400
    assert "entre 1 e 50" in resposta.get_data(as_text=True)


def test_sessao_exige_cookie_correspondente(app):
    criador = app.test_client()
    resposta = _criar_simulado(criador, 1)
    local = resposta.headers["Location"]
    sessao_id = local.rsplit("/", 1)[-1]

    assert criador.get(local).status_code == 200

    outro = app.test_client()
    assert outro.get(local).status_code == 404

    outro.set_cookie("enem_sid", "cookie-errado")
    assert outro.get(local).status_code == 404

    outro.set_cookie("enem_sid", sessao_id)
    assert outro.get(local).status_code == 200


def test_dois_simulados_no_mesmo_navegador(cliente):
    primeiro = _criar_simulado(cliente, 1)
    segundo = _criar_simulado(cliente, 1)

    assert primeiro.status_code == 302
    assert segundo.status_code == 302
    assert primeiro.headers["Location"] != segundo.headers["Location"]

    assert cliente.get(primeiro.headers["Location"]).status_code == 200
    assert cliente.get(segundo.headers["Location"]).status_code == 200


def test_cookie_root_antigo_nao_sombreia_novo(cliente):
    antigo = _criar_simulado(cliente, 1)
    cliente.set_cookie("enem_sid", "cookie-antigo", path="/")
    novo = _criar_simulado(cliente, 1)

    assert cliente.get(antigo.headers["Location"]).status_code == 200
    assert cliente.get(novo.headers["Location"]).status_code == 200


def test_cookie_nao_ascii_nao_quebra(app, cliente):
    from werkzeug.exceptions import NotFound

    from src.web.rotas.comum import _sessao_ou_404

    resposta = _criar_simulado(cliente, 1)
    sessao_id = resposta.headers["Location"].rsplit("/", 1)[-1]

    with (
        app.test_request_context(
            f"/simulado/{sessao_id}",
            environ_overrides={"HTTP_COOKIE": "enem_sid=sessão"},
        ),
        pytest.raises(NotFound),
    ):
        _sessao_ou_404(sessao_id)


def test_figura_inline_nao_duplica_no_quiz(cliente):
    _escrever_questoes([_questao_com_figura()])
    resposta = _criar_simulado(cliente, 1, com_figuras="1")
    assert resposta.status_code == 302

    texto = cliente.get(resposta.headers["Location"]).get_data(as_text=True)
    assert texto.count('class="imagem-questao"') == 1
    assert 'class="questao-imagens"' not in texto
    assert "/imagem-proxy?url=https://enem.dev/figura.png" in texto


def test_imagem_fora_do_enunciado_usa_bloco_separado(cliente):
    questao = _questao_com_figura()
    questao["enunciado"] = "Questão sem imagem no texto."
    _escrever_questoes([questao])

    resposta = _criar_simulado(cliente, 1, com_figuras="1")
    texto = cliente.get(resposta.headers["Location"]).get_data(as_text=True)
    assert 'class="questao-imagens"' in texto
    assert texto.count('class="imagem-questao"') == 0


def test_imagem_na_alternativa_aparece_no_feedback(cliente):
    questao = dict(QUESTOES[0])
    questao["id_questao"] = "alt-figura"
    questao["alternativa_b"] = "![gráfico](https://enem.dev/alternativa.png)"
    _escrever_questoes([questao])

    resposta = _criar_simulado(cliente, 1)
    sessao_id = resposta.headers["Location"].rsplit("/", 1)[-1]
    cliente.post(
        f"/simulado/{sessao_id}/responder",
        data={"alternativa": "B"},
    )

    texto = cliente.get(f"/simulado/{sessao_id}").get_data(as_text=True)
    assert texto.count('class="imagem-questao"') == 1
    assert "/imagem-proxy?url=https://enem.dev/alternativa.png" in texto
    assert 'alt="gráfico"' in texto


def test_marcador_de_imagem_com_url_invalida_e_ignorado(cliente):
    questao = dict(QUESTOES[0])
    questao["id_questao"] = "img-invalida"
    questao["enunciado"] = (
        "Veja [IMAGEN:http://evil.test/x.png|figura] e responda."
    )
    _escrever_questoes([questao])

    resposta = _criar_simulado(cliente, 1)
    texto = cliente.get(resposta.headers["Location"]).get_data(as_text=True)
    assert "evil.test" not in texto
    assert 'class="imagem-questao"' not in texto


def test_relatorio_do_historico_e_links(app, cliente):
    resposta = _criar_simulado(cliente, 2)
    sessao_id = resposta.headers["Location"].rsplit("/", 1)[-1]
    sessao = app.extensions["enem_sessoes"].obter(sessao_id)
    primeira = sessao.questoes[0]
    cliente.post(
        f"/simulado/{sessao_id}/responder",
        data={"alternativa": primeira["gabarito"]},
    )
    cliente.post(f"/simulado/{sessao_id}/encerrar")

    pagina = cliente.get(f"/historico/{sessao_id}")
    assert pagina.status_code == 200
    texto = pagina.get_data(as_text=True)
    assert "Seu relatório de desempenho" in texto
    assert "Por habilidade" in texto

    historico = cliente.get("/historico").get_data(as_text=True)
    assert f"/historico/{sessao_id}" in historico

    inicio = cliente.get("/").get_data(as_text=True)
    assert f"/historico/{sessao_id}" in inicio

    assert cliente.get("/historico/inexistente").status_code == 404


def test_validacao_de_filtros_rejeita_valores_invalidos(cliente):
    resposta = _criar_simulado(cliente, 0)
    assert resposta.status_code == 400
    assert "entre 1 e 50" in resposta.get_data(as_text=True)

    resposta = _criar_simulado(cliente, 1, ano="abc")
    assert resposta.status_code == 400
    assert "Ano inválido" in resposta.get_data(as_text=True)

    resposta = _criar_simulado(cliente, 1, ano="20233")
    assert resposta.status_code == 400
    assert "Ano inválido" in resposta.get_data(as_text=True)

    resposta = cliente.post(
        "/simulado/novo",
        data={"ano": "2023", "quantidade": "abc", "embaralhar": "0"},
    )
    assert resposta.status_code == 400
    assert "Quantidade inválida" in resposta.get_data(as_text=True)

    resposta = _criar_simulado(cliente, 1, habilidade="9" * 21)
    assert resposta.status_code == 400
    assert "Habilidade inválida" in resposta.get_data(as_text=True)

    resposta = _criar_simulado(cliente, 1, nivel="impossivel")
    assert resposta.status_code == 400
    assert "Nível inválido" in resposta.get_data(as_text=True)

    resposta = _criar_simulado(cliente, 1, area="Inexistente")
    assert resposta.status_code == 400
    assert "Área inválida" in resposta.get_data(as_text=True)


def test_habilidade_ambigua_exige_area(app):
    humanas = dict(QUESTOES[2])
    humanas["habilidade"] = "1"
    _escrever_questoes([QUESTOES[0], humanas])
    cliente = app.test_client()

    resposta = _criar_simulado(cliente, 1, habilidade="1")
    assert resposta.status_code == 400
    assert "Escolha uma área" in resposta.get_data(as_text=True)

    resposta = _criar_simulado(cliente, 1, habilidade="99")
    assert resposta.status_code == 400
    assert "Habilidade indisponível" in resposta.get_data(as_text=True)

    resposta = _criar_simulado(cliente, 1, area="Humanas", habilidade="2")
    assert resposta.status_code == 400
    assert "Habilidade indisponível" in resposta.get_data(as_text=True)


def test_imagem_proxy_serve_imagem_permitida(cliente, monkeypatch):
    class Resposta:
        content = b"conteudo-da-imagem"

        def __init__(self):
            self.headers = {"Content-Type": "image/png"}

        def raise_for_status(self):
            return None

    monkeypatch.setattr(
        "src.web.rotas.simulados.requests.get",
        lambda *_args, **_kwargs: Resposta(),
    )
    resposta = cliente.get("/imagem-proxy?url=https://enem.dev/a.png")
    assert resposta.status_code == 200
    assert resposta.data == b"conteudo-da-imagem"
    assert resposta.headers["Cache-Control"] == "public, max-age=86400"


def test_imagem_proxy_rejeita_url_invalida(cliente):
    assert cliente.get("/imagem-proxy").status_code == 400
    assert cliente.get("/imagem-proxy?url=http://enem.dev/a.png").status_code == 400
    assert cliente.get("/imagem-proxy?url=https://evil.test/a.png").status_code == 403


def test_imagem_proxy_rejeita_redirecionamento_para_fora_do_host(cliente, monkeypatch):
    chamadas: list[str] = []

    class Redirecionamento:
        status_code = 302
        content = b""

        def __init__(self):
            self.headers = {"Location": "https://evil.test/a.png"}

    def baixar(url, **_kwargs):
        chamadas.append(url)
        return Redirecionamento()

    monkeypatch.setattr("src.web.rotas.simulados.requests.get", baixar)

    resposta = cliente.get("/imagem-proxy?url=https://enem.dev/a.png")

    assert resposta.status_code == 502
    assert chamadas == ["https://enem.dev/a.png"]


@pytest.mark.parametrize(
    "content_type", ["text/html; charset=utf-8", "image/svg+xml"]
)
def test_imagem_proxy_nao_serve_conteudo_executavel(
    cliente, monkeypatch, content_type
):
    class Resposta:
        status_code = 200
        content = b"<script>alert(1)</script>"

        def __init__(self):
            self.headers = {"Content-Type": content_type}

        def raise_for_status(self):
            return None

    monkeypatch.setattr(
        "src.web.rotas.simulados.requests.get",
        lambda *_args, **_kwargs: Resposta(),
    )

    resposta = cliente.get("/imagem-proxy?url=https://enem.dev/a.png")

    assert resposta.status_code == 200
    assert resposta.headers["Content-Type"].startswith("application/octet-stream")
    assert resposta.headers["X-Content-Type-Options"] == "nosniff"


def test_imagem_proxy_retorna_502_quando_download_falha(cliente, monkeypatch):
    def falhar(*_args, **_kwargs):
        raise RuntimeError("sem rede")

    monkeypatch.setattr("src.web.rotas.simulados.requests.get", falhar)
    resposta = cliente.get("/imagem-proxy?url=https://enem.dev/a.png")
    assert resposta.status_code == 502
    assert "Não foi possível baixar a imagem" in resposta.get_json()["erro"]


def test_relatorio_antes_de_finalizar_redireciona(cliente):
    resposta = _criar_simulado(cliente, 2)
    local = resposta.headers["Location"]
    relatorio = cliente.get(f"{local}/relatorio")
    assert relatorio.status_code == 302
    assert relatorio.headers["Location"].endswith(local)


def test_filtros_de_template_toleram_valores_invalidos(app):
    from datetime import datetime

    with app.app_context():
        assert app.jinja_env.filters["numero_br"]("abc") == "abc"
        assert app.jinja_env.filters["processar_imagens"]("") == ""
        assert (
            app.jinja_env.filters["texto_seguro"]("<b>x</b>")
            == "&lt;b&gt;x&lt;/b&gt;"
        )
        assert (
            app.jinja_env.filters["data_hora"](datetime(2026, 1, 2, 3, 4))
            == "02/01/2026 às 03:04"
        )
        assert app.jinja_env.filters["data_br"]("2026-01-02T03:04:00") == (
            "02/01/2026 às 03:04"
        )


def test_historico_ignora_linhas_invalidas(app):
    from src.web.historico import carregar_historico, carregar_sessao_historico

    quiz_mod.HISTORICO_FILE.write_text(
        "nao e json\n"
        + json.dumps(
            {
                "sessao_id": "s1",
                "data": "2026-01-01T10:00:00",
                "correto": True,
                "tempo_s": "invalido",
                "area": None,
            }
        )
        + "\n"
        + json.dumps(
            {
                "sessao_id": "s1",
                "data": "2026-01-01T10:00:00",
                "correto": False,
                "tempo_s": 2.5,
                "tipo_erro": "calculo",
            }
        )
        + "\n"
        + "[1, 2]\n",
        encoding="utf-8",
    )

    sessoes = carregar_historico()
    assert len(sessoes) == 1
    sessao = sessoes[0]
    assert sessao["total"] == 2
    assert sessao["acertos"] == 1
    assert sessao["tempo_medio"] == 1.25
    assert sessao["areas"]["Área não informada"]["total"] == 2
    assert carregar_sessao_historico("s1") is not None
    assert carregar_sessao_historico("nao-existe") is None


def test_relatorio_historico_tolera_tempo_invalido(cliente):
    quiz_mod.HISTORICO_FILE.write_text(
        json.dumps(
            {
                "sessao_id": "s1",
                "id_questao": "q1",
                "data": "2026-01-01T10:00:00",
                "correto": True,
                "tempo_s": "invalido",
                "area": "Matematica",
                "nivel": "facil",
                "habilidade": "1",
            }
        )
        + "\n",
        encoding="utf-8",
    )

    resposta = cliente.get("/historico/s1")
    assert resposta.status_code == 200
    assert "Seu relatório de desempenho" in resposta.get_data(as_text=True)


def test_filtro_processar_imagens_desfaz_escape_da_url(app):
    from src.web.formatacao import renderizar_texto

    with app.test_request_context():
        filtro = app.jinja_env.filters["processar_imagens"]
        saida = str(
            filtro(
                renderizar_texto(
                    "![ok](https://enem.dev/a.png?x=1&y=2)"
                )
            )
        )
        assert "/imagem-proxy?url=" in saida
        assert "a.png" in saida
        assert "x%3D1%26y%3D2" in saida
        assert "amp;" not in saida

        maliciosa = str(
            filtro(
                renderizar_texto("![x](https://evil.test/<svg/onload=x>)")
            )
        )
        assert maliciosa == ""


def test_url_de_imagem_segura():
    from src.web.formatacao import imagens_da_questao, url_imagem_segura

    assert url_imagem_segura("https://enem.dev/a.png") == "https://enem.dev/a.png"
    assert (
        url_imagem_segura("https://media.enem.dev/a.png")
        == "https://media.enem.dev/a.png"
    )
    assert url_imagem_segura("http://enem.dev/a.png") is None
    assert url_imagem_segura("https://evil.test/a.png") is None
    assert url_imagem_segura("https://user:senha@enem.dev/a.png") is None
    assert url_imagem_segura(None) is None
    assert url_imagem_segura("") is None

    assert imagens_da_questao({"imagens": "nao-e-lista"}) == []
    assert imagens_da_questao(
        {"imagens": ["https://enem.dev/ok.png", "https://evil.test/x.png"]}
    ) == ["https://enem.dev/ok.png"]
