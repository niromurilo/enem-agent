"""Utilitarios de texto: normalizacao e exibicao segura no terminal."""

from __future__ import annotations

import re
import unicodedata

# Sequencias de escape ANSI/OSC podem mover o cursor, mudar cores ou executar
# acoes no terminal. Nunca devem chegar ao usuario vindas de um modelo.
_SEQUENCIA_TERMINAL = re.compile(
    r"\x1b\[[0-?]*[ -/]*[@-~]"  # CSI
    r"|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)"  # OSC
    r"|\x1b[@-_]"  # demais escapes
)

# Controles bidirecionais podem inverter a ordem visual do texto e esconder
# conteudo malicioso; nao tem uso legitimo na saida do programa.
_CONTROLE_BIDI = re.compile("[\u200e\u200f\u202a-\u202e\u2066-\u2069]")

# Identificadores que nao devem ser gravados em logs nem exibidos em erros.
_SEGREDO = re.compile(
    r"\b(?:org_[A-Za-z0-9]{6,}"
    r"|gsk_[A-Za-z0-9_-]{8,}"
    r"|sk-[A-Za-z0-9_-]{10,}"
    r"|AIza[0-9A-Za-z_-]{20,})\b"
)


def normalizar_texto(texto: str) -> str:
    """Remove acentos e converte para minusculo para comparacao."""
    if not texto:
        return ""
    texto = texto.strip().lower()
    texto = unicodedata.normalize("NFD", texto)
    return "".join(c for c in texto if unicodedata.category(c) != "Mn")


def sanitizar_para_terminal(texto: object) -> str:
    """Remove escapes ANSI e caracteres de controle antes de imprimir."""
    if texto is None:
        return ""
    limpo = str(texto).replace("\r\n", "\n").replace("\r", "\n")
    limpo = _SEQUENCIA_TERMINAL.sub("", limpo)
    limpo = _CONTROLE_BIDI.sub("", limpo)
    return "".join(
        caractere
        for caractere in limpo
        if caractere in "\n\t" or unicodedata.category(caractere) != "Cc"
    )


def redigir_segredos(texto: object) -> str:
    """Substitui identificadores sensiveis (organizacao/chaves) por marcador."""
    if texto is None:
        return ""
    return _SEGREDO.sub("[removido]", str(texto))
