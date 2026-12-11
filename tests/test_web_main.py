"""Testes do ponto de entrada ``python -m src.web``."""

from __future__ import annotations

from src.web import __main__ as web_main


def test_parser_usa_padroes_da_cli():
    args = web_main.criar_parser().parse_args([])

    assert args.host == "127.0.0.1"
    assert args.port == 5000
    assert args.sem_navegador is False
    assert args.demo is False


def test_parser_aceita_opcoes():
    args = web_main.criar_parser().parse_args(
        ["--host", "0.0.0.0", "--port", "5050", "--sem-navegador", "--demo"]
    )

    assert args.host == "0.0.0.0"
    assert args.port == 5050
    assert args.sem_navegador is True
    assert args.demo is True


def test_main_repassa_opcoes_para_executar(monkeypatch):
    chamadas: dict[str, object] = {}

    def executar_falso(**kwargs: object) -> None:
        chamadas.update(kwargs)

    monkeypatch.setattr(web_main, "executar", executar_falso)

    web_main.main(["--port", "5050", "--sem-navegador", "--demo"])

    assert chamadas == {
        "host": "127.0.0.1",
        "port": 5050,
        "abrir_navegador": False,
        "demo": True,
    }
