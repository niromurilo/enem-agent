"""Validador de questoes geradas.

Inspirado no padrao Evaluator-Optimizer da Anthropic:
- Validador 1: regras em codigo puro (sem IA) — valida formato, campos, duplicatas.
- Validador 2: IA resolve a questao SEM ver o gabarito e compara com o gabarito
  gerado. Permanece desabilitado; a validacao efetiva e feita pelas regras.

Quando as regras aprovam, a questao recebe status 'validada_auto'.
"""

from __future__ import annotations

from typing import Any

from src.loop_agent.contratos import Parecer
from src.loop_agent.estado import hash_questao
from src.texto import normalizar_texto

AREAS_VALIDAS = {"Matematica", "Linguagens", "Natureza", "Humanas"}

# "Exatas" e um nome antigo aceito apenas para ler dados ja persistidos.
_MAPEAMENTO_AREA = {
    "matematica": "Matematica",
    "exatas": "Matematica",
    "linguagens": "Linguagens",
    "natureza": "Natureza",
    "humanas": "Humanas",
}


def _normalizar_area(area: str) -> str:
    """Normaliza a area para o vocabulario canonico usado no restante do app."""
    return _MAPEAMENTO_AREA.get(normalizar_texto(area), area)


def validar_regras(questao: dict[str, Any], estado: dict[str, Any]) -> list[str]:
    """Validador 1: regras em codigo puro, sem IA.

    Verifica:
    - 5 alternativas preenchidas e diferentes
    - Gabarito entre A e E
    - Enunciado com tamanho minimo
    - Area valida
    - Nao e duplicata (pelo hash de enunciado + alternativas)
    """
    problemas: list[str] = []

    alternativas = [
        str(questao.get("alternativa_a", "")).strip(),
        str(questao.get("alternativa_b", "")).strip(),
        str(questao.get("alternativa_c", "")).strip(),
        str(questao.get("alternativa_d", "")).strip(),
        str(questao.get("alternativa_e", "")).strip(),
    ]

    if len([a for a in alternativas if a]) != 5:
        problemas.append("precisa ter exatamente 5 alternativas preenchidas")

    if len(set(a.lower() for a in alternativas if a)) != len(
        [a for a in alternativas if a]
    ):
        problemas.append("ha alternativas repetidas")

    enunciado = str(questao.get("enunciado", "")).strip()
    if len(enunciado) < 80:
        problemas.append("enunciado curto demais (menos de 80 caracteres)")

    gabarito = str(questao.get("gabarito", "")).strip().upper()
    if gabarito not in ("A", "B", "C", "D", "E"):
        problemas.append("gabarito invalido (deve ser A, B, C, D ou E)")

    area = str(questao.get("area", "")).strip()
    area_normalizada = _normalizar_area(area)
    if area_normalizada not in AREAS_VALIDAS:
        problemas.append(f"area invalida: {area}")
    else:
        # Grava sempre o nome canonico (ex: Exatas -> Matematica).
        questao["area"] = area_normalizada

    h = hash_questao(enunciado, alternativas)
    if h in estado.get("hashes_vistos", []):
        problemas.append("questao duplicada (ja existe no banco)")

    return problemas


def avaliar_com_ia(
    _questao: dict[str, Any],
    _sistema_validador: str,
    _chamar_llm_json,
    _tentativas: int = 2,
) -> Parecer:
    """Validador 2: IA resolve a questao SEM ver o gabarito.

    Este validador esta desabilitado por decisao do projeto: a validacao
    automatica usa apenas as regras de codigo do validador 1. Quando for
    reativado, deve devolver um ``Parecer`` com a alternativa escolhida e a
    justificativa, para comparacao com o gabarito gerado.
    """
    return Parecer(
        aprovado=True,
        problemas=[],
        justificativa="Validador de IA desabilitado - usando apenas regras de codigo.",
    )


def validar_questao(
    questao: dict[str, Any],
    estado: dict[str, Any],
    chamar_llm_json,
    sistema_validador: str,
) -> tuple[bool, list[str], str]:
    """Executa os dois validadores em sequencia.

    Retorna (aprovado, problemas, justificativa).
    """
    # Validador 1: regras em codigo puro
    problemas_regras = validar_regras(questao, estado)
    if problemas_regras:
        return False, problemas_regras, ""

    # Validador 2: IA resolvendo sem ver o gabarito
    parecer = avaliar_com_ia(questao, sistema_validador, chamar_llm_json)
    if not parecer.aprovado:
        return False, parecer.problemas, parecer.justificativa

    return True, [], parecer.justificativa
