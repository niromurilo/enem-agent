"""Planejador de questoes baseado no relatorio de simulado.

Le o relatorio mais recente do cofre. Quando o relatorio tem a secao
``## Por Habilidade``, identifica as 3 habilidades mais fracas (menor taxa de
acerto) e cria pedidos de geracao na fila para o Gerador.

Se nao existir relatorio, a secao estiver ausente ou nao houver dados por
habilidade, cria tarefas com topicos padrao para nao travar o ciclo.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from src.config import VAULT_RELATORIOS
from src.loop_agent.fila import criar_tarefa

TOPICOS_PADRAO = [
    ("funcoes do 2o grau", "Matematica", "Equacoes do segundo grau"),
    ("fotossíntese", "Natureza", "Processo de conversao de luz em energia"),
    ("revolucao industrial", "Humanas", "Transformacoes economicas e sociais do seculo 18"),
]


def _listar_relatorios() -> list[Path]:
    """Lista relatorios de simulado, do mais recente para o mais antigo.

    O cofre tambem guarda relatorios de geracao; eles nao tem dados de
    desempenho e precisam ser ignorados para nao esconder o ultimo simulado.
    Ordena pelo nome (formato YYYY-MM-DD_HHMM_...), mais confiavel que
    st_mtime no Windows.
    """
    if not VAULT_RELATORIOS.exists():
        return []

    arquivos = []
    for caminho in VAULT_RELATORIOS.glob("*.md"):
        try:
            inicio = caminho.read_text(encoding="utf-8")[:500]
        except OSError:
            continue
        if "tipo: relatorio-simulado" in inicio:
            arquivos.append(caminho)

    return sorted(arquivos, key=lambda p: p.name, reverse=True)


def _ler_relatorio(caminho: Path) -> dict[str, Any]:
    """Lê um arquivo de relatorio e retorna seus dados (frontmatter + corpo)."""
    texto = caminho.read_text(encoding="utf-8")
    dados: dict[str, Any] = {}

    # Extrai frontmatter YAML
    if texto.startswith("---\n"):
        fim = texto.find("\n---\n", 4)
        if fim != -1:
            bloco = texto[4:fim]
            for linha in bloco.splitlines():
                if ":" in linha:
                    chave, valor = linha.split(":", 1)
                    dados[chave.strip()] = valor.strip()

    # Extrai dados por area do corpo
    dados["por_area"] = _extrair_por_area(texto)
    dados["por_habilidade"] = _extrair_por_habilidade(texto)

    return dados


def _extrair_por_area(texto: str) -> dict[str, dict[str, int]]:
    """Extrai estatísticas por área do corpo do relatório."""
    resultado: dict[str, dict[str, int]] = {}
    secao = False
    for linha in texto.splitlines():
        if linha.strip() == "## Por Area":
            secao = True
            continue
        if secao:
            if linha.strip().startswith("## "):
                break
            match = re.match(r"- (.+?): (\d+)/(\d+) \((\d+)%\)", linha.strip())
            if match:
                area = match.group(1).strip()
                acertos = int(match.group(2))
                total = int(match.group(3))
                resultado[area] = {"acertos": acertos, "total": total}
    return resultado


def _extrair_por_habilidade(texto: str) -> dict[str, dict[str, Any]]:
    """Extrai estatísticas por habilidade do corpo do relatório."""
    resultado: dict[str, dict[str, Any]] = {}
    secao = False
    for linha in texto.splitlines():
        if linha.strip() == "## Por Habilidade":
            secao = True
            continue
        if secao:
            if linha.strip().startswith("## "):
                break
            match = re.match(r"- (.+?) · (.+?): (\d+)/(\d+) \((\d+)%\)", linha.strip())
            if match:
                area = match.group(1).strip()
                habilidade = match.group(2).strip()
                acertos = int(match.group(3))
                total = int(match.group(4))
                chave = f"{area} · {habilidade}"
                resultado[chave] = {
                    "area": area,
                    "habilidade": habilidade,
                    "acertos": acertos,
                    "total": total,
                }
    return resultado


def _selecionar_top_3_fracas(
    por_habilidade: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Seleciona as 3 habilidades com menor percentual de acerto."""
    habilidades_com_dados = [
        (chave, dados)
        for chave, dados in por_habilidade.items()
        if dados["total"] > 0
    ]

    def taxa_acerto(item: tuple[str, dict[str, Any]]) -> float:
        dados = item[1]
        return dados["acertos"] / dados["total"] if dados["total"] > 0 else 0.0

    habilidades_com_dados.sort(key=taxa_acerto)
    top_3 = habilidades_com_dados[:3]

    resultado = []
    for chave, dados in top_3:
        resultado.append(
            {
                "area": dados["area"],
                "habilidade": dados["habilidade"],
                "acertos": dados["acertos"],
                "total": dados["total"],
                "taxa_acerto": taxa_acerto((chave, dados)),
            }
        )
    return resultado


def _criar_tarefa_planejada(
    area: str,
    habilidade: str,
    topico: str,
    assunto: str,
    meta_aprovadas: int = 1,
) -> str:
    """Cria uma tarefa na fila para o Gerador."""
    dados = {
        "tipo": "geracao_planejada",
        "area": area,
        "habilidade": habilidade,
        "topico": topico,
        "assunto": assunto,
        "meta_aprovadas": meta_aprovadas,
        "origem": "planejador",
    }
    return criar_tarefa(
        titulo=f"Gerar questao: {topico} ({area})",
        descricao=f"Gerar questao de {assunto} para a area {area} (habilidade: {habilidade})",
        dados=dados,
    )


def _topicos_padrao() -> list[dict[str, Any]]:
    """Retorna topicos padrao quando nao ha relatorio previu."""
    resultado = []
    for topico, area, assunto in TOPICOS_PADRAO:
        resultado.append(
            {
                "area": area,
                "habilidade": "nao_classificado",
                "topico": topico,
                "assunto": assunto,
                "motivo": "sem_relatorio_previo",
            }
        )
    return resultado


def executar_planejador() -> dict[str, Any]:
    """Executa o planejador: le relatorio, cria tarefas na fila.

    Retorna um dicionario com o resultado da execucao.
    """
    relatorios = _listar_relatorios()

    if not relatorios:
        # Nao ha relatorio: cria tarefas com topicos padrao
        tarefas_criadas = []
        for topico in _topicos_padrao():
            id_tarefa = _criar_tarefa_planejada(
                area=topico["area"],
                habilidade=topico["habilidade"],
                topico=topico["topico"],
                assunto=topico["assunto"],
            )
            tarefas_criadas.append(
                {
                    "id": id_tarefa,
                    "topico": topico["topico"],
                    "area": topico["area"],
                    "habilidade": topico["habilidade"],
                    "assunto": topico["assunto"],
                    "motivo": topico["motivo"],
                }
            )
        return {
            "sucesso": True,
            "relatorio_usado": None,
            "habilidades_fracas": [],
            "tarefas_criadas": tarefas_criadas,
            "total_tarefas": len(tarefas_criadas),
        }

    # Usa o relatorio mais recente
    caminho_relatorio = relatorios[0]
    dados_relatorio = _ler_relatorio(caminho_relatorio)

    por_habilidade = dados_relatorio.get("por_habilidade", {})

    if not por_habilidade:
        # Relatorio nao tem dados por habilidade: usa topicos padrao
        tarefas_criadas = []
        for topico in _topicos_padrao():
            id_tarefa = _criar_tarefa_planejada(
                area=topico["area"],
                habilidade=topico["habilidade"],
                topico=topico["topico"],
                assunto=topico["assunto"],
            )
            tarefas_criadas.append(
                {
                    "id": id_tarefa,
                    "topico": topico["topico"],
                    "area": topico["area"],
                    "habilidade": topico["habilidade"],
                    "assunto": topico["assunto"],
                    "motivo": "sem_dados_habilidade",
                }
            )
        return {
            "sucesso": True,
            "relatorio_usado": str(caminho_relatorio),
            "habilidades_fracas": [],
            "tarefas_criadas": tarefas_criadas,
            "total_tarefas": len(tarefas_criadas),
        }

    # Seleciona as 3 habilidades mais fracas
    top_3 = _selecionar_top_3_fracas(por_habilidade)

    # Cria tarefas para cada habilidade fraca
    tarefas_criadas = []
    for habilidade_fraca in top_3:
        # Determina o topico com base na area/habilidade
        topico_revisao = (
            f"Revisao: {habilidade_fraca['habilidade']} ({habilidade_fraca['area']})"
        )
        assunto = (
            f"Revisar {habilidade_fraca['habilidade']} - "
            f"taxa de acerto: {habilidade_fraca['taxa_acerto']*100:.0f}%"
        )
        id_tarefa = _criar_tarefa_planejada(
            area=habilidade_fraca["area"],
            habilidade=habilidade_fraca["habilidade"],
            topico=topico_revisao,
            assunto=assunto,
        )
        tarefas_criadas.append(
            {
                "id": id_tarefa,
                "topico": topico_revisao,
                "area": habilidade_fraca["area"],
                "habilidade": habilidade_fraca["habilidade"],
                "assunto": assunto,
                "motivo": "habilidade_fraca",
                "taxa_acerto": habilidade_fraca["taxa_acerto"],
            }
        )

    return {
        "sucesso": True,
        "relatorio_usado": str(caminho_relatorio),
        "habilidades_fracas": [
            {
                "area": h["area"],
                "habilidade": h["habilidade"],
                "acertos": h["acertos"],
                "total": h["total"],
                "taxa_acerto": h["taxa_acerto"],
            }
            for h in top_3
        ],
        "tarefas_criadas": tarefas_criadas,
        "total_tarefas": len(tarefas_criadas),
    }


if __name__ == "__main__":
    resultado = executar_planejador()
    print(json.dumps(resultado, ensure_ascii=False, indent=2))
