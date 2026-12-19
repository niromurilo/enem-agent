"""Testes da formatacao segura da interface web."""

from __future__ import annotations

import pytest

from src.web.formatacao import (
    formatar_data_hora,
    formatar_duracao,
    imagens_da_questao,
    renderizar_texto,
    url_imagem_segura,
)


@pytest.mark.parametrize(
    ("entrada", "esperado"),
    [
        (None, None),
        ("", None),
        ("https://enem.dev/imagem.png", "https://enem.dev/imagem.png"),
        (" https://enem.dev/imagem.png ", "https://enem.dev/imagem.png"),
        ("https://sub.enem.dev/imagem.png", "https://sub.enem.dev/imagem.png"),
        ("https://ENEM.DEV/imagem.png", "https://ENEM.DEV/imagem.png"),
        ("http://enem.dev/imagem.png", None),
        ("ftp://enem.dev/imagem.png", None),
        ("https://evil.com/imagem.png", None),
        ("https://enem.dev.evil.com/imagem.png", None),
        ("https://user:senha@enem.dev/imagem.png", None),
        ("http://[::1", None),
        (123, None),
    ],
)
def test_url_imagem_segura(entrada, esperado):
    assert url_imagem_segura(entrada) == esperado


def test_renderizar_texto_escapa_html():
    assert str(renderizar_texto("<script>alert(1)</script>")) == (
        "&lt;script&gt;alert(1)&lt;/script&gt;"
    )


def test_renderizar_texto_aplica_negrito():
    assert str(renderizar_texto("**forte**")) == "<strong>forte</strong>"


def test_renderizar_texto_preserva_marcador_de_imagem():
    assert str(renderizar_texto("![Figura](https://enem.dev/a.png)")) == (
        "[IMAGEN:https://enem.dev/a.png|Figura]"
    )


def test_renderizar_texto_usa_alt_padrao_para_imagem_sem_texto():
    assert str(renderizar_texto("![](https://enem.dev/a.png)")) == (
        "[IMAGEN:https://enem.dev/a.png|Figura da questão]"
    )


def test_renderizar_texto_escapa_url_de_imagem():
    entrada = "![x](https://a.b/<svg/onload=x>)"
    assert str(renderizar_texto(entrada)) == (
        "[IMAGEN:https://a.b/&lt;svg/onload=x&gt;|x]"
    )


def test_renderizar_texto_nao_deixa_tag_html_na_url_de_imagem():
    saida = str(renderizar_texto("![x](https://a.b/<svg/onload=alert(1)>)"))
    assert "<svg" not in saida
    assert "&lt;svg/onload=alert(1" in saida


def test_renderizar_texto_nao_converte_imagem_sem_https():
    entrada = "![x](http://enem.dev/a.png)"
    assert str(renderizar_texto(entrada)) == entrada


def test_renderizar_texto_aceita_none():
    assert str(renderizar_texto(None)) == ""


def test_imagens_da_questao_sem_campo_ou_tipo_invalido():
    assert imagens_da_questao({}) == []
    assert imagens_da_questao({"imagens": "https://enem.dev/a.png"}) == []


def test_imagens_da_questao_filtra_urls_invalidas():
    questao = {
        "imagens": [
            "https://enem.dev/a.png",
            "http://enem.dev/b.png",
            "https://evil.com/c.png",
            None,
            "https://sub.enem.dev/d.png",
        ]
    }
    assert imagens_da_questao(questao) == [
        "https://enem.dev/a.png",
        "https://sub.enem.dev/d.png",
    ]


@pytest.mark.parametrize(
    ("entrada", "esperado"),
    [
        (None, "Data nao informada"),
        ("", "Data nao informada"),
        ("2026-12-10T14:30:00", "10/12/2026 às 14:30"),
        ("2026-12-10", "10/12/2026 às 00:00"),
        ("2026-12-10T14:30:00+00:00", "10/12/2026 às 14:30"),
        ("ontem", "ontem"),
    ],
)
def test_formatar_data_hora(entrada, esperado):
    assert formatar_data_hora(entrada) == esperado


@pytest.mark.parametrize(
    ("entrada", "esperado"),
    [
        (None, "00:00"),
        ("", "00:00"),
        ("abc", "00:00"),
        ("-5", "00:00"),
        (0, "00:00"),
        (5, "00:05"),
        (65, "01:05"),
        (3600, "01:00:00"),
        (3661, "01:01:01"),
        ("5.9", "00:05"),
        ("inf", "00:00"),
        ("nan", "00:00"),
    ],
)
def test_formatar_duracao(entrada, esperado):
    assert formatar_duracao(entrada) == esperado
