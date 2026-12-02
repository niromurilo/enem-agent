"""Módulo para processar microdados do INEP (arquivos de itens da prova).

Lê o arquivo ITENS_PROVA_XXXX.csv dos microdados do ENEM e faz a ligação
com as questões da API pública (api.enem.dev) pelo gabarito e posição.
"""

from __future__ import annotations

import csv
import zipfile
from pathlib import Path
from typing import Any

MAPEAMENTO_DISCIPLINA = {
    "ciencias-humanas": "Humanas",
    "ciencias-natureza": "Natureza",
    "linguagens": "Linguagens",
    "matematica": "Matematica",
}


def extrair_itens_prova(ano: int, caminho_zip: str | Path) -> list[dict]:
    """Extrai o arquivo ITENS_PROVA_XXXX.csv dos microdados do INEP.

    Aceita tanto um ZIP contendo o CSV quanto o CSV direto.
    Retorna uma lista de dicionários com as colunas relevantes.
    """
    caminho = Path(caminho_zip)

    if caminho.suffix.lower() == ".zip":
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
                conteudo = arquivo.read().decode("latin-1")
    else:
        # CSV direto (ja extraido)
        with open(caminho, encoding="latin-1") as arquivo:
            conteudo = arquivo.read()

    linhas = conteudo.splitlines()
    leitor = csv.DictReader(linhas, delimiter=";")

    questoes: list[dict[str, Any]] = []
    for linha in leitor:
        questoes.append(
            {
                "codigo_item": str(linha.get("CO_ITEM", "")).strip(),
                "area": str(linha.get("SG_AREA", "")).strip(),
                "posicao": int(str(linha.get("CO_POSICAO", "0") or "0")),
                "gabarito": str(linha.get("TX_GABARITO", "")).strip().upper(),
                "codigo_prova": str(linha.get("TX_COR", "")).strip(),
                "habilidade": str(linha.get("CO_HABILIDADE", "")).strip(),
                "parametro_b": (
                    float(str(linha.get("NU_PARAM_B", "0") or "0"))
                    if str(linha.get("NU_PARAM_B", "0") or "0").replace(".", "", 1).isdigit()
                    else None
                ),
                "idioma": str(linha.get("TP_LINGUA", "")).strip(),
            }
        )

    return questoes


def ligar_questoes_api_inep(
    questoes_api: list[dict], questoes_inep: list[dict]
) -> list[dict]:
    """Liga questões da API aos itens do INEP pela posição e gabarito.

    Para cada questão da API, busca o item do INEP com mesma posição e gabarito.
    Retorna a lista de questões da API com os campos do INEP adicionados.
    """
    # Indexar itens do INEP por (posicao, gabarito)
    indice_inep: dict[tuple[int, str], list[dict]] = {}
    for item in questoes_inep:
        chave = (item["posicao"], item["gabarito"])
        if chave not in indice_inep:
            indice_inep[chave] = []
        indice_inep[chave].append(item)

    resultado = []
    for q in questoes_api:
        numero = q.get("numero")
        gabarito = q.get("gabarito", "").upper()
        chave = (numero, gabarito)

        matches = indice_inep.get(chave, [])
        if len(matches) == 1:
            item = matches[0]
            q["caderno"] = item["codigo_prova"]
            q["habilidade"] = item["habilidade"]
            q["parametro_b"] = item["parametro_b"]
            q["ligado_inep"] = True
        else:
            q["caderno"] = None
            q["habilidade"] = None
            q["parametro_b"] = None
            q["ligado_inep"] = False

        resultado.append(q)

    return resultado


def calcular_niveis_por_area(
    questoes: list[dict],
) -> dict[str, dict[str, float | int | None]]:
    """Calcula níveis (fácil, médio, difícil) por área usando tercis do parâmetro B.

    Retorna um dicionário mapeando área -> {facil_limite, medio_limite, total}.
    """
    from statistics import quantiles

    por_area: dict[str, list[float]] = {}
    for q in questoes:
        area = q.get("area")
        pb = q.get("parametro_b")
        if area is not None and pb is not None:
            por_area.setdefault(area, []).append(pb)

    niveis: dict[str, dict[str, float | int | None]] = {}
    for area, valores in por_area.items():
        if len(valores) >= 3:
            qs = quantiles(valores, n=3)
            niveis[area] = {
                "facil_limite": qs[0],
                "medio_limite": qs[1],
                "total": len(valores),
            }
        else:
            niveis[area] = {
                "facil_limite": None,
                "medio_limite": None,
                "total": len(valores),
            }

    return niveis


def classificar_nivel_questao(
    pb: float | None, niveis_area: dict[str, float | int | None] | None
) -> str | None:
    """Classifica uma questão individual em fácil/médio/difícil pelo PB e tercis da área."""
    if pb is None or niveis_area is None:
        return None
    facil = niveis_area.get("facil_limite")
    medio = niveis_area.get("medio_limite")
    if facil is None or medio is None:
        return None
    if pb <= facil:
        return "facil"
    if pb <= medio:
        return "medio"
    return "dificil"


def classificar_todas_questoes(
    questoes: list[dict], niveis_por_area: dict[str, dict[str, float | int | None]]
) -> list[dict]:
    """Aplica a classificação de nível a todas as questões de uma lista."""
    resultado: list[dict] = []
    for q in questoes:
        q = dict(q)  # não mutar o original
        area = q.get("area")
        pb = q.get("parametro_b")
        niveis_area = niveis_por_area.get(area) if area is not None else None
        q["nivel"] = classificar_nivel_questao(pb, niveis_area)
        resultado.append(q)
    return resultado
