"""Gerador de questoes usando IA (Ollama/Groq) dentro do loop de agentes.

Inspirado no padrao Orchestrator-Workers da Anthropic: o orquestrador decide o
topico, o gerador executa a criacao da questao.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from src.loop_agent.contratos import QuestaoGerada
from src.loop_agent.llm import chamar_llm_texto
from src.loop_agent.estado import hash_questao, salvar_estado, ler_estado

SISTEMA_GERADOR = (
    "Voce e um professor de cursinho do ENEM. Crie UMA questao de multipla "
    "escolha, em portugues do Brasil, com texto-base curto, enunciado, 5 "
    "alternativas plausiveis (só uma correta), o gabarito, a habilidade e a "
    "explicacao. Responda APENAS no seguinte formato de texto, sem tags "
    "think, sem blocos de codigo, sem JSON:\n\n"
    "ENUNCIADO: <o enunciado da questao>\n"
    "A) <alternativa A>\n"
    "B) <alternativa B>\n"
    "C) <alternativa C>\n"
    "D) <alternativa D>\n"
    "E) <alternativa E>\n"
    "GABARITO: <letra A a E>\n"
    "EXPLICACAO: <explicacao curta>\n"
    "ASSUNTO: <assunto da questao>"
)

# Schema intermediario para validacao DEPOIS da geracao (nao usado no prompt)
class _QuestaoSaida(BaseModel):
    enunciado: str
    alternativa_a: str
    alternativa_b: str
    alternativa_c: str
    alternativa_d: str
    alternativa_e: str
    gabarito: str
    explicacao: str
    assunto: str


def gerar_questao_loop(
    topico: str,
    area: str,
    assunto: str,
    chamar_llm_json_fn,
    estado: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Gera uma questao dentro do loop de agentes.

    Retorna um dicionario pronto para ser inserido no banco de questoes
    geradas, com campos padronizados (id_questao, origem, verificada, status).
    """
    if estado is None:
        estado = ler_estado()

    usuario = (
        f"Topico: {topico}\n"
        f"Area: {area}\n"
        f"Assunto: {assunto}\n"
        "Gere uma questao completa seguindo o schema pedido."
    )

    texto_bruto, erro = chamar_llm_texto(
        sistema=SISTEMA_GERADOR,
        usuario=usuario,
        think=True,
        num_predict=1500,
        temperatura=0.1,
        tentativas=3,
    )

    if texto_bruto is None:
        return {
            "sucesso": False,
            "erro": erro or "falha desconhecida ao gerar",
            "questao": None,
        }

    # Extrai campos por regex do texto estruturado (formato flexível)
    import re as _re

    texto = texto_bruto

    def _extrair_campo(nome: str) -> str:
        padrao = rf"{nome}:\s*(.+)"
        m = _re.search(padrao, texto, flags=_re.IGNORECASE | _re.MULTILINE)
        if m:
            return m.group(1).strip()
        return ""

    # Extrai o enunciado: tudo antes da primeira alternativa (A) ou 1.)
    enunciado = ""
    match_enunciado = _re.search(
        r"^(.*?)\n\s*[A-E]\)\s", texto, flags=_re.DOTALL | _re.IGNORECASE
    )
    if match_enunciado:
        enunciado = match_enunciado.group(1).strip()
    else:
        # Tenta encontrar o enunciado como texto antes da primeira alternativa numerada
        match_enunciado2 = _re.search(
            r"^(.*?)\n\s*\d+\)\s", texto, flags=_re.DOTALL
        )
        if match_enunciado2:
            enunciado = match_enunciado2.group(1).strip()

    # Limpa o enunciado: remove marcadores markdown e LaTeX soltos
    enunciado = _re.sub(r"\*\*(.*?)\*\*", r"\1", enunciado)  # remove **negrito**
    enunciado = _re.sub(r"\*(.*?)\*", r"\1", enunciado)  # remove *itálico*
    enunciado = enunciado.replace("\\(", "").replace("\\)", "")  # remove \\( e \)
    enunciado = enunciado.replace("\\[", "").replace("\\]", "")  # remove \[ e \]
    enunciado = enunciado.strip()

    # Extrai alternativas: A) texto, B) texto, etc.
    alternativas_raw = []
    for letra in "ABCDE":
        padrao = rf"{letra}\)\s*(.+?)(?=\s*[A-E]\)\s|GABARITO:|$)"
        m = _re.search(padrao, texto, flags=_re.IGNORECASE | _re.DOTALL)
        if m:
            alt = m.group(1).strip()
            alt = _re.sub(r"\*\*(.*?)\*\*", r"\1", alt)  # remove **negrito**
            alt = _re.sub(r"\*(.*?)\*", r"\1", alt)  # remove *itálico*
            alternativas_raw.append(alt)

    alternativa_a = alternativas_raw[0] if len(alternativas_raw) > 0 else ""
    alternativa_b = alternativas_raw[1] if len(alternativas_raw) > 1 else ""
    alternativa_c = alternativas_raw[2] if len(alternativas_raw) > 2 else ""
    alternativa_d = alternativas_raw[3] if len(alternativas_raw) > 3 else ""
    alternativa_e = alternativas_raw[4] if len(alternativas_raw) > 4 else ""

    # Extrai gabarito
    gabarito_match = _re.search(
        r"GABARITO:\s*\*\*?([A-E])\*\*?", texto, flags=_re.IGNORECASE
    )
    gabarito = gabarito_match.group(1).upper() if gabarito_match else ""

    # Extrai explicacao
    explicacao = _extrair_campo("EXPLICACAO")
    explicacao = _re.sub(r"\*\*(.*?)\*\*", r"\1", explicacao)
    explicacao = _re.sub(r"\*(.*?)\*", r"\1", explicacao)

    # Extrai assunto
    assunto_extraido = _extrair_campo("ASSUNTO")

    # Valida campos obrigatorios
    if not enunciado:
        return {
            "sucesso": False,
            "erro": "enunciado nao encontrado na resposta",
            "questao": None,
        }
    if not alternativa_a or not alternativa_b or not alternativa_c or not alternativa_d or not alternativa_e:
        return {
            "sucesso": False,
            "erro": "alternativas incompletas na resposta",
            "questao": None,
        }
    if gabarito not in ("A", "B", "C", "D", "E"):
        return {
            "sucesso": False,
            "erro": f"gabarito invalido: {gabarito}",
            "questao": None,
        }

    alternativas = [alternativa_a, alternativa_b, alternativa_c, alternativa_d, alternativa_e]
    h = hash_questao(enunciado, alternativas)

    # Monta a questao padronizada
    alternativas = [alternativa_a, alternativa_b, alternativa_c, alternativa_d, alternativa_e]
    h = hash_questao(enunciado, alternativas)

    questao = {
        "id_questao": "gerada-" + h[:12],
        "ano": 2027,
        "caderno": None,
        "numero": None,
        "area": area,
        "area_inep": {
            "Matematica": "MT",
            "Linguagens": "LC",
            "Natureza": "CN",
            "Humanas": "CH",
        }.get(area),
        "assunto": assunto or assunto_extraido,
        "dificuldade": "nao_classificado",
        "comando_questao": "Escolha a alternativa correta.",
        "habilidade": None,
        "nivel": "nao_classificado",
        "parametro_b": None,
        "fonte": "gerada",
        "enunciado": enunciado,
        "alternativa_a": alternativa_a,
        "alternativa_b": alternativa_b,
        "alternativa_c": alternativa_c,
        "alternativa_d": alternativa_d,
        "alternativa_e": alternativa_e,
        "gabarito": gabarito,
        "explicacao": explicacao,
        "tem_imagem": False,
        "imagens": [],
        "origem": "gerada",
        "verificada": "nao",
        "status": "rascunho",
        "_hash": h,
    }

    # Verifica duplicata antes de retornar
    if h in estado.get("hashes_vistos", []):
        return {
            "sucesso": False,
            "erro": "questao duplicada detectada",
            "questao": questao,
        }

    return {
        "sucesso": True,
        "erro": None,
        "questao": questao,
        "_hash": h,
    }


def aprovar_questao(id_questao: str) -> dict[str, Any] | None:
    """Marca uma questao gerada como aprovada pelo humano.

    Atualiza o estado local para que a questao entre no simulado.
    """
    estado = ler_estado()
    for q in estado.get("questoes_aprovadas", []):
        if q.get("id_questao") == id_questao:
            q["status"] = "aprovada_humana"
            q["verificada"] = "sim"
            salvar_estado(estado)
            return q
    return None


def rejeitar_questao(id_questao: str) -> dict[str, Any] | None:
    """Marca uma questao como rejeitada."""
    estado = ler_estado()
    for q in estado.get("questoes_aprovadas", []):
        if q.get("id_questao") == id_questao:
            q["status"] = "rejeitada"
            salvar_estado(estado)
            return q
    return None
