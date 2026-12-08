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
import time
from pathlib import Path
from typing import Any, Literal

from src.config import BASE_DIR, VAULT_RELATORIOS
from src.loop_agent import gerador as _gerador_mod
from src.loop_agent.contratos import Resultado
from src.loop_agent.estado import (
    criar_trava,
    hash_questao,
    ler_estado,
    registrar_evento,
    remover_trava,
    salvar_estado,
)
from src.loop_agent.llm import chamar_llm_json, chamar_llm_texto
from src.loop_agent.validador import validar_questao

CONFIG_FILE = Path(__file__).resolve().parent.parent.parent / "config.json"

SISTEMA_VALIDADOR = (
    "Voce resolve questoes do ENEM. Leia o enunciado e as alternativas "
    "ABAIXO, sem ver o gabarito. Responda com a letra da alternativa "
    "correta (A a E) e uma justificativa curta de ate 2 frases."
)

CONFIG_PADRAO: dict[str, Any] = {
    "modelo": "qwen3:8b",
    "provedores": ["groq", "openrouter", "ollama"],
    "meta_aprovadas": 2,
    "max_tentativas_por_tarefa": 6,
    "max_rodadas": 3,
    "sem_progresso_limite": 3,
    "timeout_s": 180,
    "orcamento_chamadas_dia": 200,
    "parar_flag": "parar.flag",
}

StatusCiclo = Literal["concluido", "incompleto", "bloqueado", "interrompido"]


def _carregar_config() -> dict[str, Any]:
    if not CONFIG_FILE.exists():
        return dict(CONFIG_PADRAO)

    with open(CONFIG_FILE, encoding="utf-8") as f:
        config = json.load(f)

    # Compatibilidade com o nome antigo da trava de rodadas.
    if "max_rodadas" not in config and "max_rodadas_por_ciclo" in config:
        config["max_rodadas"] = config["max_rodadas_por_ciclo"]

    return {**CONFIG_PADRAO, **config}


def _caminho_parar_flag(config: dict[str, Any]) -> Path:
    caminho = Path(str(config.get("parar_flag", "parar.flag")))
    if not caminho.is_absolute():
        caminho = BASE_DIR / caminho
    return caminho


def _esta_parado(config: dict[str, Any]) -> bool:
    return _caminho_parar_flag(config).exists()


def _hoje() -> str:
    return time.strftime("%Y-%m-%d")


def _inteiro_config(valor: Any, padrao: int, minimo: int = 0) -> int:
    """Converte um valor de config em inteiro, ignorando null e tipos invalidos."""
    try:
        return max(minimo, int(valor))
    except (TypeError, ValueError):
        return padrao


def _normalizar_orcamento(estado: dict[str, Any]) -> dict[str, Any]:
    """Garante o contador diario e zera quando o dia muda."""
    orcamento = estado.get("orcamento")
    if not isinstance(orcamento, dict):
        orcamento = {}
        estado["orcamento"] = orcamento

    if orcamento.get("data") != _hoje():
        orcamento["data"] = _hoje()
        orcamento["chamadas"] = 0

    return orcamento


def _atualizar_progresso(
    progresso: dict[str, Any],
    assinatura: str,
    limite: int,
    tentativa: int,
) -> bool:
    """Registra falhas consecutivas iguais e diz se o ciclo deve bloquear."""
    if progresso.get("assinatura") == assinatura:
        progresso["repeticoes"] = int(progresso.get("repeticoes", 0)) + 1
    else:
        progresso["assinatura"] = assinatura
        progresso["repeticoes"] = 1

    repeticoes = int(progresso["repeticoes"])
    if repeticoes < limite:
        return False

    registrar_evento(
        "orquestrador",
        "sem_progresso",
        tentativa=tentativa,
        assinatura=assinatura,
        repeticoes=repeticoes,
    )
    return True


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
    2. Loop: gera -> valida (regras) -> aprova ou devolve com feedback.
    3. Para quando atinge meta_aprovadas, max_tentativas, parar.flag, orcamento
       diario ou falhas iguais consecutivas (sem progresso).
    4. Escreve relatorio no cofre.
    5. Retorna Resultado com status.
    """
    config = _carregar_config()
    meta = _inteiro_config(
        meta_aprovadas if meta_aprovadas is not None else config.get("meta_aprovadas"),
        2,
    )
    limite = _inteiro_config(
        max_tentativas
        if max_tentativas is not None
        else config.get("max_tentativas_por_tarefa"),
        6,
    )
    limite_sem_progresso = _inteiro_config(config.get("sem_progresso_limite"), 3, 1)
    limite_orcamento = _inteiro_config(config.get("orcamento_chamadas_dia"), 200)

    estado = ler_estado()
    orcamento = _normalizar_orcamento(estado)
    criar_trava("orquestrador")

    motivo: str | None = None
    progresso: dict[str, Any] = {"assinatura": None, "repeticoes": 0}

    try:
        aprovadas = 0
        tentativas_totais = 0
        feedback = ""
        questoes_ciclo: list[dict] = []

        while aprovadas < meta and tentativas_totais < limite:
            if _esta_parado(config):
                motivo = "parar_flag"
                registrar_evento(
                    "orquestrador",
                    "interrompido_por_parar_flag",
                    topico=topico,
                    aprovadas=aprovadas,
                    etapa="antes_da_tentativa",
                )
                break

            if int(orcamento.get("chamadas", 0)) >= limite_orcamento:
                motivo = "orcamento"
                registrar_evento(
                    "orquestrador",
                    "orcamento_esgotado",
                    data=orcamento.get("data"),
                    chamadas=orcamento.get("chamadas", 0),
                    limite=limite_orcamento,
                )
                break

            # Cada tentativa consome uma unidade do orcamento diario antes de
            # chamar o modelo. O contador e persistido para sobreviver a quedas.
            orcamento["chamadas"] = int(orcamento.get("chamadas", 0)) + 1
            salvar_estado(estado)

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
                chamar_llm_texto_fn=chamar_llm_fn or chamar_llm_texto,
                estado=estado,
            )

            if not resultado_geracao["sucesso"]:
                problema = resultado_geracao.get("erro", "erro desconhecido")
                registrar_evento(
                    "validador",
                    "reprovada_geracao",
                    tentativa=tentativas_totais,
                    problema=problema,
                )
                feedback = (
                    "Corrija este problema da tentativa anterior: " + problema
                )
                if _atualizar_progresso(
                    progresso,
                    f"geracao:{problema}",
                    limite_sem_progresso,
                    tentativas_totais,
                ):
                    motivo = "sem_progresso"
                    break
                continue

            # Checagem entre etapas: nao valida/adiciona se o humano pediu parada.
            if _esta_parado(config):
                motivo = "parar_flag"
                registrar_evento(
                    "orquestrador",
                    "interrompido_por_parar_flag",
                    topico=topico,
                    aprovadas=aprovadas,
                    etapa="apos_geracao",
                )
                break

            questao = resultado_geracao["questao"]
            h = resultado_geracao.get(
                "_hash",
                hash_questao(
                    questao["enunciado"],
                    [
                        questao["alternativa_a"],
                        questao["alternativa_b"],
                        questao["alternativa_c"],
                        questao["alternativa_d"],
                        questao["alternativa_e"],
                    ],
                ),
            )

            # 2. VALIDADOR (regras + IA sem gabarito)
            aprovado, problemas, _justificativa = validar_questao(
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
                if _atualizar_progresso(
                    progresso,
                    "validacao:" + "; ".join(problemas),
                    limite_sem_progresso,
                    tentativas_totais,
                ):
                    motivo = "sem_progresso"
                    break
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
            progresso["assinatura"] = None
            progresso["repeticoes"] = 0

        # Escreve relatorio no cofre
        caminho_relatorio = _escrever_relatorio(
            topico, aprovadas, tentativas_totais, estado
        )

        status: StatusCiclo
        if aprovadas >= meta:
            status = "concluido"
        elif motivo == "sem_progresso":
            status = "bloqueado"
        elif motivo in ("parar_flag", "orcamento"):
            status = "interrompido"
        else:
            status = "incompleto"

        motivo_texto = {
            "parar_flag": " Interrompido por parar.flag.",
            "orcamento": (
                f" Orcamento diario de {limite_orcamento} chamadas esgotado."
            ),
            "sem_progresso": (
                f" Bloqueado apos {limite_sem_progresso} falhas iguais "
                "consecutivas."
            ),
        }.get(motivo or "", "")

        return Resultado(
            tarefa_id=f"ciclo-{topico[:20]}",
            sucesso=status == "concluido",
            status=status,
            mensagem=(
                f"{aprovadas} questao(oes) aprovada(s) de {meta} solicitada(s). "
                f"Tentativas: {tentativas_totais}.{motivo_texto}"
            ),
            artifacts=[caminho_relatorio],
            questoes_aprovadas=questoes_ciclo,
        )

    finally:
        remover_trava()


def gerar_varios_topicos(
    topicos: list[tuple[str, str, str]],
    chamar_llm_fn=None,
    max_rodadas: int | None = None,
) -> list[Resultado]:
    """Executa o orquestrador para varios topicos, respeitando as travas."""
    config = _carregar_config()
    if max_rodadas is None:
        max_rodadas = int(config.get("max_rodadas", 3))

    resultados = []
    for topico, area, assunto in topicos[: max(0, max_rodadas)]:
        if _esta_parado(config):
            registrar_evento(
                "orquestrador",
                "interrompido_por_parar_flag",
                topico=topico,
                etapa="entre_rodadas",
            )
            break

        r = orquestrar(
            topico=topico,
            area=area,
            assunto=assunto,
            chamar_llm_fn=chamar_llm_fn,
        )
        resultados.append(r)

        if r.status in ("bloqueado", "interrompido"):
            break

    return resultados
