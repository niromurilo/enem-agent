"""Baixa questoes do ENEM da API publica (api.enem.dev).

- Consulta https://api.enem.dev/v1/exams/{ano}/questions
- Cacheia resposta bruta em data/raw/enem_dev/<ano>/pagina_N.json
- Pausa de 1 segundo entre requisicoes
- Retomada: nao baixa novamente o que ja existe em cache
- Sem LLM
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any

import requests

from src.config import PROCESSED_DIR, RAW_DIR

BASE_URL = "https://api.enem.dev/v1"
CACHE_DIR = RAW_DIR / "enem_dev"


def baixar_pagina_questoes(
    ano: int, pagina: int = 0, limite: int = 50, timeout: int = 15
) -> dict[str, Any]:
    """Baixa uma pagina de questoes de um ano especifico."""
    url = f"{BASE_URL}/exams/{ano}/questions"
    params = {"limit": limite, "offset": pagina * limite}
    resposta = requests.get(url, params=params, timeout=timeout)
    resposta.raise_for_status()
    return resposta.json()


def salvar_cache(ano: int, pagina: int, dados: dict) -> None:
    """Salva resposta bruta da API em cache local."""
    ano_dir = CACHE_DIR / str(ano)
    ano_dir.mkdir(parents=True, exist_ok=True)
    caminho = ano_dir / f"pagina_{pagina}.json"
    with open(caminho, "w", encoding="utf-8") as arquivo:
        json.dump(dados, arquivo, ensure_ascii=False, indent=2)


def cache_existe(ano: int, pagina: int) -> bool:
    """Verifica se ja existe cache para essa pagina do ano."""
    caminho = CACHE_DIR / str(ano) / f"pagina_{pagina}.json"
    return caminho.exists()


def baixar_ano(ano: int, limite_por_pagina: int = 50) -> list[dict]:
    """Baixa todas questoes de um ano, com cache e retomada.

    Remove duplicatas por (numero, idioma) — a API repete registros
    idênticos nos numeros 50, 100 e 150 em quase todos os anos.
    """
    todas_questoes: list[dict] = []
    pagina = 0

    while True:
        if cache_existe(ano, pagina):
            print(f"  [cache] Ano {ano}, pagina {pagina} ja existe. Pulando.")
            with open(
                CACHE_DIR / str(ano) / f"pagina_{pagina}.json", encoding="utf-8"
            ) as arquivo:
                dados_pagina = json.load(arquivo)
        else:
            print(f"  [baixando] Ano {ano}, pagina {pagina}...")
            dados_pagina = baixar_pagina_questoes(ano, pagina, limite_por_pagina)
            salvar_cache(ano, pagina, dados_pagina)

        questoes_pagina = dados_pagina.get("questions", [])
        todas_questoes.extend(questoes_pagina)

        metadata = dados_pagina.get("metadata", {})
        tem_mais = metadata.get("hasMore", False)

        if not tem_mais or len(questoes_pagina) == 0:
            break

        pagina += 1
        time.sleep(1)  # pausa de 1 segundo entre requisicoes

    # Deduplica por (numero, idioma), mantendo o primeiro registro
    vistos: dict[tuple[int, str], dict] = {}
    duplicados: list[int] = []
    for q in todas_questoes:
        indice = q.get("index")
        if not isinstance(indice, int):
            continue
        chave = (indice, str(q.get("language", "")))
        if chave in vistos:
            duplicados.append(indice)
        else:
            vistos[chave] = q

    if duplicados:
        print(
            f"  [dedup] {len(duplicados)} registros duplicados removidos: "
            f"{sorted(set(duplicados))}"
        )

    return list(vistos.values())


MAPEAMENTO_DISCIPLINA = {
    "ciencias-humanas": "Humanas",
    "ciencias-natureza": "Natureza",
    "linguagens": "Linguagens",
    "matematica": "Matematica",
}

MAPEAMENTO_AREA_INEP = {
    "Matematica": "MT",
    "Linguagens": "LC",
    "Natureza": "CN",
    "Humanas": "CH",
}


def converter_para_schema(questao_bruta: dict, ano: int) -> dict:
    """Converte questao bruta da API para o schema do enem-agent."""
    disciplina = questao_bruta.get("discipline", "")
    area = MAPEAMENTO_DISCIPLINA.get(disciplina, "nao_classificada")
    area_inep = MAPEAMENTO_AREA_INEP.get(area)

    alternativas = questao_bruta.get("alternatives", [])
    alt_dict: dict[str, str] = {}
    for alt in alternativas:
        letra = alt.get("letter", "")
        texto = alt.get("text", "")
        alt_dict[f"alternativa_{letra.lower()}"] = texto

    gabarito = questao_bruta.get("correctAlternative", "")
    contexto = questao_bruta.get("context") or ""
    comando = questao_bruta.get("alternativesIntroduction", "") or ""

    # O enunciado final junta contexto + comando quando ambos existem
    if contexto and comando:
        enunciado = f"{contexto}\n\n{comando}"
    elif contexto:
        enunciado = contexto
    elif comando:
        enunciado = comando
    else:
        enunciado = ""

    files = questao_bruta.get("files", [])
    tem_imagem = len(files) > 0

    return {
        "id_questao": f"{ano}-{questao_bruta.get('index', 0)}",
        "ano": ano,
        "caderno": None,
        "numero": questao_bruta.get("index"),
        "area": area,
        "area_inep": area_inep,
        "assunto": "",
        "dificuldade": "",
        "comando_questao": comando,
        "habilidade": None,
        "nivel": None,
        "parametro_b": None,
        "fonte": "enem_dev",
        "enunciado": enunciado,
        "alternativa_a": alt_dict.get("alternativa_a", ""),
        "alternativa_b": alt_dict.get("alternativa_b", ""),
        "alternativa_c": alt_dict.get("alternativa_c", ""),
        "alternativa_d": alt_dict.get("alternativa_d", ""),
        "alternativa_e": alt_dict.get("alternativa_e", ""),
        "gabarito": gabarito,
        "explicacao": "",
        "tem_imagem": tem_imagem,
        "imagens": [str(f) for f in files] if files else [],
        "origem": "oficial",
        "verificada": "nao",
    }


def salvar_processado(questoes: list[dict], ano: int) -> None:
    """Salva questoes ja convertidas para o schema em data/processed."""
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    caminho = PROCESSED_DIR / f"questoes_{ano}.json"
    with open(caminho, "w", encoding="utf-8") as arquivo:
        json.dump(questoes, arquivo, ensure_ascii=False, indent=2)
    print(f"  [salvo] {caminho} ({len(questoes)} questoes)")


def baixar_e_converter_ano(ano: int) -> dict:
    """Baixa um ano inteiro, converte para schema e salva."""
    print(f"\n=== Baixando ano {ano} ===")
    questoes_brutas = baixar_ano(ano)
    print(f"  Total baixado: {len(questoes_brutas)} questoes")

    questoes_convertidas = [
        converter_para_schema(q, ano) for q in questoes_brutas
    ]
    salvar_processado(questoes_convertidas, ano)

    por_area: dict[str, int] = {}
    for q in questoes_convertidas:
        area = q["area"]
        por_area[area] = por_area.get(area, 0) + 1

    print("  Questoes por area:")
    for area, contagem in sorted(por_area.items()):
        print(f"    {area}: {contagem}")

    return {
        "ano": ano,
        "total_questoes": len(questoes_convertidas),
        "por_area": por_area,
    }


def processar_ano_com_inep(
    ano: int, caminho_zip_inep: str | Path | None = None
) -> dict:
    """Baixa um ano da API, converte e faz ligacao com microdados do INEP.

    Se caminho_zip_inep for fornecido, faz a ligacao com os itens do INEP
    para preencher caderno, habilidade e parametro_b.
    """
    from .inep_microdados import (
        calcular_niveis_por_area,
        classificar_todas_questoes,
        extrair_itens_prova,
        ligar_questoes_api_inep,
    )

    print(f"\n=== Processando ano {ano} com INEP ===")
    questoes_api = baixar_ano(ano)
    questoes = [converter_para_schema(q, ano) for q in questoes_api]
    print(f"  Total baixado: {len(questoes)} questoes")

    if caminho_zip_inep is not None:
        print(f"  Lendo microdados do INEP: {caminho_zip_inep}")
        questoes_inep = extrair_itens_prova(ano, caminho_zip_inep)
        print(f"  Itens do INEP lidos: {len(questoes_inep)}")

        questoes = ligar_questoes_api_inep(questoes, questoes_inep)

        ligadas = sum(1 for q in questoes if q.get("ligado_inep"))
        print(f"  Questoes ligadas ao INEP: {ligadas}/{len(questoes)}")

    niveis = calcular_niveis_por_area(questoes)
    questoes = classificar_todas_questoes(questoes, niveis)

    por_nivel: dict[str, int] = {}
    for q in questoes:
        n = q.get("nivel")
        if n is not None:
            por_nivel[n] = por_nivel.get(n, 0) + 1

    print("  Questoes por nivel:")
    for nivel, contagem in sorted(por_nivel.items()):
        print(f"    {nivel}: {contagem}")

    salvar_processado(questoes, ano)

    por_area: dict[str, int] = {}
    for q in questoes:
        area = q["area"]
        por_area[area] = por_area.get(area, 0) + 1

    print("  Questoes por area:")
    for area, contagem in sorted(por_area.items()):
        print(f"    {area}: {contagem}")

    return {
        "ano": ano,
        "total_questoes": len(questoes),
        "por_area": por_area,
        "por_nivel": por_nivel,
        "niveis": niveis,
        "ligadas_inep": (
            sum(1 for q in questoes if q.get("ligado_inep"))
            if caminho_zip_inep is not None
            else 0
        ),
    }


if __name__ == "__main__":
    anos = [int(a) for a in sys.argv[1:]] if len(sys.argv) > 1 else [2023, 2022]
    resultados = []
    for ano in anos:
        resultado = baixar_e_converter_ano(ano)
        resultados.append(resultado)

    print("\n=== Resumo ===")
    for r in resultados:
        print(f"Ano {r['ano']}: {r['total_questoes']} questoes")
        for area, contagem in sorted(r["por_area"].items()):
            print(f"  {area}: {contagem}")
