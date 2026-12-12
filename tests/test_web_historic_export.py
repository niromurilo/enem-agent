"""Testes para exportação e importação de histórico em JSON."""

from __future__ import annotations

import io
import json
from pathlib import Path

import pytest

from src.web import create_app
from src.web.historico import (
    gravar_registros,
    ler_registros,
    mesclar_registros,
    montar_exportacao,
    validar_registros,
)

REGISTRO = {
    "sessao_id": "s1",
    "id_questao": "q1",
    "data": "2026-12-01",
    "correto": True,
}


@pytest.fixture
def app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Cria app de teste com histórico em tmp_path e ENEM_DEMO=False."""
    monkeypatch.setattr(
        "src.web.historico.quiz_mod.HISTORICO_FILE",
        tmp_path / "historico.jsonl",
    )
    return create_app({"TESTING": True, "SECRET_KEY": "teste", "ENEM_DEMO": False})


@pytest.fixture
def client_app(app):
    """Cliente de teste Flask."""
    return app.test_client()


def _importar(client, conteudo: str | bytes, nome: str = "historico.json"):
    """Envia um arquivo para a rota de importação, seguindo o redirect."""
    if isinstance(conteudo, str):
        conteudo = conteudo.encode("utf-8")
    return client.post(
        "/historico/importar",
        data={"arquivo": (io.BytesIO(conteudo), nome)},
        content_type="multipart/form-data",
        follow_redirects=True,
    )


def test_montar_exportacao():
    """Montar exportação deve gerar dicionário com estrutura esperada."""
    registros = [
        REGISTRO,
        {**REGISTRO, "sessao_id": "s2", "id_questao": "q2", "correto": False},
    ]
    resultado = montar_exportacao(registros)
    assert resultado["formato"] == "enem-agent/historico"
    assert resultado["versao"] == 1
    assert "exportado_em" in resultado
    assert resultado["total"] == 2
    assert len(resultado["registros"]) == 2


def test_validar_registros_lista_pura():
    """Validar registros aceitando lista pura."""
    registros = [
        REGISTRO,
        {**REGISTRO, "sessao_id": "s2", "id_questao": "q2", "correto": False},
    ]
    validos, invalidos = validar_registros(registros)
    assert len(validos) == 2
    assert invalidos == 0


def test_validar_registros_dict_com_key_registros():
    """Validar registros aceitando dicionário com chave 'registros'."""
    validos, invalidos = validar_registros({"registros": [REGISTRO]})
    assert len(validos) == 1
    assert invalidos == 0


def test_validar_registros_rejeita_entrada_invalida():
    """Validar registros rejeitando entrada inválida com ValueError."""
    with pytest.raises(ValueError):
        validar_registros("string inválida")

    with pytest.raises(ValueError):
        validar_registros(123)


def test_validar_registros_limite_50000():
    """Validar registros limita a 50.000 (excedente é contado como ignorado)."""
    muitos = [
        {**REGISTRO, "sessao_id": f"s{i}", "id_questao": f"q{i}"}
        for i in range(60_000)
    ]
    validos, invalidos = validar_registros(muitos)
    assert len(validos) == 50_000
    assert invalidos == 10_000


def test_validar_registros_campos_obrigatorios():
    """Validar registros conta itens sem campos obrigatórios como ignorados."""
    validos, invalidos = validar_registros([{"outro": "dados"}])
    assert validos == []
    assert invalidos == 1


@pytest.mark.parametrize(
    "registro",
    [
        {**REGISTRO, "correto": "sim"},
        {**REGISTRO, "id_questao": 1},
        {**REGISTRO, "data": None},
        {**REGISTRO, "tempo_s": True},
        {**REGISTRO, "ano": "2017"},
    ],
)
def test_validar_registros_rejeita_tipos_invalidos(registro):
    """Validar registros descarta itens com tipos errados."""
    validos, invalidos = validar_registros([registro])
    assert validos == []
    assert invalidos == 1


def test_mesclar_registros():
    """Mesclar registros deve remover duplicados por (sessao_id, id_questao, data)."""
    existentes = [
        REGISTRO,
        {**REGISTRO, "correto": False},
    ]
    novos = [
        REGISTRO,
        {**REGISTRO, "sessao_id": "s2", "id_questao": "q2", "correto": False},
    ]
    mesclados, ignorados = mesclar_registros(existentes, novos)
    assert len(mesclados) == 2
    assert ignorados == 1


def test_gravar_registros_atomico(tmp_path: Path):
    """Gravar registros deve criar o arquivo e não deixar temporários."""
    caminho = tmp_path / "historico.jsonl"
    gravar_registros([REGISTRO], caminho=caminho)

    assert json.loads(caminho.read_text(encoding="utf-8").strip()) == REGISTRO
    assert [item.name for item in tmp_path.iterdir()] == ["historico.jsonl"]


def test_gravar_registros_cria_diretorio_pai(tmp_path: Path):
    """Gravar registros deve criar diretório pai se necessário."""
    caminho = tmp_path / "novo_dir" / "historico.jsonl"
    gravar_registros([REGISTRO], caminho=caminho)
    assert caminho.exists()


def test_ler_registros_vazio(tmp_path: Path):
    """Ler registros de arquivo inexistente deve retornar lista vazia."""
    assert ler_registros(caminho=tmp_path / "nao_existe.jsonl") == []


def test_ler_registros_com_conteudo(tmp_path: Path):
    """Ler registros deve devolver os dicionários na ordem do arquivo."""
    caminho = tmp_path / "historico.jsonl"
    caminho.write_text(
        json.dumps(REGISTRO, ensure_ascii=False)
        + "\n"
        + json.dumps(
            {**REGISTRO, "sessao_id": "s2", "id_questao": "q2", "correto": False},
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )

    resultado = ler_registros(caminho=caminho)
    assert [registro["sessao_id"] for registro in resultado] == ["s1", "s2"]


def test_importar_sem_arquivo(client_app):
    """Importar sem arquivo deve avisar e voltar para o histórico."""
    resposta = client_app.post(
        "/historico/importar",
        data={},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert resposta.status_code == 200
    assert "Selecione um arquivo JSON" in resposta.get_data(as_text=True)


def test_importar_arquivo_com_nome_invalido(client_app):
    """Importar com extensão diferente de .json deve ser recusado."""
    resposta = _importar(client_app, "{}", nome="texto.txt")
    assert resposta.status_code == 200
    assert "extensão .json" in resposta.get_data(as_text=True)


def test_importar_json_invalido(client_app):
    """Importar com JSON inválido deve avisar e não gravar nada."""
    resposta = _importar(client_app, "nao eh json válido")
    assert resposta.status_code == 200
    assert "não é um JSON válido" in resposta.get_data(as_text=True)
    assert ler_registros() == []


def test_importar_arquivo_sem_registros_validos(client_app):
    """Importar JSON sem nenhum registro válido deve avisar e não gravar."""
    resposta = _importar(client_app, json.dumps([{"outro": "dado"}]))
    assert "Nenhum registro válido" in resposta.get_data(as_text=True)
    assert ler_registros() == []


def test_importar_registro_valido(client_app):
    """Importar registro novo deve mesclar e gravar no histórico."""
    novo = {**REGISTRO, "sessao_id": "s2", "id_questao": "q2", "correto": False}

    resposta = _importar(client_app, json.dumps({"registros": [REGISTRO, novo]}))

    assert resposta.status_code == 200
    assert "Foram importados 2 registro(s)" in resposta.get_data(as_text=True)
    registros = ler_registros()
    assert [registro["id_questao"] for registro in registros] == ["q1", "q2"]


def test_importar_duplicado_nao_grava_de_novo(client_app):
    """Importar o mesmo registro duas vezes não deve duplicar o histórico."""
    assert "Foram importados 1 registro(s)" in _importar(
        client_app, json.dumps([REGISTRO])
    ).get_data(as_text=True)

    resposta = _importar(client_app, json.dumps([REGISTRO]))

    assert "Nenhum registro novo importado" in resposta.get_data(as_text=True)
    assert ler_registros() == [REGISTRO]


def test_importar_json_com_bom(client_app):
    """Importar arquivo com BOM UTF-8 deve funcionar."""
    resposta = _importar(client_app, "\ufeff" + json.dumps([REGISTRO]))
    assert "Foram importados 1 registro(s)" in resposta.get_data(as_text=True)
    assert ler_registros() == [REGISTRO]


def test_exportar_historico(client_app):
    """Exportar deve devolver JSON para download com o histórico atual."""
    gravar_registros([REGISTRO])

    resposta = client_app.get("/historico/exportar")

    assert resposta.status_code == 200
    assert "attachment" in resposta.headers["Content-Disposition"]
    dados = json.loads(resposta.get_data(as_text=True))
    assert dados["formato"] == "enem-agent/historico"
    assert dados["total"] == 1
