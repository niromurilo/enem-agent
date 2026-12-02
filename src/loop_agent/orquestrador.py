"""Orquestrador do loop de agentes.

Inspirado nos padroes da Anthropic:
- Orchestrator-Workers: o orquestrador (codigo Python) decide a ordem,
  delega para workers (gerador, validador) e sintetiza o resultado.
- Evaluator-Optimizer: o gerador cria, o validador avalia e devolve feedback,
  o gerador corrige, repete ate aprovar ou estourar o limite.
- Human-in-the-Loop: questoes geradas so entram no simulado apos aprovacao
  humana (status aprovada_humana).

Todas as travas anti-loop vem de config.json.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Any

from src.loop_agent.contratos import Parecer, QuestaoGerada, Resultado, Tarefa
from src.loop_agent import gerador as _gerador_mod
from src.loop_agent.estado import (
    criar_trava,
    esta_travar,
    hash_questao,
    ler_estado,
    ler_eventos,
    registrar_evento,
    salvar_estado,
    remover_trava,
)
from src.loop_agent.validador import validar_questao
from src.loop_agent.llm import chamar_llm_json

CONFIG_FILE = Path(__file__).resolve().parent.parent.parent / "config.json"
VAULT_RELATORIOS = Path(
    os.environ.get("ENEM_VAULT", r"C:\Segundo Cérebro")
) / "enem-agent" / "relatorios"

SISTEMA_VALIDADOR = (
    "Voce resolve questoes do ENEM. Leia o enunciado e as alternativas "
    "ABAIXO, sem ver o gabarito. Responda com a letra da alternativa "
    "correta (A a E) e uma justificativa curta de ate 2 frases."
)

PARAR_FLAG = Path("parar.flag")


def _carregar_config() -> dict[str, Any]:
    if not CONFIG_FILE.exists():
        return {
            "modelo": "qwen3:4b",
            "meta_aprovadas": 2,
            "max_tentativas_por_tarefa": 6,
            "max_rodadas_por_ciclo": 3,
            "timeout_s": 180,
            "orcamento_chamadas_dia": 200,
            "parar_flag": "parar.flag",
        }
    with open(CONFIG_FILE, encoding="utf-8") as f:
        return json.load(f)


def _esta_parado() -> bool:
    return PARAR_FLAG.exists()


def _escrever_relatorio(
    topico: str, aprovadas: int, tentativas: int, estado: dict[str, Any]
) -> str:
    """Escreve o relatorio de geracao no cofre (relatorios/)."""
    VAULT_RELATORIOS.mkdir(parents=True, exist_ok=True)
    agora = time.time()
    import datetime

    data_str = datetime.datetime.fromtimestamp(agora).strftime("%Y-%m-%d")
    hora_str = datetime.datetime.fromtimestamp(agora).strftime("%H%M")
    slug = "".join(c if c.isalnum() else "_" for c in topico)[:40]
    nome = f"{data_str}_{hora_str}_{slug}.md"
    caminho = VAULT_RELATORIOS / nome

    conteudo = (
        "---\n"
        f"tipo: relatorio-geracao\n"
        f"data: {data_str}\n"
        f"topico: {topico}\n"
        f"tags: [enem-agent, geracao]\n"
        "---\n"
        f"# Geracao de questoes: {topico}\n\n"
        f"- Aprovadas: {aprovadas}\n"
        f"- Tentativas usadas: {tentativas}\n"
        f"- Total no banco: {estado.get('total_aprovadas', 0)}\n"
        f"- Detalhes: `data/eventos.jsonl`\n"
    )
    caminho.write_text(conteudo, encoding="utf-8")
    return str(caminho)


def orquestrar(
    topico: str,
    area: str = "Matematica",
    assunto: str = "Geral",
    meta_aprovadas: int | None = None,
    max_tentativas: int | None = None,
    chamar_llm_fn=None,
) -> Resultado:
    """Executa o loop completo de geracao de questoes.

    Fluxo:
    1. Carrega config e estado.
    2. Loop: gera -> valida (regras) -> valida (IA sem gabarito) -> aprova ou
       devolve com feedback.
    3. Para quando atinge meta_aprovadas ou max_tentativas.
    4. Escreve relatorio no cofre.
    5. Retorna Resultado.
    """
    config = _carregar_config()
    meta = meta_aprovadas or config.get("meta_aprovadas", 2)
    limite = max_tentativas or config.get("max_tentativas_por_tarefa", 6)

    estado = ler_estado()
    criar_trava("orquestrador")

    try:
        aprovadas = 0
        tentativas_totais = 0
        feedback = ""
        questoes_ciclo: list[dict] = []

        while aprovadas < meta and tentativas_totais < limite:
            if _esta_parado():
                registrar_evento(
                    "orquestrador",
                    "interrompido_por_parar_flag",
                    topico=topico,
                    aprovadas=aprovadas,
                )
                break

            tentativas_totais += 1
            registrar_evento(
                "gerador",
                "iniciando_tentativa",
                tentativa=tentativas_totais,
                topico=topico,
                feedback=feedback,
            )

            # 1. GERADOR (IA) cria a questao
            resultado_geracao = _gerador_mod.gerar_questao_loop(
                topico=topico,
                area=area,
                assunto=assunto,
                chamar_llm_json_fn=chamar_llm_fn or chamar_llm_json,
                estado=estado,
            )

            if not resultado_geracao["sucesso"]:
                registrar_evento(
                    "validador",
                    "reprovada_geracao",
                    tentativa=tentativas_totais,
                    problema=resultado_geracao.get("erro", "erro desconhecido"),
                )
                feedback = (
                    "Corrija este problema da tentativa anterior: "
                    + resultado_geracao.get("erro", "erro desconhecido")
                )
                continue

            questao = resultado_geracao["questao"]
            h = resultado_geracao.get("_hash", hash_questao(questao["enunciado"], [
                questao["alternativa_a"], questao["alternativa_b"],
                questao["alternativa_c"], questao["alternativa_d"],
                questao["alternativa_e"],
            ]))

            # 2. VALIDADOR (regras + IA sem gabarito)
            aprovado, problemas, justificativa = validar_questao(
                questao=questao,
                estado=estado,
                chamar_llm_json=chamar_llm_fn or chamar_llm_json,
                sistema_validador=SISTEMA_VALIDADOR,
            )

            if not aprovado:
                registrar_evento(
                    "validador",
                    "reprovada",
                    tentativa=tentativas_totais,
                    problemas=problemas,
                    questo_id=questao["id_questao"],
                )
                feedback = (
                    "Corrija estes problemas da tentativa anterior: "
                    + "; ".join(problemas)
                )
                continue

            # 3. APROVADA — adiciona ao estado
            questao["status"] = "validada_auto"
            questao["verificada"] = "nao"  # so entra no simulado apos aprovacao humana
            estado.setdefault("questoes_aprovadas", []).append(questao)
            estado.setdefault("hashes_vistos", []).append(h)
            estado["total_geradas"] = estado.get("total_geradas", 0) + 1
            estado["total_aprovadas"] = estado.get("total_aprovadas", 0) + 1
            salvar_estado(estado)

            registrar_evento(
                "orquestrador",
                "aprovada",
                id=questao["id_questao"],
                tentativa=tentativas_totais,
                topico=topico,
            )

            questoes_ciclo.append(questao)
            aprovadas += 1
            feedback = ""

        # Escreve relatorio no cofre
        caminho_relatorio = _escrever_relatorio(topico, aprovadas, tentativas_totais, estado)

        return Resultado(
            tarefa_id=f"ciclo-{topico[:20]}",
            sucesso=aprovadas >= meta,
            mensagem=(
                f"{aprovadas} questao(oes) aprovada(s) de {meta} solicitada(s). "
                f"Tentativas: {tentativas_totais}."
            ),
            artifacts=[caminho_relatorio],
            questoes_aprovadas=questoes_ciclo,
        )

    finally:
        remover_trava()


def gerar_varios_topicos(
    topicos: list[tuple[str, str, str]],
    chamar_llm_fn=None,
) -> list[Resultado]:
    """Executa o orquestrador para varios topicos em sequencia."""
    resultados = []
    for topico, area, assunto in topicos:
        r = orquestrar(
            topico=topico,
            area=area,
            assunto=assunto,
            chamar_llm_fn=chamar_llm_fn,
        )
        resultados.append(r)
    return resultados
