"""Rotulos em portugues para exibicao na CLI e na interface web."""

from __future__ import annotations

NIVEL_ROTULOS = {
    "facil": "Fácil",
    "medio": "Médio",
    "dificil": "Difícil",
    "nao_classificado": "Sem classificação",
}

TIPO_ERRO_ROTULOS = {
    "conhecimento": "Conhecimento",
    "interpretacao": "Interpretação",
    "calculo": "Cálculo",
    "estrategia": "Estratégia",
    "desatencao": "Desatenção",
    "tempo": "Tempo",
}

PROVIDER_ROTULOS = {
    "auto": "Automático",
    "groq": "Groq (nuvem)",
    "ollama": "Ollama (local)",
}


def rotulo_nivel(nivel: str | None) -> str:
    """Devolve um rotulo legivel para o nivel de dificuldade."""
    if not nivel:
        return NIVEL_ROTULOS["nao_classificado"]
    return NIVEL_ROTULOS.get(str(nivel), str(nivel))


def rotulo_habilidade(codigo: object) -> str:
    """Devolve o codigo da habilidade no formato H1, H10, etc."""
    if codigo is None:
        return "Sem habilidade"
    texto = str(codigo).strip()
    if not texto:
        return "Sem habilidade"
    if texto.upper().startswith("H"):
        return texto.upper()
    return f"H{texto}"


def rotulo_tipo_erro(tipo: str | None) -> str:
    """Devolve um rotulo legivel para o tipo de erro."""
    if not tipo:
        return "Não informado"
    return TIPO_ERRO_ROTULOS.get(str(tipo), str(tipo))


AREA_ROTULOS = {
    "Matematica": "Matemática",
    "Linguagens": "Linguagens",
    "Humanas": "Ciências Humanas",
    "Natureza": "Ciências da Natureza",
}


def rotulo_area(area: str | None) -> str:
    """Devolve um rotulo legivel para a area do ENEM, apenas para exibicao."""
    if not area:
        return "Sem área"
    return AREA_ROTULOS.get(str(area), str(area))


def rotulo_provider(provider: str | None) -> str:
    """Devolve um rotulo legivel para o provedor de IA."""
    if not provider:
        return PROVIDER_ROTULOS["auto"]
    return PROVIDER_ROTULOS.get(str(provider), str(provider))
