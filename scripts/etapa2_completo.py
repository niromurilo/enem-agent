"""Etapa 2 completa: Niveis de dificuldade por area (abordagem 3 - ligacao por dia).

Fluxo:
1. Carrega questoes da API (cache em data/raw/enem_dev/<ano>/)
2. Carrega ITENS_PROVA_XXXX.csv dos microdados do INEP
3. Para cada area do INEP, encontra o melhor CO_PROVA por coincidencia de gabarito
4. Liga questoes da API ao INEP por posicao absoluta (numero da prova)
5. Valida: >=98% de coincidencia de gabarito por dia
6. Corrige area usando SG_AREA do INEP
7. Calcula niveis por tercis do parametro B dentro de cada area
8. Salva niveis em data/processed/niveis_<ano>.json
9. Salva questoes com niveis em data/processed/questoes_<ano>.json
"""

from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path
from statistics import quantiles
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import PROCESSED_DIR, RAW_DIR

_MAPEAMENTO_AREA_API_PARA_INEP = {
    "Matematica": "MT",
    "Linguagens": "LC",
    "Natureza": "CN",
    "Humanas": "CH",
}

_NOMES_AREA_INEP = {
    "LC": "Linguagens",
    "CH": "Humanas",
    "CN": "Natureza",
    "MT": "Matematica",
}

_AREAS_POR_DIA = {
    1: ["LC", "CH"],  # Dia 1: Linguagens depois Humanas
    2: ["CN", "MT"],  # Dia 2: Natureza depois Matematica
}

_LIMIAR_COINCIDENCIA = 0.98


def carregar_itens_inep(caminho_csv: str | Path) -> list[dict]:
    """Carrega itens do arquivo ITENS_PROVA_XXXX.csv do INEP."""
    itens: list[dict] = []
    with open(caminho_csv, encoding="latin-1") as arquivo:
        leitor = csv.DictReader(arquivo, delimiter=";")
        for linha in leitor:
            pb_str = str(linha.get("NU_PARAM_B", "0") or "0")
            itens.append(
                {
                    "posicao": int(str(linha.get("CO_POSICAO", "0") or "0")),
                    "gabarito": str(linha.get("TX_GABARITO", "")).strip().upper(),
                    "area": str(linha.get("SG_AREA", "")).strip(),
                    "coprova": str(linha.get("CO_PROVA", "")).strip(),
                    "cor": str(linha.get("TX_COR", "")).strip(),
                    "habilidade": str(linha.get("CO_HABILIDADE", "")).strip(),
                    "parametro_b": (
                        float(pb_str)
                        if pb_str.replace(".", "", 1).isdigit()
                        else None
                    ),
                }
            )
    return itens


def encontrar_melhor_coprova_por_area(
    itens_inep: list[dict],
    questoes_api: list[dict],
    area_inep: str,
) -> dict[str, Any]:
    """Encontra o melhor CO_PROVA para uma area do INEP.

    Compara gabaritos por posicao absoluta entre o INEP e a API.
    """
    itens_area = [i for i in itens_inep if i["area"] == area_inep]
    provas_area = set(i["coprova"] for i in itens_area)

    questoes_area = [
        q
        for q in questoes_api
        if _MAPEAMENTO_AREA_API_PARA_INEP.get(q.get("area", "")) == area_inep
    ]

    resultados: list[dict] = []
    for coprova in sorted(provas_area):
        itens_prova = [i for i in itens_area if i["coprova"] == coprova]
        indice = {i["posicao"]: i["gabarito"] for i in itens_prova}

        iguais = 0
        total = 0
        for q in questoes_area:  # CORRIGIDO: iterar sobre questoes_area, nao questoes_api
            pos = q.get("numero")
            if pos in indice:
                total += 1
                if indice[pos] == q.get("gabarito", "").upper():
                    iguais += 1

        taxa = iguais / total if total > 0 else 0
        resultados.append(
            {
                "coprova": coprova,
                "taxa": taxa,
                "iguais": iguais,
                "total": total,
            }
        )

    resultados.sort(key=lambda x: -x["taxa"])
    if resultados:
        return resultados[0]
    return {"coprova": None, "taxa": 0, "iguais": 0, "total": 0}


def construir_indice_completo(
    itens_inep: list[dict],
    melhores_por_area: dict[str, dict],
) -> dict[int, dict]:
    """Constrói índice posição -> {gabarito, area_inep, coprova, cor_caderno, habilidade, parametro_b}."""
    indice: dict[int, dict] = {}
    for area_inep, r in melhores_por_area.items():
        coprova = r.get("coprova")
        if coprova is None:
            continue
        for item in itens_inep:
            if item["coprova"] == coprova and item["area"] == area_inep:
                indice[item["posicao"]] = {
                    "gabarito": item["gabarito"],
                    "area_inep": item["area"],
                    "coprova": item["coprova"],
                    "cor_caderno": item.get("cor", ""),
                    "habilidade": item["habilidade"],
                    "parametro_b": item["parametro_b"],
                }
    return indice


def ligar_questoes_inep(
    questoes_api: list[dict],
    indice_completo: dict[int, dict],
) -> tuple[list[dict], dict[str, Any]]:
    """Liga questões da API ao INEP por posição absoluta."""
    ligadas = 0
    nao_ligadas = 0
    gabaritos_iguais = 0
    gabaritos_diferentes: list[dict] = []
    areas_corrigidas: list[dict] = []
    sem_parametro_b: list[dict] = []

    for q in questoes_api:
        pos = q.get("numero")
        gab_api = str(q.get("gabarito", "")).upper()

        if pos in indice_completo:
            info = indice_completo[pos]
            ligadas += 1

            # Corrigir área usando a do INEP
            area_inep_nome = _NOMES_AREA_INEP.get(info["area_inep"])
            if area_inep_nome and q.get("area") != area_inep_nome:
                areas_corrigidas.append(
                    {
                        "numero": pos,
                        "area_api": q.get("area"),
                        "area_inep": area_inep_nome,
                    }
                )
                q["area"] = area_inep_nome
                q["area_inep"] = info["area_inep"]

            q["caderno"] = info["coprova"]
            q["caderno_cor"] = info.get("cor_caderno", None)

            # Questão anulada no INEP (gabarito X ou sem parametro_b): não recebe B nem habilidade
            gab_inep = info["gabarito"]
            pb = info["parametro_b"]
            hab = info["habilidade"]

            if gab_inep == "X" or pb is None:
                q["ligado_inep"] = True
                q["gabarito_inep_divergente"] = (
                    gab_inep != gab_api and gab_inep != "X"
                )
                q["habilidade"] = None
                q["parametro_b"] = None
                q["nivel"] = "nao_classificado"
                if pb is None:
                    sem_parametro_b.append({"numero": pos, "area": q["area"], "coprova": info["coprova"]})
            else:
                if gab_inep == gab_api:
                    gabaritos_iguais += 1
                else:
                    gabaritos_diferentes.append(
                        {
                            "numero": pos,
                            "area_api": q.get("area"),
                            "area_inep": info["area_inep"],
                            "gabarito_api": gab_api,
                            "gabarito_inep": gab_inep,
                            "coprova": info["coprova"],
                        }
                    )
                    q["gabarito_inep_divergente"] = True

                q["habilidade"] = hab
                q["parametro_b"] = pb
                q["ligado_inep"] = True
        else:
            nao_ligadas += 1
            q["ligado_inep"] = False

    total = len(questoes_api)
    taxa = gabaritos_iguais / ligadas if ligadas > 0 else 0

    resumo = {
        "total": total,
        "ligadas": ligadas,
        "nao_ligadas": nao_ligadas,
        "gabaritos_iguais": gabaritos_iguais,
        "taxa_gabarito": taxa,
        "gabaritos_diferentes": gabaritos_diferentes,
        "areas_corrigidas": areas_corrigidas,
        "sem_parametro_b": sem_parametro_b,
    }
    return questoes_api, resumo


def validar_por_dia(
    questoes_api: list[dict],
    indice_completo: dict[int, dict],
) -> dict[int, dict]:
    """Valida coincidencia de gabarito por dia (1 e 2)."""
    resultado: dict[int, dict] = {}

    for dia, areas in _AREAS_POR_DIA.items():
        iguais = 0
        total = 0

        for q in questoes_api:
            area_inep = q.get("area_inep")
            if area_inep not in areas:
                continue

            pos = q.get("numero")
            if pos not in indice_completo:
                continue

            total += 1
            if indice_completo[pos]["gabarito"] == q.get("gabarito", "").upper():
                iguais += 1

        taxa = iguais / total if total > 0 else 0
        resultado[dia] = {
            "iguais": iguais,
            "total": total,
            "taxa": taxa,
            "aprovado": taxa >= _LIMIAR_COINCIDENCIA,
        }

    return resultado


def calcular_niveis_por_area(
    questoes: list[dict],
) -> dict[str, dict]:
    """Calcula niveis por tercis do parametro B dentro de cada area."""
    por_area: dict[str, list[float]] = defaultdict(list)

    for q in questoes:
        pb = q.get("parametro_b")
        area = q.get("area")
        if pb is not None and area is not None:
            por_area[area].append(pb)

    niveis: dict[str, dict] = {}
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


def classificar_nivel(
    pb: float | None,
    niveis_area: dict | None,
) -> str | None:
    """Classifica nivel (facil/medio/dificil) pelo parametro B."""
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


def salvar_niveis_config(
    niveis: dict[str, dict],
    ano: int,
) -> None:
    """Salva limites de nivel em data/processed/niveis_<ano>.json."""
    caminho = PROCESSED_DIR / f"niveis_{ano}.json"
    caminho.parent.mkdir(parents=True, exist_ok=True)
    serializavel = {}
    for area, dados in niveis.items():
        serializavel[area] = {
            "facil_limite": dados["facil_limite"],
            "medio_limite": dados["medio_limite"],
            "total": dados["total"],
        }
    with open(caminho, "w", encoding="utf-8") as arquivo:
        json.dump(serializavel, arquivo, ensure_ascii=False, indent=2)
    print(f"  [salvo] {caminho}")


def processar_ano(
    ano: int,
    caminho_csv_inep: str | Path,
) -> dict[str, Any]:
    """Processa um ano completo: ligacao INEP + niveis."""
    print(f"\n=== ETAPA 2: Ano {ano} ===")

    from src.data_enem import (
        baixar_ano,
        converter_para_schema,
        salvar_processado,
    )

    # 1. Carregar questoes da API
    questoes_api = baixar_ano(ano)
    questoes = [converter_para_schema(q, ano) for q in questoes_api]
    print(f"  Questoes da API: {len(questoes)}")

    # 2. Carregar itens do INEP
    print(f"  Lendo microdados do INEP: {caminho_csv_inep}")
    itens_inep = carregar_itens_inep(caminho_csv_inep)
    print(f"  Itens do INEP: {len(itens_inep)}")

    # 3. Encontrar melhor CO_PROVA por area
    melhores_por_area: dict[str, dict] = {}
    for area_inep in ["LC", "CH", "CN", "MT"]:
        r = encontrar_melhor_coprova_por_area(itens_inep, questoes, area_inep)
        melhores_por_area[area_inep] = r
        taxa = r["taxa"]
        print(
            f"  Area {_NOMES_AREA_INEP[area_inep]} ({area_inep}): "
            f"CO_PROVA={r['coprova']}, "
            f"{r['iguais']:3d}/{r['total']:3d} ({taxa*100:5.1f}%)"
        )

    # 4. Construir indice completo
    indice_completo = construir_indice_completo(itens_inep, melhores_por_area)

    # 5. Ligar questoes
    questoes, resumo = ligar_questoes_inep(questoes, indice_completo)

    print(f"  Ligadas: {resumo['ligadas']}/{resumo['total']}")
    print(
        f"  Gabaritos iguais: {resumo['gabaritos_iguais']} "
        f"({resumo['taxa_gabarito']*100:.1f}%)"
    )
    print(f"  Areas corrigidas: {len(resumo['areas_corrigidas'])}")

    # 6. Validar por dia
    validacao_dia = validar_por_dia(questoes, indice_completo)
    for dia, v in validacao_dia.items():
        status = "APROVADO" if v["aprovado"] else "REPROVADO"
        print(
            f"  Dia {dia}: {v['iguais']:3d}/{v['total']:3d} "
            f"({v['taxa']*100:5.1f}%) - {status}"
        )

    aprovado_todos = all(v["aprovado"] for v in validacao_dia.values())

    niveis = {}
    com_nivel = 0
    sem_nivel = 0

    if not aprovado_todos:
        print("  AVISO: Nem todos os dias atingiram 98%! Todas as questoes ficam com nivel=nao_classificado.")
        # Forçar todas as questoes como nao_classificado quando nao aprovado
        for q in questoes:
            q["nivel"] = "nao_classificado"
            q["habilidade"] = None
            q["parametro_b"] = None
            q["ligado_inep"] = False
            q["caderno"] = None
            q["caderno_cor"] = None
            q["area_inep"] = None
        sem_nivel = len(questoes)
    else:
        print("  OK: Todos os dias atingiram >=98%")
        # 7. Calcular niveis (sempre, para registro)
        niveis = calcular_niveis_por_area(questoes)
        for q in questoes:
            if q.get("parametro_b") is None:
                q["nivel"] = "nao_classificado"
            else:
                q["nivel"] = classificar_nivel(
                    q.get("parametro_b"), niveis.get(q.get("area"))
                )

    # 8. Salvar
    salvar_processado(questoes, ano)
    salvar_niveis_config(niveis, ano)

    # Estatisticas por area
    por_area: dict[str, int] = {}
    por_nivel: dict[str, int] = {}
    com_nivel = 0
    sem_nivel = 0
    cadernos: set[str] = set()
    for q in questoes:
        area = q.get("area")
        por_area[area] = por_area.get(area, 0) + 1
        nivel = q.get("nivel")
        if nivel is not None:
            por_nivel[nivel] = por_nivel.get(nivel, 0) + 1
            if nivel != "nao_classificado":
                com_nivel += 1
            else:
                sem_nivel += 1
        else:
            sem_nivel += 1
        c = q.get("caderno_cor")
        if c:
            cadernos.add(c)

    print("  Questoes por area:")
    for area, contagem in sorted(por_area.items()):
        print(f"    {area}: {contagem}")
    print("  Questoes por nivel:")
    for nivel, contagem in sorted(por_nivel.items()):
        print(f"    {nivel}: {contagem}")
    print(f"  Classificados com nivel: {com_nivel}, nao_classificados: {sem_nivel}")
    print(f"  Cadernos (cores): {sorted(cadernos)}")

    # Mostrar limites reais dos niveis
    print("  Limites de nivel por area (tercis do parametro B):")
    for area, dados in sorted(niveis.items()):
        fl = dados["facil_limite"]
        ml = dados["medio_limite"]
        if fl is None or ml is None:
            print(f"    {area}: dados insuficientes, total={dados['total']}")
        else:
            print(
                f"    {area}: facil<={fl:.4f}, medio<={ml:.4f}, "
                f"total={dados['total']}"
            )

    # Mostrar questoes sem parametro_b
    if resumo["sem_parametro_b"]:
        print(f"  Sem parametro_b ({len(resumo['sem_parametro_b'])}):")
        for item in resumo["sem_parametro_b"][:10]:
            print(f"    posicao {item['numero']}: area={item['area']}, coprova={item['coprova']}")

    # Mostrar gabaritos divergentes
    if resumo["gabaritos_diferentes"]:
        print(f"  Gabaritos divergentes ({len(resumo['gabaritos_diferentes'])}):")
        for item in resumo["gabaritos_diferentes"]:
            print(f"    posicao {item['numero']}: API={item['gabarito_api']}, INEP={item['gabarito_inep']}")

    return {
        "ano": ano,
        "total_questoes": len(questoes),
        "por_area": por_area,
        "por_nivel": por_nivel,
        "niveis": niveis,
        "ligadas_inep": resumo["ligadas"],
        "taxa_gabarito": resumo["taxa_gabarito"],
        "areas_corrigidas": len(resumo["areas_corrigidas"]),
        "sem_parametro_b": len(resumo["sem_parametro_b"]),
        "gabaritos_diferentes": len(resumo["gabaritos_diferentes"]),
        "classificados_com_nivel": com_nivel,
        "nao_classificados": sem_nivel,
        "cadernos": sorted(cadernos),
        "validacao_dia": validacao_dia,
        "aprovado": aprovado_todos,
    }


def main() -> None:
    anos = [int(a) for a in sys.argv[1:] if a.isdigit()]
    caminho_csv = None

    for a in sys.argv[1:]:
        if not a.isdigit():
            caminho_csv = a

    if caminho_csv is None:
        # Tentar encontrar automaticamente em data/raw/inep_itens/
        inep_itens_dir = RAW_DIR / "inep_itens"
        for ano in (anos if anos else [2023]):
            candidato = inep_itens_dir / f"ITENS_PROVA_{ano}.csv"
            if candidato.exists():
                caminho_csv = str(candidato)
                print(f"  [auto] Encontrado CSV para {ano}: {caminho_csv}")
                break
        if caminho_csv is None:
            print("Uso: python etapa2_completo.py <ano> [caminho_csv_inep]")
            print(
                "Exemplo: python etapa2_completo.py 2023 "
                "data/raw/inep_itens/ITENS_PROVA_2023.csv"
            )
            print(
                "Ou coloque o arquivo em data/raw/inep_itens/ITENS_PROVA_<ano>.csv"
            )
            sys.exit(1)

    if not anos:
        anos = [2023]

    for ano in anos:
        processar_ano(ano, caminho_csv)

    print("\n=== Etapa 2 concluída ===")


if __name__ == "__main__":
    main()
