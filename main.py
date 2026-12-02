"""Ponto de entrada do enem-agent.

Executa a interface de linha de comando do src.cli.

Uso:
    python main.py
    python main.py web
    python main.py simulado --ano 2023 --area Matematica --quantidade 10
    python main.py gerar --area Matematica --assunto "Geometria" --texto "Se x + 2 = 5, qual e x?"
    python main.py verificar gerada-abc123
"""

from __future__ import annotations

from src.cli import main
from src.console import configurar_saida_utf8

if __name__ == "__main__":
    configurar_saida_utf8()
    main()
