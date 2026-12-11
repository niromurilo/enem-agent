"""Permite executar a interface web com ``python -m src.web``.

Exemplos:

    python -m src.web
    python -m src.web --demo --sem-navegador --port 5050
    python -m src.web --host 0.0.0.0 --port 5000
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from src.web import executar


def criar_parser() -> argparse.ArgumentParser:
    """Cria o parser com os mesmos padrões do comando ``web`` da CLI."""
    parser = argparse.ArgumentParser(
        description="Interface web local do enem-agent.",
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Endereço de escuta (padrão: 127.0.0.1, apenas local)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=5000,
        help="Porta do servidor (padrão: 5000)",
    )
    parser.add_argument(
        "--sem-navegador",
        action="store_true",
        help="Não abrir o navegador automaticamente",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Abrir com as questões de exemplo, sem baixar o banco oficial",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> None:
    """Lê os argumentos e sobe a interface web local."""
    args = criar_parser().parse_args(argv)
    executar(
        host=args.host,
        port=args.port,
        abrir_navegador=not args.sem_navegador,
        demo=args.demo,
    )


if __name__ == "__main__":
    main()
