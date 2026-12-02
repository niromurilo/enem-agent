"""Formatacao segura de textos e imagens para a interface web."""

from __future__ import annotations

import html
import re
from datetime import datetime
from urllib.parse import urlparse

from markupsafe import Markup

from src.texto import sanitizar_para_terminal

_IMAGEM_MARKDOWN = re.compile(r"!\[([^\]]*)\]\((https://[^)\s]+)\)")
_NEGRITO = re.compile(r"\*\*(.+?)\*\*", re.DOTALL)
_HOSTS_IMAGEM = {"enem.dev"}


def url_imagem_segura(url: object) -> str | None:
    """Retorna a URL apenas se for HTTPS de um host oficial permitido."""
    if not url:
        return None
    endereco = str(url).strip()
    try:
        partes = urlparse(endereco)
    except ValueError:
        return None
    if partes.scheme != "https" or not partes.hostname:
        return None
    if partes.username or partes.password:
        return None
    host = partes.hostname.lower()
    if host != "enem.dev" and not host.endswith(".enem.dev"):
        return None
    return endereco


def _formatar_trecho(trecho: str) -> str:
    """Escapa HTML e aplica negrito simples, sem permitir tags do usuario."""
    seguro = html.escape(trecho)
    return _NEGRITO.sub(lambda achado: f"<strong>{achado.group(1)}</strong>", seguro)


def renderizar_texto(texto: object) -> Markup:
    """Escapa o texto e formata apenas negrito e imagens oficiais.

    A saida e segura para ser inserida com ``|safe`` no template: todo o
    conteudo digitado pelo usuario ou vindo da API passa por ``html.escape``
    antes de qualquer tag ser criada.
    """
    bruto = sanitizar_para_terminal(texto).replace("\r\n", "\n")
    partes: list[str] = []
    posicao = 0
    for achado in _IMAGEM_MARKDOWN.finditer(bruto):
        partes.append(_formatar_trecho(bruto[posicao : achado.start()]))
        url = url_imagem_segura(achado.group(2))
        alt = html.escape(achado.group(1) or "Figura da questão", quote=True)
        if url:
            src = html.escape(url, quote=True)
            partes.append(
                '<img class="imagem-questao" '
                f'src="{src}" alt="{alt}" loading="lazy" '
                'referrerpolicy="no-referrer">'
            )
        else:
            partes.append(alt)
        posicao = achado.end()
    partes.append(_formatar_trecho(bruto[posicao:]))
    # Todo trecho passa por html.escape em _formatar_trecho; as unicas tags
    # criadas aqui sao <strong> e <img> com atributos tambem escapados.
    return Markup("".join(partes))  # nosec


def imagens_da_questao(questao: dict) -> list[str]:
    """Lista apenas imagens HTTPS oficiais de uma questao."""
    imagens = questao.get("imagens") or []
    if not isinstance(imagens, list):
        return []
    return [url for imagem in imagens if (url := url_imagem_segura(imagem))]


def formatar_data_hora(valor: object) -> str:
    """Formata uma data ISO para o padrao brasileiro, com fallback seguro."""
    if not valor:
        return "Data não informada"
    texto = str(valor)
    try:
        data = datetime.fromisoformat(texto)
    except ValueError:
        return sanitizar_para_terminal(texto)
    return data.strftime("%d/%m/%Y às %H:%M")


def formatar_duracao(segundos: object) -> str:
    """Formata segundos como ``mm:ss`` ou ``hh:mm:ss``."""
    try:
        total = max(0, int(float(str(segundos))))
    except (TypeError, ValueError):
        total = 0
    horas, resto = divmod(total, 3600)
    minutos, segundos_restantes = divmod(resto, 60)
    if horas:
        return f"{horas:02d}:{minutos:02d}:{segundos_restantes:02d}"
    return f"{minutos:02d}:{segundos_restantes:02d}"
