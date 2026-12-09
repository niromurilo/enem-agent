"""Relatorio de desempenho do simulado.

Este modulo e responsavel por:
- Calcular acertos por area, nivel e tipo de erro
- Identificar tipos de erro mais frequentes
- Sugerir o que revisar amanha (5 habilidades mais fracas)
- Gerar relatorio completo apos o simulado
"""

from __future__ import annotations

from src.rotulos import rotulo_area, rotulo_habilidade, rotulo_nivel, rotulo_tipo_erro


class Report:
    """Gera estatisticas e sugere o que revisar apos um simulado."""

    def __init__(self, respostas: list[dict]) -> None:
        self.respostas = respostas

    def total_acertos(self) -> int:
        """Retorna o numero de acertos."""
        return sum(1 for resposta in self.respostas if resposta["acertou"])

    def total_questoes(self) -> int:
        """Retorna o total de questoes respondidas."""
        return len(self.respostas)

    def percentual_acertos(self) -> float:
        """Retorna o percentual de acertos (0 a 100)."""
        if self.total_questoes() == 0:
            return 0.0
        return (self.total_acertos() / self.total_questoes()) * 100

    def tempo_medio(self) -> float:
        """Retorna o tempo medio de resposta em segundos."""
        tempos: list[float] = []
        for resposta in self.respostas:
            valor = resposta.get("tempo_s")
            if valor is None:
                continue
            try:
                tempos.append(float(valor))
            except (TypeError, ValueError):
                # Mesmo criterio do historico: valor invalido conta como 0.
                tempos.append(0.0)
        if not tempos:
            return 0.0
        return sum(tempos) / len(tempos)

    @staticmethod
    def acertos_por_area(
        respostas: list[dict],
        questoes_por_id: dict[str, dict],
    ) -> dict[str, dict[str, int]]:
        """Retorna acertos e total agrupados por area."""
        resultado: dict[str, dict[str, int]] = {}
        for resposta in respostas:
            questao = questoes_por_id.get(resposta["id_questao"])
            if questao is None:
                continue
            area = questao.get("area", "desconhecida")
            if area not in resultado:
                resultado[area] = {"acertos": 0, "total": 0}
            resultado[area]["total"] += 1
            if resposta["acertou"]:
                resultado[area]["acertos"] += 1
        return resultado

    @staticmethod
    def acertos_por_nivel(
        respostas: list[dict],
        questoes_por_id: dict[str, dict],
    ) -> dict[str, dict[str, int]]:
        """Retorna acertos e total agrupados por nivel."""
        resultado: dict[str, dict[str, int]] = {}
        for resposta in respostas:
            questao = questoes_por_id.get(resposta["id_questao"])
            if questao is None:
                continue
            nivel = questao.get("nivel", "nao_classificado")
            if nivel not in resultado:
                resultado[nivel] = {"acertos": 0, "total": 0}
            resultado[nivel]["total"] += 1
            if resposta["acertou"]:
                resultado[nivel]["acertos"] += 1
        return resultado

    def tipos_erro_frequentes(self) -> dict[str, int]:
        """Retorna contagem de cada tipo de erro entre as questoes erradas."""
        contagem: dict[str, int] = {}
        for resposta in self.respostas:
            if not resposta["acertou"] and resposta["tipo_erro"]:
                tipo = resposta["tipo_erro"]
                contagem[tipo] = contagem.get(tipo, 0) + 1
        return contagem

    @staticmethod
    def questoes_erradas(
        respostas: list[dict],
        questoes_por_id: dict[str, dict],
    ) -> list[dict]:
        """Retorna lista de questoes erradas com dados completos."""
        erradas: list[dict] = []
        for resposta in respostas:
            if not resposta["acertou"]:
                questao = questoes_por_id.get(resposta["id_questao"])
                if questao is not None:
                    item = dict(questao)
                    item["resposta_usuario"] = resposta["resposta_usuario"]
                    item["tipo_erro"] = resposta["tipo_erro"]
                    erradas.append(item)
        return erradas

    @staticmethod
    def sugerir_revisao(
        respostas: list[dict],
        questoes_por_id: dict[str, dict],
    ) -> list[str]:
        """Sugere areas, niveis e habilidades para revisar."""
        sugestoes: list[str] = []

        # Areas com baixo desempenho
        por_area = Report.acertos_por_area(respostas, questoes_por_id)
        for area, dados in sorted(por_area.items()):
            total = dados["total"]
            acertos = dados["acertos"]
            if total > 0 and acertos < total:
                taxa = acertos / total
                if taxa < 0.5:
                    sugestoes.append(
                        f"Revisar {rotulo_area(area)}: apenas {acertos}/{total} acertos "
                        f"({taxa*100:.0f}%)"
                    )
                elif taxa < 0.75:
                    sugestoes.append(
                        f"Reforcar {rotulo_area(area)}: {acertos}/{total} acertos "
                        f"({taxa*100:.0f}%)"
                    )

        # Niveis com baixo desempenho (exceto sem classificacao, que nao e
        # uma dificuldade real e nao gera acao de estudo)
        por_nivel = Report.acertos_por_nivel(respostas, questoes_por_id)
        for nivel, dados in sorted(
            por_nivel.items(), key=lambda item: str(item[0]) if item[0] is not None else ""
        ):
            if nivel is None or nivel == "nao_classificado":
                continue
            total = dados["total"]
            acertos = dados["acertos"]
            if total > 0 and acertos < total:
                taxa = acertos / total
                if taxa < 0.5:
                    sugestoes.append(
                        f"Revisar nível {rotulo_nivel(nivel)}: apenas "
                        f"{acertos}/{total} acertos ({taxa*100:.0f}%)"
                    )

        # Habilidades mais fracas (top 5), separadas por area para nao
        # misturar codigos iguais de areas diferentes.
        por_habilidade = Report.acertos_por_habilidade_area(
            respostas, questoes_por_id
        )
        contador = 0
        for (area, habilidade), dados in por_habilidade.items():
            total = dados["total"]
            acertos = dados["acertos"]
            if total > 0 and acertos < total:
                taxa = acertos / total
                if taxa < 0.75:
                    sugestoes.append(
                        f"Revisar {rotulo_area(area)} · {rotulo_habilidade(habilidade)}: "
                        f"{acertos}/{total} acertos ({taxa*100:.0f}%)"
                    )
                    contador += 1
                    if contador >= 5:
                        break

        # Tipos de erro mais frequentes
        tipos_erro = Report(respostas).tipos_erro_frequentes()
        if tipos_erro:
            tipo_mais_frequente = max(tipos_erro, key=lambda tipo: tipos_erro[tipo])
            quantidade = tipos_erro[tipo_mais_frequente]
            palavra = "ocorrência" if quantidade == 1 else "ocorrências"
            sugestoes.append(
                f"Tipo de erro mais frequente: "
                f"{rotulo_tipo_erro(tipo_mais_frequente)} "
                f"({quantidade} {palavra})"
            )

        if not sugestoes:
            sugestoes.append("Parabéns! Nenhuma área crítica identificada.")

        return sugestoes

    @staticmethod
    def acertos_por_habilidade_area(
        respostas: list[dict],
        questoes_por_id: dict[str, dict],
    ) -> dict[tuple[str, str], dict[str, int]]:
        """Retorna acertos por (area, habilidade), sem misturar areas."""
        resultado: dict[tuple[str, str], dict[str, int]] = {}
        for resposta in respostas:
            questao = questoes_por_id.get(resposta["id_questao"])
            if questao is None:
                continue
            habilidade = questao.get("habilidade")
            if not habilidade:
                continue
            chave = (
                str(questao.get("area") or "Área não informada"),
                str(habilidade),
            )
            if chave not in resultado:
                resultado[chave] = {"acertos": 0, "total": 0}
            resultado[chave]["total"] += 1
            if resposta["acertou"]:
                resultado[chave]["acertos"] += 1
        return dict(
            sorted(
                resultado.items(),
                key=lambda item: (
                    item[1]["acertos"] / item[1]["total"]
                    if item[1]["total"] > 0 else 0
                ),
            )
        )

    @staticmethod
    def acertos_por_habilidade(
        respostas: list[dict],
        questoes_por_id: dict[str, dict],
    ) -> dict[str, dict[str, int]]:
        """Retorna acertos e total agrupados por habilidade."""
        resultado: dict[str, dict[str, int]] = {}
        for resposta in respostas:
            questao = questoes_por_id.get(resposta["id_questao"])
            if questao is None:
                continue
            hab = questao.get("habilidade")
            if not hab:
                continue
            if hab not in resultado:
                resultado[hab] = {"acertos": 0, "total": 0}
            resultado[hab]["total"] += 1
            if resposta["acertou"]:
                resultado[hab]["acertos"] += 1
        ordenado = dict(
            sorted(
                resultado.items(),
                key=lambda item: (
                    item[1]["acertos"] / item[1]["total"]
                    if item[1]["total"] > 0 else 0
                ),
            )
        )
        return ordenado


def gerar_relatorio_texto(
    respostas: list[dict],
    questoes_por_id: dict[str, dict],
) -> str:
    """Gera um relatorio em formato de texto."""
    report = Report(respostas)

    linhas: list[str] = []
    linhas.append("=" * 60)
    linhas.append("RELATÓRIO DO SIMULADO")
    linhas.append("=" * 60)
    linhas.append("")
    linhas.append(f"Total de questões: {report.total_questoes()}")
    linhas.append(f"Acertos: {report.total_acertos()}")
    linhas.append(f"Percentual de acertos: {report.percentual_acertos():.1f}%")
    linhas.append(f"Tempo médio: {report.tempo_medio():.2f}s")
    linhas.append("")

    linhas.append("POR ÁREA:")
    por_area = Report.acertos_por_area(respostas, questoes_por_id)
    for area, dados in sorted(por_area.items()):
        taxa = (dados["acertos"] / dados["total"] * 100) if dados["total"] > 0 else 0
        linhas.append(
            f"  {area}: {dados['acertos']}/{dados['total']} ({taxa:.0f}%)"
        )
    linhas.append("")

    linhas.append("POR NÍVEL:")
    por_nivel = Report.acertos_por_nivel(respostas, questoes_por_id)
    for nivel, dados in sorted(por_nivel.items()):
        taxa = (dados["acertos"] / dados["total"] * 100) if dados["total"] > 0 else 0
        linhas.append(
            f"  {rotulo_nivel(nivel)}: {dados['acertos']}/{dados['total']} "
            f"({taxa:.0f}%)"
        )
    linhas.append("")

    linhas.append("POR HABILIDADE:")
    por_habilidade = Report.acertos_por_habilidade_area(respostas, questoes_por_id)
    if por_habilidade:
        for (area, habilidade), dados in por_habilidade.items():
            taxa = (
                dados["acertos"] / dados["total"] * 100
                if dados["total"] > 0 else 0
            )
            linhas.append(
                f"  {area} · {rotulo_habilidade(habilidade)}: "
                f"{dados['acertos']}/{dados['total']} ({taxa:.0f}%)"
            )
    else:
        linhas.append("  Nenhuma habilidade classificada nesta sessão.")
    linhas.append("")

    linhas.append("TIPOS DE ERRO:")
    tipos = report.tipos_erro_frequentes()
    if tipos:
        for tipo, contagem in sorted(tipos.items(), key=lambda x: -x[1]):
            linhas.append(f"  {rotulo_tipo_erro(tipo)}: {contagem}")
    else:
        linhas.append("  Nenhum erro registrado.")
    linhas.append("")

    linhas.append("SUGESTÕES DE REVISÃO:")
    for sugestao in Report.sugerir_revisao(respostas, questoes_por_id):
        linhas.append(f"  - {sugestao}")
    linhas.append("")

    linhas.append("=" * 60)
    return "\n".join(linhas)
