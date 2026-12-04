"""Simulado integrado ao loop de agentes.

Usa questoes oficiais do INEP (data/processed/) e questoes geradas
aprovadas pelo humano (data/user/questoes_geradas.json com status
aprovada_humana). Registra respostas em data/user/respostas.jsonl.
"""

from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from src.config import BASE_DIR, USER_DIR
from src.loop_agent.estado import ler_estado, salvar_estado, registrar_evento

RESPOSTAS_FILE = USER_DIR / "respostas.jsonl"
QUESTOES_GERADAS_FILE = USER_DIR / "questoes_geradas.json"


def _carregar_questoes_oficiais(area: str | None = None, quantidade: int | None = None) -> list[dict[str, Any]]:
    """Carrega questoes oficiais do banco processado (fora do git)."""
    questoes: list[dict[str, Any]] = []
    processed_dir = BASE_DIR / "data" / "processed"
    if not processed_dir.exists():
        return questoes

    for caminho in sorted(processed_dir.glob("questoes_*.json")):
        with open(caminho, encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
        if not isinstance(dados, list):
            continue
        for q in dados:
            if area is not None:
                area_q = str(q.get("area", "")).strip()
                area_busca = str(area).strip()
                if area_q.lower() != area_busca.lower():
                    continue
            questoes.append(q)
            if quantidade is not None and len(questoes) >= quantidade:
                return questoes
    return questoes


def _carregar_questoes_aprovadas_humana(area: str | None = None, quantidade: int | None = None) -> list[dict[str, Any]]:
    """Carrega questoes geradas aprovadas pelo humano para o simulado."""
    if not QUESTOES_GERADAS_FILE.exists():
        return []

    with open(QUESTOES_GERADAS_FILE, encoding="utf-8") as arquivo:
        questoes = json.load(arquivo)

    if not isinstance(questoes, list):
        return []

    filtradas = []
    for q in questoes:
        if q.get("status") != "aprovada_humana":
            continue
        if q.get("verificada") != "sim":
            continue
        if area is not None:
            area_q = str(q.get("area", "")).strip()
            area_busca = str(area).strip()
            if area_q.lower() != area_busca.lower():
                continue
        filtradas.append(q)
        if quantidade is not None and len(filtradas) >= quantidade:
            break

    return filtradas


def carregar_questoes_simulado(
    area: str | None = None,
    quantidade: int = 10,
    incluir_oficiais: bool = True,
    incluir_geradas: bool = True,
) -> list[dict[str, Any]]:
    """Carrega questoes para o simulado.

    Mistura questoes oficiais do INEP com questoes geradas aprovadas pelo
    humano. Oficiais vem primeiro, depois as geradas.
    """
    questoes: list[dict[str, Any]] = []

    if incluir_oficiais:
        oficiais = _carregar_questoes_oficiais(area=area, quantidade=quantidade)
        questoes.extend(oficiais)
        quantidade_restante = quantidade - len(oficiais)
    else:
        quantidade_restante = quantidade

    if incluir_geradas and quantidade_restante > 0:
        geradas = _carregar_questoes_aprovadas_humana(
            area=area, quantidade=quantidade_restante
        )
        questoes.extend(geradas)

    return questoes[:quantidade]


def aplicar_simulado(
    questoes: list[dict[str, Any]],
    sessao_id: str | None = None,
) -> dict[str, Any]:
    """Executa o simulado interativo no terminal e retorna o resultado completo."""
    if not questoes:
        return {
            "sessao_id": sessao_id or "",
            "total": 0,
            "acertos": 0,
            "percentual": 0.0,
            "tempo_medio": 0.0,
            "respostas": [],
            "erro": "Nenhuma questao encontrada para o simulado.",
        }

    from src.quiz import Quiz, ler_resposta, escolher_tipo_erro, TIPOS_ERRO

    questoes_por_id = {str(q.get("id_questao", i)): q for i, q in enumerate(questoes)}
    quiz = Quiz(questoes)
    respostas_detalhadas: list[dict[str, Any]] = []

    inicio_sessao = time.time()

    while True:
        questao = quiz.proxima_questao()
        if questao is None:
            break

        print("\n" + "=" * 60)
        print("Questao " + str(questao.get("numero", "?")))
        print(
            "Ano: "
            + str(questao.get("ano", "?"))
            + " | Area: "
            + str(questao.get("area", "?"))
        )
        if questao.get("nivel"):
            print("Nivel: " + str(questao["nivel"]))
        print("=" * 60)
        print(str(questao.get("enunciado", "(sem enunciado)")))
        print()

        for letra in ["a", "b", "c", "d", "e"]:
            texto = str(questao.get("alternativa_" + letra, ""))
            if texto:
                print(letra.upper() + " " + texto)

        if questao.get("tem_imagem") and questao.get("imagens"):
            print("\n[Figura(s):]")
            for img in questao["imagens"]:
                print("  " + str(img))

        print()
        inicio = time.time()
        resposta, _ = ler_resposta()
        fim = time.time()
        tempo_s = round(fim - inicio, 2)

        gabarito = str(questao.get("gabarito", "")).upper()
        acertou = resposta == gabarito

        if acertou:
            print("\nCorreto!")
            quiz.registrar_resposta(
                id_questao=str(questao.get("id_questao", "")),
                resposta_usuario=resposta,
                gabarito=gabarito,
                tempo_s=tempo_s,
            )
            tipo_erro = None
        else:
            print("\nErrado. O gabarito e a alternativa " + gabarito + ".")
            explicacao = str(questao.get("explicacao", ""))
            if explicacao:
                print("Explicacao: " + explicacao)
            tipo_erro = escolher_tipo_erro()
            quiz.registrar_resposta(
                id_questao=str(questao.get("id_questao", "")),
                resposta_usuario=resposta,
                gabarito=gabarito,
                tipo_erro=tipo_erro,
                tempo_s=tempo_s,
            )

        respostas_detalhadas.append(
            {
                "id_questao": str(questao.get("id_questao", "")),
                "resposta": resposta,
                "gabarito": gabarito,
                "acertou": acertou,
                "tipo_erro": tipo_erro,
                "tempo_s": tempo_s,
                "area": questao.get("area"),
                "ano": questao.get("ano"),
                "assunto": questao.get("assunto"),
            }
        )

    # Salva historico no banco local
    quiz.salvar_historico(questoes_por_id)

    # Registra eventos no loop
    estado = ler_estado()
    estado.setdefault("sessoes_simulado", [])
    estado["sessoes_simulado"].append(
        {
            "sessao_id": sessao_id,
            "quando": time.time(),
            "total": quiz.total_respondidas(),
            "acertos": quiz.calcular_acertos(),
        }
    )
    salvar_estado(estado)

    registrar_evento(
        "simulado",
        "simulado_concluido",
        sessao_id=sessao_id,
        total=quiz.total_respondidas(),
        acertos=quiz.calcular_acertos(),
    )

    # Registra respostas no arquivo jsonl
    USER_DIR.mkdir(parents=True, exist_ok=True)
    agora = datetime.now().isoformat()
    with open(RESPOSTAS_FILE, "a", encoding="utf-8") as arquivo:
        for r in respostas_detalhadas:
            registro = {
                "quando": agora,
                "sessao_id": sessao_id,
                **r,
            }
            arquivo.write(json.dumps(registro, ensure_ascii=False) + "\n")

    return {
        "sessao_id": sessao_id or "",
        "total": quiz.total_respondidas(),
        "acertos": quiz.calcular_acertos(),
        "percentual": quiz.percentual_acertos(),
        "tempo_medio": quiz.tempo_medio(),
        "respostas": respostas_detalhadas,
        "questoes_por_id": questoes_por_id,
    }