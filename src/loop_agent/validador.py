"""Validador de questoes geradas.

Inspirado no padrao Evaluator-Optimizer da Anthropic:
- Validador 1: regras em codigo puro (sem IA) — valida formato, campos, duplicatas.
- Validador 2: IA resolve a questao SEM ver o gabarito e compara com o gabarito gerado.

Se ambos aprovam, a questao recebe status 'validada_auto'.
"""

from __future__ import annotations

from typing import Any

from src.loop_agent.contratos import Parecer, QuestaoGerada
from src.loop_agent.estado import hash_questao, ler_estado


AREAS_VALIDAS = {"Matematica", "Linguagens", "Natureza", "Humanas"}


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
    if area not in AREAS_VALIDAS:
        problemas.append(f"area invalida: {area}")

    h = hash_questao(enunciado, alternativas)
    if h in estado.get("hashes_vistos", []):
        problemas.append("questao duplicada (ja existe no banco)")

    return problemas


def avaliar_com_ia(
    questao: dict[str, Any],
    sistema_validador: str,
    chamar_llm_json,
    tentativas: int = 2,
) -> Parecer:
    """Validador 2: IA resolve a questao SEM ver o gabarito.

    Envia apenas o enunciado e as alternativas (sem o gabarito) para o modelo
    resolver. Compara a resposta do modelo com o gabarito gerado.
    """
    alternativas_texto = "\n".join(
        f"{letra}) {texto}"
        for letra, texto in zip(
            "ABCDE",
            [
                questao.get("alternativa_a", ""),
                questao.get("alternativa_b", ""),
                questao.get("alternativa_c", ""),
                questao.get("alternativa_d", ""),
                questao.get("alternativa_e", ""),
            ],
        )
    )

    prompt_usuario = (
        questao.get("enunciado", "")
        + "\n\n"
        + alternativas_texto
        + "\n\nResponda apenas com a letra da alternativa correta e uma justificativa curta."
    )

    objeto, erro = chamar_llm_json(
        sistema=sistema_validador,
        usuario=prompt_usuario,
        modelo_classe=Parecer,
        tentativas=tentativas,
    )

    if objeto is None:
        return Parecer(
            aprovado=False,
            problemas=[f"validador IA nao respondeu: {erro or 'erro desconhecido'}"],
            justificativa="",
        )

    gabarito_gerado = str(questao.get("gabarito", "")).strip().upper()
    resposta_modelo = str(objeto.resposta).strip().upper()

    if resposta_modelo == gabarito_gerado:
        return Parecer(
            aprovado=True,
            problemas=[],
            justificativa=objeto.justificativa or "Resposta do validador confere com o gabarito.",
        )

    return Parecer(
        aprovado=False,
        problemas=[
            f"o validador IA marcou {resposta_modelo}, mas o gabarito gerado e {gabarito_gerado}"
        ],
        justificativa=objeto.justificativa or "",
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
