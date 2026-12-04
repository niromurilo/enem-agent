"""Relatorio de desempenho do simulado com recomendacao escrita por IA.

O codigo calcula acertos por area, nivel e tipo de erro; a IA escreve
5 a 8 linhas de recomendacao em portugues. Gravado no cofre do Obsidian
com frontmatter YAML.
"""

from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from src.config import BASE_DIR
from src.loop_agent.llm import chamar_llm_texto

VAULT_RELATORIOS = Path(
    __file__
).resolve().parent.parent.parent.parent / "Segundo Cérebro" / "enem-agent" / "relatorios"


def _calcular_estatisticas(
    respostas: list[dict[str, Any]], questoes_por_id: dict[str, Any]
) -> dict[str, Any]:
    """Calcula estatisticas do simulado sem usar IA."""
    total = len(respostas)
    acertos = sum(1 for r in respostas if r["acertou"])
    percentual = (acertos / total * 100) if total > 0 else 0.0

    tempos = [r["tempo_s"] for r in respostas if r.get("tempo_s") is not None]
    tempo_medio = sum(tempos) / len(tempos) if tempos else 0.0

    # Por area
    por_area: dict[str, dict[str, int]] = {}
    for r in respostas:
        questao = questoes_por_id.get(r["id_questao"], {})
        area = questao.get("area", "desconhecida")
        if area not in por_area:
            por_area[area] = {"acertos": 0, "total": 0}
        por_area[area]["total"] += 1
        if r["acertou"]:
            por_area[area]["acertos"] += 1

    # Por tipo de erro
    tipos_erro: dict[str, int] = {}
    for r in respostas:
        if not r["acertou"] and r.get("tipo_erro"):
            tipo = r["tipo_erro"]
            tipos_erro[tipo] = tipos_erro.get(tipo, 0) + 1

    return {
        "total": total,
        "acertos": acertos,
        "percentual": round(percentual, 1),
        "tempo_medio": round(tempo_medio, 2),
        "por_area": por_area,
        "tipos_erro": tipos_erro,
    }


def _prompt_recomendacao(estatisticas: dict[str, Any]) -> str:
    """Monta o prompt para a IA escrever a recomendacao."""
    linhas = [
        "Voce e um professor de cursinho do ENEM. Analise o desempenho de um simulado abaixo.",
        "Escreva 5 a 8 linhas de recomendacao de estudo em portugues do Brasil.",
        "Seja direto, concreto e encorajador. Nao repita os numeros, apenas aponte o que revisar.",
        "",
        "Resultados do simulado:",
        f"- Total de questoes: {estatisticas['total']}",
        f"- Acertos: {estatisticas['acertos']} ({estatisticas['percentual']}%)",
        f"- Tempo medio: {estatisticas['tempo_medio']}s",
    ]

    if estatisticas["por_area"]:
        linhas.append("")
        linhas.append("Desempenho por area:")
        for area, dados in sorted(estatisticas["por_area"].items()):
            taxa = (dados["acertos"] / dados["total"] * 100) if dados["total"] > 0 else 0
            linhas.append(f"- {area}: {dados['acertos']}/{dados['total']} ({taxa:.0f}%)")

    if estatisticas["tipos_erro"]:
        linhas.append("")
        linhas.append("Tipos de erro mais frequentes:")
        for tipo, contagem in sorted(
            estatisticas["tipos_erro"].items(), key=lambda x: -x[1]
        ):
            linhas.append(f"- {tipo}: {contagem} ocorrencia(s)")

    linhas.append("")
    linhas.append("Escreva agora a recomendacao de estudo (apenas o texto, sem introducao):")

    return "\n".join(linhas)


def gerar_relatorio_simulado(
    respostas: list[dict[str, Any]],
    questoes_por_id: dict[str, Any],
    sessao_id: str = "",
) -> str:
    """Gera o relatorio completo: estatisticas + recomendacao da IA.

    Escreve o arquivo no cofre do Obsidian (relatorios/) com frontmatter YAML
    e retorna o caminho do arquivo criado.
    """
    VAULT_RELATORIOS.mkdir(parents=True, exist_ok=True)

    estatisticas = _calcular_estatisticas(respostas, questoes_por_id)

    # Pede recomendacao para a IA (com fallback Groq -> OpenRouter -> Ollama)
    prompt = _prompt_recomendacao(estatisticas)
    sistema = (
        "Voce e um professor experiente do ENEM. Escreve recomendacoes de estudo "
        "objetivas, em portugues do Brasil, sem repetir numeros brutos."
    )
    recomendacao_texto, erro = chamar_llm_texto(
        sistema=sistema,
        usuario=prompt,
        think=True,
        num_predict=600,
        temperatura=0.2,
        tentativas=2,
    )

    if erro or not recomendacao_texto:
        recomendacao_texto = (
            "Continue estudando as areas com menor desempenho. "
            "Revise os erros de interpretacao e pratique mais questoes."
        )

    agora = datetime.now()
    data_str = agora.strftime("%Y-%m-%d")
    hora_str = agora.strftime("%H%M")
    nome = f"{data_str}_{hora_str}_simulado_{sessao_id[:8] if sessao_id else 'geral'}.md"
    caminho = VAULT_RELATORIOS / nome

    # Montagem do conteudo com frontmatter YAML
    conteudo = (
        "---\n"
        f"tipo: relatorio-simulado\n"
        f"data: {data_str}\n"
        f"sessao_id: {sessao_id}\n"
        f"total: {estatisticas['total']}\n"
        f"acertos: {estatisticas['acertos']}\n"
        f"percentual: {estatisticas['percentual']}\n"
        f"tags: [enem-agent, simulado, relatorio]\n"
        "---\n"
        f"# Relatorio do Simulado - {data_str}\n\n"
        f"## Resumo\n\n"
        f"- Questoes: {estatisticas['total']}\n"
        f"- Acertos: {estatisticas['acertos']}\n"
        f"- Percentual: {estatisticas['percentual']}%\n"
        f"- Tempo medio: {estatisticas['tempo_medio']}s\n"
        f"- Sessao: {sessao_id or 'nao informada'}\n\n"
        f"## Por Area\n\n"
    )

    if estatisticas["por_area"]:
        for area, dados in sorted(estatisticas["por_area"].items()):
            taxa = (dados["acertos"] / dados["total"] * 100) if dados["total"] > 0 else 0
            conteudo += f"- {area}: {dados['acertos']}/{dados['total']} ({taxa:.0f}%)\n"
    else:
        conteudo += "- Nenhuma area classificada.\n"

    conteudo += "\n## Tipos de Erro\n\n"
    if estatisticas["tipos_erro"]:
        for tipo, contagem in sorted(
            estatisticas["tipos_erro"].items(), key=lambda x: -x[1]
        ):
            conteudo += f"- {tipo}: {contagem}\n"
    else:
        conteudo += "- Nenhum erro registrado.\n"

    conteudo += "\n## Recomendacao do Professor\n\n"
    conteudo += recomendacao_texto.strip() + "\n"

    caminho.write_text(conteudo, encoding="utf-8")
    return str(caminho)