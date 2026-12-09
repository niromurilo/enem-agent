"""Testes da CLI: menu, argumentos, geracao e estatisticas."""

from __future__ import annotations

import json

import pytest

import src.cli as cli
import src.web as web_mod


class QuizFalso:
    """Substitui o Quiz interativo para testar a orquestracao da CLI."""

    def __init__(self) -> None:
        self.respostas = [{"id_questao": "q1", "acertou": True}]
        self.indice_salvo = None

    def calcular_acertos(self) -> int:
        return 1

    def total_respondidas(self) -> int:
        return 1

    def percentual_acertos(self) -> float:
        return 100.0

    def tempo_medio(self) -> float:
        return 12.345

    def salvar_historico(self, indice: dict) -> None:
        self.indice_salvo = indice


def _questao(qid: str = "q1") -> dict:
    return {
        "id_questao": qid,
        "ano": 2023,
        "area": "Matematica",
        "nivel": "facil",
        "habilidade": "H1",
        "gabarito": "A",
        "enunciado": "Questao de teste",
        "alternativa_a": "A",
        "alternativa_b": "B",
        "alternativa_c": "C",
        "alternativa_d": "D",
        "alternativa_e": "E",
        "tem_imagem": False,
    }


def test_montar_indice_ignora_questoes_sem_id():
    indice = cli.montar_indice_questoes([_questao("q1"), {"enunciado": "sem id"}])
    assert set(indice) == {"q1"}


def test_executar_simulado_sem_questoes_retorna_falso(monkeypatch, capsys):
    monkeypatch.setattr(cli, "carregar_questoes_quiz", lambda **_: [])
    assert cli.executar_simulado(ano=2023) is False
    texto = capsys.readouterr().out
    assert "Nenhuma questao encontrada" in texto
    assert "python -m src.data_enem 2023" in texto
    assert "simulado --demo" in texto


def test_executar_simulado_demo_sem_arquivo(monkeypatch, capsys):
    monkeypatch.setattr(cli, "carregar_questoes_quiz", lambda **_: [])
    assert cli.executar_simulado(demo=True) is False
    texto = capsys.readouterr().out
    assert "Modo demonstracao" in texto
    assert "data/exemplo.json" in texto


def test_executar_simulado_completo(monkeypatch, capsys):
    quiz = QuizFalso()
    capturado = {}

    def carregar(**kwargs):
        capturado.update(kwargs)
        return [_questao()]

    monkeypatch.setattr(cli, "carregar_questoes_quiz", carregar)
    monkeypatch.setattr(cli, "aplicar_simulado", lambda *_, **__: quiz)
    monkeypatch.setattr(cli, "gerar_relatorio_texto", lambda *_, **__: "RELATORIO")
    monkeypatch.setattr("builtins.input", lambda _="": "")

    assert (
        cli.executar_simulado(
            ano=2023,
            area="Matematica",
            nivel="facil",
            habilidade="H1",
            quantidade=1,
            com_figuras=True,
            demo=True,
        )
        is True
    )

    texto = capsys.readouterr().out
    assert "Filtros: ano=2023, area=Matematica, nivel=facil" in texto
    assert "Total de questoes: 1" in texto
    assert "Acertos: 1/1" in texto
    assert "Percentual: 100.0%" in texto
    assert "Tempo medio: 12.35s" in texto
    assert "RELATORIO" in texto
    assert "Historico salvo" in texto
    assert capturado["demo"] is True
    assert capturado["com_figuras"] is True
    assert quiz.indice_salvo


def test_mostrar_menu_principal(monkeypatch, capsys):
    monkeypatch.setattr("builtins.input", lambda _="": "  3  ")
    assert cli.mostrar_menu_principal() == "3"
    assert "ENEM-AGENT" in capsys.readouterr().out


def test_mostrar_stats_banco(monkeypatch, tmp_path, capsys):
    processed = tmp_path / "processed"
    processed.mkdir()
    questoes = [
        {**_questao("q1"), "tem_imagem": True},
        {**_questao("q2"), "nivel": "nao_classificado", "habilidade": None},
    ]
    (processed / "questoes_2023.json").write_text(
        json.dumps(questoes), encoding="utf-8"
    )
    monkeypatch.setattr(cli, "PROCESSED_DIR", processed)

    cli.mostrar_stats_banco()

    texto = capsys.readouterr().out
    assert "Ano 2023: 2 questoes" in texto
    assert "Matematica: 2" in texto
    assert "Com imagem: 1" in texto
    assert "Com nível classificado: 1" in texto


def test_executar_geracao_registra_sucesso_e_falha(monkeypatch, capsys):
    resultados = iter(
        [
            {"questao": {"id_questao": "gerada-1", "area": "Matematica"}},
            {"erro": "\x1b[31mfalhou\x1b[0m"},
        ]
    )
    salvos = []
    historico = []

    class ClienteFalso:
        def __init__(self, modelo=None, provider=None):
            self.modelo = modelo
            self.provider = provider

        def gerar_questao(self, _texto, _area, _assunto):
            return next(resultados)

        def salvar_historico(self, resultado):
            historico.append(resultado)

    monkeypatch.setattr(cli, "LLMClient", ClienteFalso)
    monkeypatch.setattr(cli, "salvar_questao_gerada", salvos.append)

    cli.executar_geracao("texto", "Matematica", "Geometria", 2, None, "groq")

    texto = capsys.readouterr().out
    assert "1/2: criada gerada-1" in texto
    assert "2/2: falhou - falhou" in texto
    assert "\x1b" not in texto
    assert len(salvos) == 1
    assert len(historico) == 2


def test_executar_geracao_rejeita_quantidade_invalida():
    with pytest.raises(ValueError, match="maior que zero"):
        cli.executar_geracao("texto", "Matematica", "Geometria", 0, None)


def test_mostrar_questoes_geradas(monkeypatch, capsys):
    questoes = [
        {"id_questao": "g1", "verificada": "sim", "area": "Matematica", "assunto": "A"},
        {"id_questao": "g2", "verificada": "nao", "area": "Natureza", "assunto": "B"},
    ]
    monkeypatch.setattr(cli, "listar_questoes_geradas", lambda: questoes)

    cli.mostrar_questoes_geradas()
    texto = capsys.readouterr().out
    assert "g1 | verificada" in texto
    assert "g2 | pendente" in texto

    cli.mostrar_questoes_geradas(apenas_pendentes=True)
    texto = capsys.readouterr().out
    assert "g1" not in texto
    assert "g2" in texto


def test_mostrar_questoes_geradas_vazio(monkeypatch, capsys):
    monkeypatch.setattr(cli, "listar_questoes_geradas", lambda: [])
    cli.mostrar_questoes_geradas()
    assert "Nenhuma questao gerada" in capsys.readouterr().out


def _rodar_main(monkeypatch, argv, escolhas=None, entradas=None):
    monkeypatch.setattr(cli.sys, "argv", argv)
    if escolhas is not None:
        sequencia = iter(escolhas)
        monkeypatch.setattr(cli, "mostrar_menu_principal", lambda: next(sequencia))
    if entradas is not None:
        valores = iter(entradas)
        monkeypatch.setattr("builtins.input", lambda _="": next(valores))
    cli.main()


def test_main_menu_sair(monkeypatch, capsys):
    _rodar_main(monkeypatch, ["main.py"], escolhas=["0"])
    assert "Ate a proxima" in capsys.readouterr().out


def test_main_menu_por_ano(monkeypatch):
    chamadas = []
    monkeypatch.setattr(cli, "listar_anos_disponiveis", lambda: [2022, 2023])
    monkeypatch.setattr(cli, "executar_simulado", lambda **kwargs: chamadas.append(kwargs))
    _rodar_main(monkeypatch, ["main.py"], escolhas=["1", "0"], entradas=["2"])
    assert chamadas == [{"ano": 2023}]


def test_main_menu_por_area(monkeypatch):
    chamadas = []
    monkeypatch.setattr(cli, "listar_areas_disponiveis", lambda: ["Matematica"])
    monkeypatch.setattr(cli, "executar_simulado", lambda **kwargs: chamadas.append(kwargs))
    _rodar_main(monkeypatch, ["main.py"], escolhas=["2", "0"], entradas=["1"])
    assert chamadas == [{"area": "Matematica"}]


def test_main_menu_por_ano_e_area(monkeypatch):
    chamadas = []
    monkeypatch.setattr(cli, "listar_anos_disponiveis", lambda: [2023])
    monkeypatch.setattr(
        cli, "listar_areas_disponiveis", lambda ano=None: [f"Area-{ano}"]
    )
    monkeypatch.setattr(cli, "executar_simulado", lambda **kwargs: chamadas.append(kwargs))
    _rodar_main(monkeypatch, ["main.py"], escolhas=["3", "0"], entradas=["1", "1"])
    assert chamadas == [{"ano": 2023, "area": "Area-2023"}]


def test_main_menu_por_nivel(monkeypatch):
    chamadas = []
    monkeypatch.setattr(cli, "listar_niveis_disponiveis", lambda: ["facil"])
    monkeypatch.setattr(cli, "executar_simulado", lambda **kwargs: chamadas.append(kwargs))
    _rodar_main(monkeypatch, ["main.py"], escolhas=["4", "0"], entradas=["1"])
    assert chamadas == [{"nivel": "facil"}]


def test_main_menu_por_habilidade(monkeypatch, tmp_path):
    processed = tmp_path / "processed"
    processed.mkdir()
    (processed / "questoes_2023.json").write_text(
        json.dumps([_questao("q1")]), encoding="utf-8"
    )
    monkeypatch.setattr(cli, "PROCESSED_DIR", processed)
    chamadas = []
    monkeypatch.setattr(cli, "executar_simulado", lambda **kwargs: chamadas.append(kwargs))
    _rodar_main(monkeypatch, ["main.py"], escolhas=["5", "0"], entradas=["1"])
    assert chamadas == [{"habilidade": "H1"}]


def test_main_menu_habilidade_indisponivel(monkeypatch, tmp_path, capsys):
    processed = tmp_path / "processed"
    processed.mkdir()
    monkeypatch.setattr(cli, "PROCESSED_DIR", processed)
    _rodar_main(monkeypatch, ["main.py"], escolhas=["5", "0"])
    assert "Nenhuma habilidade disponivel" in capsys.readouterr().out


def test_main_menu_estatisticas(monkeypatch):
    chamadas = []
    monkeypatch.setattr(cli, "mostrar_stats_banco", lambda: chamadas.append(True))
    _rodar_main(monkeypatch, ["main.py"], escolhas=["6", "0"])
    assert chamadas == [True]


def test_main_menu_opcao_invalida(monkeypatch, capsys):
    _rodar_main(monkeypatch, ["main.py"], escolhas=["9", "0"])
    assert "Opcao invalida" in capsys.readouterr().out


def test_main_menu_entradas_invalidas(monkeypatch, capsys):
    monkeypatch.setattr(cli, "listar_anos_disponiveis", lambda: [2023])
    _rodar_main(monkeypatch, ["main.py"], escolhas=["1", "0"], entradas=["abc"])
    assert "Digite um numero valido" in capsys.readouterr().out


def test_main_menu_opcao_fora_da_lista(monkeypatch, capsys):
    monkeypatch.setattr(cli, "listar_anos_disponiveis", lambda: [2023])
    _rodar_main(monkeypatch, ["main.py"], escolhas=["1", "0"], entradas=["9"])
    assert "Opcao invalida" in capsys.readouterr().out


def test_main_menu_ano_e_area_invalidos(monkeypatch, capsys):
    monkeypatch.setattr(cli, "listar_anos_disponiveis", lambda: [2023])
    monkeypatch.setattr(cli, "listar_areas_disponiveis", lambda **_: ["Matematica"])
    _rodar_main(monkeypatch, ["main.py"], escolhas=["3", "3", "0"], entradas=["9", "1", "9"])
    saida = capsys.readouterr().out
    assert saida.count("Opcao invalida") >= 2


def test_main_simulado_por_argumentos(monkeypatch):
    chamadas = []
    monkeypatch.setattr(cli, "executar_simulado", lambda **kwargs: chamadas.append(kwargs) or True)
    _rodar_main(
        monkeypatch,
        ["main.py", "simulado", "--demo", "--ano", "2023", "--quantidade", "2"],
    )
    assert chamadas[0]["demo"] is True
    assert chamadas[0]["ano"] == 2023
    assert chamadas[0]["quantidade"] == 2


def test_main_simulado_sem_questoes_sai_com_erro(monkeypatch):
    monkeypatch.setattr(cli, "executar_simulado", lambda **_: False)
    with pytest.raises(SystemExit) as exc:
        _rodar_main(monkeypatch, ["main.py", "simulado"])
    assert exc.value.code == 1


def test_main_compatibilidade_com_flags(monkeypatch):
    chamadas = []
    monkeypatch.setattr(cli, "executar_simulado", lambda **kwargs: chamadas.append(kwargs) or True)
    _rodar_main(monkeypatch, ["main.py", "--ano", "2022", "--area", "Humanas"])
    assert chamadas[0]["ano"] == 2022
    assert chamadas[0]["area"] == "Humanas"


def test_main_compatibilidade_sem_questoes(monkeypatch):
    monkeypatch.setattr(cli, "executar_simulado", lambda **_: False)
    with pytest.raises(SystemExit) as exc:
        _rodar_main(monkeypatch, ["main.py", "--ano", "2022"])
    assert exc.value.code == 1


def test_main_gerar_com_texto(monkeypatch):
    chamadas = []
    monkeypatch.setattr(
        cli, "executar_geracao", lambda *args: chamadas.append(args)
    )
    _rodar_main(
        monkeypatch,
        [
            "main.py",
            "gerar",
            "--area",
            "Matematica",
            "--assunto",
            "Geometria",
            "--texto",
            "texto base",
            "--provider",
            "groq",
        ],
    )
    assert chamadas[0] == ("texto base", "Matematica", "Geometria", 1, None, "groq")


def test_main_gerar_com_arquivo(monkeypatch, tmp_path):
    arquivo = tmp_path / "base.txt"
    arquivo.write_text("conteudo do arquivo", encoding="utf-8")
    chamadas = []
    monkeypatch.setattr(
        cli, "executar_geracao", lambda *args: chamadas.append(args)
    )
    _rodar_main(
        monkeypatch,
        [
            "main.py",
            "gerar",
            "--area",
            "Natureza",
            "--assunto",
            "Fisica",
            "--arquivo",
            str(arquivo),
        ],
    )
    assert chamadas[0][0] == "conteudo do arquivo"


def test_main_gerar_quantidade_invalida(monkeypatch):
    with pytest.raises(SystemExit) as exc:
        _rodar_main(
            monkeypatch,
            [
                "main.py",
                "gerar",
                "--area",
                "Matematica",
                "--assunto",
                "Geometria",
                "--texto",
                "x",
                "--quantidade",
                "0",
            ],
        )
    assert exc.value.code == 2


def test_main_verificar_encontrada(monkeypatch, capsys):
    monkeypatch.setattr(cli, "verificar_questao_gerada", lambda _: {"id_questao": "g1"})
    _rodar_main(monkeypatch, ["main.py", "verificar", "g1"])
    assert "verificada e liberada" in capsys.readouterr().out


def test_main_verificar_nao_encontrada(monkeypatch, capsys):
    monkeypatch.setattr(cli, "verificar_questao_gerada", lambda _: None)
    with pytest.raises(SystemExit) as exc:
        _rodar_main(monkeypatch, ["main.py", "verificar", "sumiu"])
    assert exc.value.code == 1
    assert "nao encontrada" in capsys.readouterr().out


def test_main_geradas(monkeypatch):
    chamadas = []
    monkeypatch.setattr(cli, "mostrar_questoes_geradas", lambda pendentes: chamadas.append(pendentes))
    _rodar_main(monkeypatch, ["main.py", "geradas", "--pendentes"])
    assert chamadas == [True]


def test_main_web(monkeypatch):
    chamadas = []
    monkeypatch.setattr(web_mod, "executar", lambda **kwargs: chamadas.append(kwargs))
    _rodar_main(
        monkeypatch,
        ["main.py", "web", "--port", "5051", "--sem-navegador", "--demo"],
    )
    assert chamadas == [
        {
            "host": "127.0.0.1",
            "port": 5051,
            "abrir_navegador": False,
            "demo": True,
        }
    ]
