"""Etapa 2: Processamento dos microdados do INEP (itens da prova).

Lê o arquivo ITENS_PROVA_XXXX.csv dos microdados oficiais do INEP e faz a
ligacao com as questoes da API pública (api.enem.dev).

Uso:
    python -m scripts.etapa2_inep <ano> [caminho_zip_inep]
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.data_enem import processar_ano_com_inep


def listar_colunas_inep(ano: int, caminho_zip: str | Path) -> list[str]:
    """Lê apenas o cabeçalho do ITENS_PROVA_XXXX.csv e retorna as colunas."""
    import csv
    import zipfile

    caminho = Path(caminho_zip)

    with zipfile.ZipFile(caminho, "r") as zip_ref:
        nomes = zip_ref.namelist()
        nome_encontrado = None
        for nome in nomes:
            if nome.upper().endswith(f"ITENS_PROVA_{ano}.CSV".upper()):
                nome_encontrado = nome
                break

        if nome_encontrado is None:
            raise FileNotFoundError(
                f"Arquivo ITENS_PROVA_{ano}.csv não encontrado no ZIP"
            )

        with zip_ref.open(nome_encontrado) as arquivo:
            primeira_linha = arquivo.readline().decode("latin-1")

    leitor = csv.reader([primeira_linha], delimiter=";")
    colunas = next(leitor)
    return [c.strip() for c in colunas]


def main() -> None:
    if len(sys.argv) < 2:
        print("Uso: python -m scripts.etapa2_inep <ano> [caminho_zip_inep]")
        sys.exit(1)

    ano = int(sys.argv[1])
    caminho_zip = sys.argv[2] if len(sys.argv) > 2 else None

    # 1. Se tiver ZIP, listar colunas reais
    if caminho_zip:
        print(f"=== Colunas do ITENS_PROVA_{ano}.csv ===")
        try:
            colunas = listar_colunas_inep(ano, caminho_zip)
            for i, col in enumerate(colunas):
                print(f"  {i+1:3d}. {col}")
        except Exception as e:
            print(f"  ERRO ao ler colunas: {e}")

    # 2. Processar o ano com ou sem INEP
    resultado = processar_ano_com_inep(ano, caminho_zip)

    print(f"\n=== Resultado ano {ano} ===")
    print(f"  Total de questoes: {resultado['total_questoes']}")
    print(f"  Ligadas ao INEP: {resultado['ligadas_inep']}")
    print(f"  Por area: {resultado['por_area']}")
    print(f"  Por nivel: {resultado['por_nivel']}")


if __name__ == "__main__":
    main()
