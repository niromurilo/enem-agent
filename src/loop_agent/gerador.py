"""Gerador de questoes usando IA (Groq/OpenRouter/Ollama) no loop de agentes.

Inspirado no padrao Orchestrator-Workers da Anthropic: o orquestrador decide o
topico, o gerador executa a criacao da questao.
"""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from src.loop_agent.contratos import QuestaoGerada
from src.loop_agent.estado import hash_questao, ler_estado, salvar_estado
from src.loop_agent.llm import chamar_llm_texto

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

def gerar_questao_loop(
    topico: str,
    area: str,
    assunto: str,
    chamar_llm_texto_fn=None,
    estado: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Gera uma questao dentro do loop de agentes.

    ``chamar_llm_texto_fn`` permite injetar um modelo falso nos testes; quando
    omitido, usa ``chamar_llm_texto``. O resultado e validado pelo contrato
    ``QuestaoGerada`` antes de ser devolvido.

    Retorna um dicionario pronto para ser inserido no banco de questoes
    geradas, com campos padronizados (id_questao, origem, verificada, status).
    """
    if estado is None:
        estado = ler_estado()

    chamar_texto = chamar_llm_texto_fn or chamar_llm_texto

    usuario = (
        f"Topico: {topico}\n"
        f"Area: {area}\n"
        f"Assunto: {assunto}\n"
        "Gere uma questao completa seguindo o schema pedido."
    )

    texto_bruto, erro = chamar_texto(
        sistema=SISTEMA_GERADOR,
        usuario=usuario,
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

    texto = texto_bruto.replace("\r\n", "\n")
    texto = _re.sub(r"\*\*|__", "", texto)
    texto = _re.sub(r"(?m)^\s*#+\s*", "", texto)

    def _extrair_bloco(nome: str, parada: str) -> str:
        padrao = (
            rf"(?is)(?:^|\n)\s*(?:{nome})\s*:\s*(.*?)"
            rf"(?=\n\s*(?:{parada})|\Z)"
        )
        m = _re.search(padrao, texto)
        return m.group(1).strip() if m else ""

    def _limpar_trecho(valor: str) -> str:
        valor = _re.sub(r"\*\*(.*?)\*\*", r"\1", valor)
        valor = _re.sub(r"\*(.*?)\*", r"\1", valor)
        valor = valor.replace("\\(", "").replace("\\)", "")
        valor = valor.replace("\\[", "").replace("\\]", "")
        return valor.strip()

    # Extrai o enunciado: tudo antes da primeira alternativa (A) ou 1.)
    enunciado = _extrair_bloco(
        "ENUNCIADO",
        r"\(?[A-E]\)|(?:GABARITO|EXPLICACAO|EXPLICAÇÃO|ASSUNTO)\b",
    )
    if not enunciado:
        match_enunciado = _re.search(
            r"(?is)^(.*?)(?=\n\s*(?:Alternativa\s*)?\(?[A-E][\).\-:]\s)",
            texto,
        )
        if match_enunciado:
            enunciado = match_enunciado.group(1).strip()
        else:
            enunciado = _re.split(
                r"(?i)\s+(?:Alternativa\s*)?\(?[A-E]\)\s+",
                texto,
                maxsplit=1,
            )[0].strip()
    enunciado = _re.sub(
        r"^\s*ENUNCIADO\s*:\s*", "", enunciado, flags=_re.IGNORECASE
    )

    # Limpa o enunciado: remove marcadores markdown e LaTeX soltos
    enunciado = _re.sub(r"\*\*(.*?)\*\*", r"\1", enunciado)  # remove **negrito**
    enunciado = _re.sub(r"\*(.*?)\*", r"\1", enunciado)  # remove *itálico*
    enunciado = enunciado.replace("\\(", "").replace("\\)", "")  # remove \\( e \)
    enunciado = enunciado.replace("\\[", "").replace("\\]", "")  # remove \[ e \]
    enunciado = enunciado.strip()

    # Extrai alternativas: A) texto, B) texto, etc.
    alternativas_extraidas: dict[str, str] = {}
    padrao_alt = _re.compile(
        r"(?ms)^\s*(?:Alternativa\s*)?\(?([A-E])[\).\-:]\s*"
        r"(.*?)(?=^\s*(?:Alternativa\s*)?\(?[A-E][\).\-:]\s|\n\s*GABARITO\b|\Z)"
    )
    for match_alt in padrao_alt.finditer(texto):
        alternativas_extraidas[match_alt.group(1).upper()] = _limpar_trecho(
            match_alt.group(2)
        )

    # Fallback para alternativas escritas na mesma linha.
    if len(alternativas_extraidas) < 5:
        for letra in "ABCDE":
            if letra in alternativas_extraidas:
                continue
            padrao = (
                rf"(?is)(?<![A-Z]){letra}\)\s*(.+?)"
                rf"(?=\s*[A-E]\)\s|\s*(?:GABARITO|EXPLICACAO|ASSUNTO)\s*:|\Z)"
            )
            match_linha = _re.search(padrao, texto)
            if match_linha:
                alternativas_extraidas[letra] = _limpar_trecho(
                    match_linha.group(1)
                )

    alternativa_a = alternativas_extraidas.get("A", "")
    alternativa_b = alternativas_extraidas.get("B", "")
    alternativa_c = alternativas_extraidas.get("C", "")
    alternativa_d = alternativas_extraidas.get("D", "")
    alternativa_e = alternativas_extraidas.get("E", "")

    # Extrai gabarito (aceita GABARITO: A, GABARITO: (A), RESPOSTA: A)
    gabarito_match = _re.search(
        r"(?i)\b(?:GABARITO|RESPOSTA)\s*:\s*\(?\s*([A-E])\b", texto
    )
    gabarito = gabarito_match.group(1).upper() if gabarito_match else ""

    # Extrai explicacao (pode ocupar mais de uma linha)
    explicacao = _limpar_trecho(
        _extrair_bloco(r"EXPLICACAO|EXPLICAÇÃO", r"ASSUNTO\b")
    )

    # Extrai assunto
    assunto_match = _re.search(
        r"(?is)(?:^|\n)\s*ASSUNTO\s*:\s*(.+)", texto
    )
    assunto_extraido = (
        _limpar_trecho(assunto_match.group(1)) if assunto_match else ""
    )

    # Valida campos obrigatorios
    if not enunciado:
        return {
            "sucesso": False,
            "erro": "enunciado nao encontrado na resposta",
            "questao": None,
        }
    if not all(
        (alternativa_a, alternativa_b, alternativa_c, alternativa_d, alternativa_e)
    ):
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
    questao: dict[str, Any] = {
        "id_questao": "gerada-" + h[:12],
        "topico": topico,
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

    # O contrato e a ultima barreira antes de o orquestrador ver a questao.
    try:
        QuestaoGerada.model_validate(questao)
    except ValidationError as exc:
        primeiro_erro = exc.errors()[0]
        return {
            "sucesso": False,
            "erro": (
                "questao fora do contrato "
                f"({primeiro_erro['loc']}: {primeiro_erro['msg']})"
            ),
            "questao": None,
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
