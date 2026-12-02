"""Avaliacao do gerador de questoes (Etapa 4).

Retomavel: grava o progresso em evals/progresso.json e continua de onde parou.
Gera log do andamento em avaliador.log.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import PROCESSED_DIR
from src.llm_client import LLMClient

RESULTADOS_DIR = Path("evals")
RESULTADOS_FILE = RESULTADOS_DIR / "resultados.md"
PROGRESSO_FILE = RESULTADOS_DIR / "progresso.json"
LOG_FILE = RESULTADOS_DIR / "avaliador.log"

PROCESSADO_DIR = PROCESSED_DIR

TEXTOS_GERACAO = [
    "Fotossíntese é o processo pelo qual plantas convertem luz solar em energia química.",
    "A Revolução Francesa iniciou em 1789 com a tomada da Bastilha.",
    "O teorema de Pitágoras afirma que em um triângulo retângulo, o quadrado da hipotenusa é igual à soma dos quadrados dos catetos.",
    "A mitose é um processo de divisão celular que resulta em duas células filhas geneticamente idênticas.",
    "A Constituição Federal de 1988 é a lei suprema do Brasil.",
]

AREAS_POR_INDICE = {0: "Natureza", 1: "Humanas", 2: "Matematica", 3: "Linguagens"}


def log(mensagem: str) -> None:
    """Escreve uma mensagem com timestamp no console e no arquivo de log."""
    ts = datetime.now().strftime("%H:%M:%S")
    linha = f"[{ts}] {mensagem}"
    print(linha)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(linha + "\n")


def carregar_questoes_2023_sem_figura() -> list[dict]:
    """Carrega questões oficiais de 2023 sem imagem para teste de resolução."""
    questoes: list[dict] = []
    for caminho in sorted(PROCESSADO_DIR.glob("questoes_2023.json")):
        with open(caminho, encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
        for q in dados:
            if not q.get("tem_imagem") and q.get("gabarito"):
                questoes.append(q)
    return questoes


def carregar_progresso() -> dict[str, Any]:
    """Carrega o progresso salvo, se existir."""
    if PROGRESSO_FILE.exists():
        with open(PROGRESSO_FILE, encoding="utf-8") as f:
            return json.load(f)
    return {
        "geracao": {"concluido": False, "indice": 0, "resultados": []},
        "resolucao": {"concluido": False, "indice": 0, "resultados": []},
    }


def salvar_progresso(progresso: dict[str, Any]) -> None:
    """Salva o progresso atual."""
    RESULTADOS_DIR.mkdir(parents=True, exist_ok=True)
    with open(PROGRESSO_FILE, "w", encoding="utf-8") as f:
        json.dump(progresso, f, ensure_ascii=False, indent=2)


def avaliar_geracao(
    gerador: LLMClient, total_alvo: int, progresso: dict[str, Any]
) -> dict[str, Any]:
    """Avalia gerações de questões. Retorna métricas e atualiza progresso."""
    estado = progresso["geracao"]
    indice_inicial = estado["indice"]
    resultados = list(estado["resultados"])

    primeira_tentativa = 0
    apos_duas_tentativas = 0
    tempos: list[float] = []

    # Contar métricas já salvas
    for r in resultados:
        if r["sucesso"]:
            if r["tentativa"] == 1:
                primeira_tentativa += 1
            apos_duas_tentativas += 1
        tempos.append(r["tempo"])

    textos_necessarios = total_alvo - len(resultados)
    if textos_necessarios <= 0:
        estado["concluido"] = True
        salvar_progresso(progresso)
        return _montar_resultado_geracao(resultados)

    log(f"Geracao: pulando {len(resultados)} ja feitas, faltam {textos_necessarios} de {total_alvo}")

    for i in range(indice_inicial, total_alvo):
        texto = TEXTOS_GERACAO[i % len(TEXTOS_GERACAO)]
        area = AREAS_POR_INDICE[i % 4]
        assunto = "topico " + str(i)

        log(f"Geracao {i + 1}/{total_alvo}: area={area}, assunto={assunto}")
        inicio = time.time()
        resultado = gerador.gerar_questao(texto, area, assunto, tentativa_maxima=2, timeout=120)
        tempo = round(time.time() - inicio, 2)

        sucesso = resultado["questao"] is not None
        if sucesso:
            if resultado["tentativa"] == 1:
                primeira_tentativa += 1
            apos_duas_tentativas += 1

        registros = {
            "indice": i,
            "texto": texto,
            "area": area,
            "assunto": assunto,
            "sucesso": sucesso,
            "tentativa": resultado["tentativa"],
            "tentativas_total": resultado["tentativas_total"],
            "tempo": tempo,
            "erro": resultado["erro"],
        }
        resultados.append(registros)
        tempos.append(tempo)

        estado["indice"] = i + 1
        estado["resultados"] = resultados
        salvar_progresso(progresso)

        if sucesso:
            log(f"  -> SUCESSO em {tempo}s (tentativa {resultado['tentativa']})")
        else:
            log(f"  -> FALHA em {tempo}s: {resultado['erro']}")

    estado["concluido"] = True
    salvar_progresso(progresso)

    return _montar_resultado_geracao(resultados)


def _montar_resultado_geracao(resultados: list[dict]) -> dict[str, Any]:
    total = len(resultados)
    primeira = sum(1 for r in resultados if r["sucesso"] and r["tentativa"] == 1)
    apos_duas = sum(1 for r in resultados if r["sucesso"])
    tempos = [r["tempo"] for r in resultados]
    return {
        "total": total,
        "primeira_tentativa": primeira,
        "apos_duas_tentativas": apos_duas,
        "percentual_primeira": (primeira / total * 100) if total > 0 else 0,
        "percentual_apos_duas": (apos_duas / total * 100) if total > 0 else 0,
        "tempo_medio_s": (sum(tempos) / len(tempos)) if tempos else 0,
    }


def avaliar_resolucao(
    gerador: LLMClient, questoes: list[dict], progresso: dict[str, Any]
) -> dict[str, Any]:
    """Avalia o modelo resolvendo questões oficiais. Retorna métricas."""
    estado = progresso["resolucao"]
    indice_inicial = estado["indice"]
    resultados = list(estado["resultados"])

    total_acertos = sum(1 for r in resultados if r["correto"])
    total_questoes = len(resultados)
    tempos = [r["tempo"] for r in resultados]

    acertos_por_area: dict[str, dict[str, int]] = {}
    acertos_por_nivel: dict[str, dict[str, int]] = {}
    for r in resultados:
        area = r["area"]
        if area not in acertos_por_area:
            acertos_por_area[area] = {"acertos": 0, "total": 0}
        acertos_por_area[area]["total"] += 1
        if r["correto"]:
            acertos_por_area[area]["acertos"] += 1

        nivel = r["nivel"]
        if nivel not in acertos_por_nivel:
            acertos_por_nivel[nivel] = {"acertos": 0, "total": 0}
        acertos_por_nivel[nivel]["total"] += 1
        if r["correto"]:
            acertos_por_nivel[nivel]["acertos"] += 1

    log(f"Resolucao: pulando {len(resultados)} ja feitas, faltam {len(questoes) - len(resultados)} de {len(questoes)}")

    sistema = (
        "Voce e um especialista em questoes do ENEM. Responda APENAS com a letra "
        "da alternativa correta (A, B, C, D ou E), sem explicacao adicional."
    )

    for idx in range(indice_inicial, len(questoes)):
        q = questoes[idx]
        inicio = time.time()
        usuario = (
            "Area: " + q.get("area", "") + "\n"
            "Enunciado: " + q.get("enunciado", "") + "\n"
            "Alternativas: A - " + q.get("alternativa_a", "") + "; "
            "B - " + q.get("alternativa_b", "") + "; "
            "C - " + q.get("alternativa_c", "") + "; "
            "D - " + q.get("alternativa_d", "") + "; "
            "E - " + q.get("alternativa_e", "")
        )
        try:
            resposta = gerador.ask(
                prompt=usuario,
                system_prompt=sistema,
                temperature=0.0,
                num_predict=10,
            )
            tempo = round(time.time() - inicio, 2)
            match = re.search(r"\b([A-E])\b", resposta.upper())
            resposta_modelo = match.group(1) if match else ""
        except Exception as exc:
            tempo = round(time.time() - inicio, 2)
            resposta_modelo = ""
            log(f"  -> Erro na resolucao {idx + 1}: {exc}")

        gabarito = q.get("gabarito", "").upper()
        correto = resposta_modelo == gabarito

        registro = {
            "indice": idx,
            "enunciado": q.get("enunciado", "")[:80],
            "area": q.get("area", "desconhecida"),
            "nivel": q.get("nivel", "nao_classificado"),
            "gabarito": gabarito,
            "resposta_modelo": resposta_modelo,
            "correto": correto,
            "tempo": tempo,
        }
        resultados.append(registro)
        tempos.append(tempo)

        estado["indice"] = idx + 1
        estado["resultados"] = resultados
        salvar_progresso(progresso)

        if correto:
            total_acertos += 1
        total_questoes += 1

        area = q.get("area", "desconhecida")
        if area not in acertos_por_area:
            acertos_por_area[area] = {"acertos": 0, "total": 0}
        acertos_por_area[area]["total"] += 1
        if correto:
            acertos_por_area[area]["acertos"] += 1

        nivel = q.get("nivel", "nao_classificado")
        if nivel not in acertos_por_nivel:
            acertos_por_nivel[nivel] = {"acertos": 0, "total": 0}
        acertos_por_nivel[nivel]["total"] += 1
        if correto:
            acertos_por_nivel[nivel]["acertos"] += 1

        log(f"  -> Questao {idx + 1}/{len(questoes)}: modelo={resposta_modelo}, gabarito={gabarito}, {'CORRETO' if correto else 'ERRADO'} ({tempo}s)")

    estado["concluido"] = True
    salvar_progresso(progresso)

    return {
        "total": total_questoes,
        "acertos": total_acertos,
        "percentual": (total_acertos / total_questoes * 100) if total_questoes > 0 else 0,
        "por_area": acertos_por_area,
        "por_nivel": acertos_por_nivel,
        "tempo_medio_s": (sum(tempos) / len(tempos)) if tempos else 0,
    }


def salvar_resultados(resultado: dict[str, Any]) -> None:
    """Salva os resultados em evals/resultados.md."""
    RESULTADOS_DIR.mkdir(parents=True, exist_ok=True)
    linhas = []
    linhas.append("# Resultados da Avaliacao do Gerador (Etapa 4)")
    linhas.append("")
    linhas.append("Modelo usado: " + resultado["modelo"])
    linhas.append("")
    linhas.append("## A) Geracao de questoes")
    linhas.append("")
    g = resultado["geracao"]
    linhas.append("- Total de geracoes: " + str(g["total"]))
    linhas.append("- Validas de primeira tentativa: {:.1f}%".format(g["percentual_primeira"]))
    linhas.append("- Validas apos 2 tentativas: {:.1f}%".format(g["percentual_apos_duas"]))
    linhas.append("- Tempo medio por chamada: {:.2f}s".format(g["tempo_medio_s"]))
    linhas.append("")
    linhas.append("## B) Acerto do modelo resolvendo questoes oficiais de 2023")
    linhas.append("")
    r = resultado["resolucao"]
    linhas.append("- Total de questoes: " + str(r["total"]))
    linhas.append("- Acertos: " + str(r["acertos"]))
    linhas.append("- Percentual de acerto: {:.1f}%".format(r["percentual"]))
    linhas.append("- Tempo medio por chamada: {:.2f}s".format(r["tempo_medio_s"]))
    linhas.append("")
    linhas.append("### Por area:")
    for area, dados in sorted(r["por_area"].items()):
        taxa = (dados["acertos"] / dados["total"] * 100) if dados["total"] > 0 else 0
        linhas.append("- {}: {}/{} ({:.1f}%)".format(area, dados["acertos"], dados["total"], taxa))
    linhas.append("")
    linhas.append("### Por nivel:")
    for nivel, dados in sorted(r["por_nivel"].items()):
        taxa = (dados["acertos"] / dados["total"] * 100) if dados["total"] > 0 else 0
        linhas.append("- {}: {}/{} ({:.1f}%)".format(nivel, dados["acertos"], dados["total"], taxa))
    linhas.append("")
    linhas.append("## C) Tempo medio por chamada")
    linhas.append("- Geracao: {:.2f}s".format(g["tempo_medio_s"]))
    linhas.append("- Resolucao: {:.2f}s".format(r["tempo_medio_s"]))
    linhas.append("")
    with open(RESULTADOS_FILE, "w", encoding="utf-8") as arquivo:
        arquivo.write("\n".join(linhas) + "\n")


def main() -> None:
    gerador = LLMClient(provider=os.getenv("LLM_PROVIDER", "auto"))
    # Em avaliacao, nao misturar provedores: o fallback mascararia falhas.
    gerador.fallback_ollama = False
    progresso = carregar_progresso()

    # Rodada curta primeiro: 5 geracoes e 5 resolucoes para estimar o tempo
    log("=== Rodada curta: estimando tempo total ===")

    questoes_todas = carregar_questoes_2023_sem_figura()

    # Geracao curta (5)
    log("=== Avaliacao curta: 5 geracoes ===")
    inicio_curto = time.time()
    avaliar_geracao(gerador, 5, progresso)
    tempo_geracao_5 = time.time() - inicio_curto
    log(f"5 geracoes em {tempo_geracao_5:.1f}s (media {tempo_geracao_5/5:.1f}s cada)")

    # Resolucao curta (5)
    log("=== Avaliacao curta: 5 resolucoes ===")
    inicio_curto = time.time()
    avaliar_resolucao(gerador, questoes_todas[:5], progresso)
    tempo_resolucao_5 = time.time() - inicio_curto
    log(f"5 resolucoes em {tempo_resolucao_5:.1f}s (media {tempo_resolucao_5/5:.1f}s cada)")

    # Estimar tempo total para 50 geracoes + 30 resolucoes
    tempo_estimado_50 = (tempo_geracao_5 / 5) * 50
    tempo_estimado_30 = (tempo_resolucao_5 / 5) * 30
    tempo_total_estimado = tempo_estimado_50 + tempo_estimado_30

    log(f"Tempo estimado para 50 geracoes: {tempo_estimado_50:.0f}s ({tempo_estimado_50/60:.1f} min)")
    log(f"Tempo estimado para 30 resolucoes: {tempo_estimado_30:.0f}s ({tempo_estimado_30/60:.1f} min)")
    log(f"Tempo total estimado: {tempo_total_estimado:.0f}s ({tempo_total_estimado/60:.1f} min)")

    if tempo_total_estimado < 3600:  # menor que 60 minutos
        log("Tempo estimado menor que 60 min. Rodando completo (50 geracoes + 30 resolucoes).")
        # Resetar progresso para rodar completo
        progresso = {
            "geracao": {"concluido": False, "indice": 0, "resultados": []},
            "resolucao": {"concluido": False, "indice": 0, "resultados": []},
        }
        salvar_progresso(progresso)
        r_geracao = avaliar_geracao(gerador, 50, progresso)
        r_resolucao = avaliar_resolucao(gerador, questoes_todas[:30], progresso)
    else:
        log("Tempo estimado maior que 60 min. Rodando reduzido (20 geracoes + 20 resolucoes).")
        progresso = {
            "geracao": {"concluido": False, "indice": 0, "resultados": []},
            "resolucao": {"concluido": False, "indice": 0, "resultados": []},
        }
        salvar_progresso(progresso)
        r_geracao = avaliar_geracao(gerador, 20, progresso)
        r_resolucao = avaliar_resolucao(gerador, questoes_todas[:20], progresso)

    resultado = {
        "geracao": r_geracao,
        "resolucao": r_resolucao,
        "modelo": gerador.modelo,
    }
    salvar_resultados(resultado)
    log("Resultados salvos em evals/resultados.md")


if __name__ == "__main__":
    main()
