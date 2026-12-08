"""Testes para o gerador de questoes (Etapa 4)."""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest

from src.llm_client import LLMClient

QUESTAO_VALIDA = {
    "id_questao": "gerada-abc123",
    "ano": 2027,
    "caderno": None,
    "numero": None,
    "area": "Matematica",
    "area_inep": "MT",
    "assunto": "Geometria",
    "dificuldade": "medio",
    "comando_questao": "Qual e o valor de x?",
    "habilidade": None,
    "nivel": None,
    "parametro_b": None,
    "fonte": "gerada",
    "enunciado": "Se x + 2 = 5, qual e x?",
    "alternativa_a": "3",
    "alternativa_b": "2",
    "alternativa_c": "4",
    "alternativa_d": "1",
    "alternativa_e": "0",
    "gabarito": "A",
    "explicacao": "x = 5 - 2 = 3",
    "tem_imagem": False,
    "imagens": [],
    "origem": "gerada",
    "verificada": "nao",
}

JSON_VALIDO = json.dumps(QUESTAO_VALIDA)

JSON_INVALIDO = "{nao e json valido}"

# Resposta com bloco think contendo chaves (deve ser limpo antes de extrair JSON)
TEXTO_COM_THINK_CHAVES = """<think>
Vou analisar o texto e gerar uma questao sobre geometria.
Preciso criar um JSON com campos: area, assunto, dificuldade, etc.
Vou usar o gabarito C porque a resposta correta eh 5.
</think>
{
  "area": "Matematica",
  "assunto": "Geometria",
  "dificuldade": "medio",
  "comando_questao": "Qual e o valor de x?",
  "enunciado": "Se x + 2 = 5, qual e x?",
  "alternativa_a": "3",
  "alternativa_b": "2",
  "alternativa_c": "4",
  "alternativa_d": "1",
  "alternativa_e": "0",
  "gabarito": "A",
  "explicacao": "x = 5 - 2 = 3"
}"""

# JSON dentro de bloco de codigo (markdown)
TEXTO_JSON_BLOCO_CODIGO = """Aqui está a questão gerada:

```json
{
  "area": "Matematica",
  "assunto": "Geometria",
  "dificuldade": "medio",
  "comando_questao": "Qual e o valor de x?",
  "enunciado": "Se x + 2 = 5, qual e x?",
  "alternativa_a": "3",
  "alternativa_b": "2",
  "alternativa_c": "4",
  "alternativa_d": "1",
  "alternativa_e": "0",
  "gabarito": "A",
  "explicacao": "x = 5 - 2 = 3"
}
```"""

# Texto antes e depois do JSON
TEXTO_COM_PREFIXO_SUFIXO = """Claro! Segue a questao gerada com base no texto fornecido.

{
  "area": "Natureza",
  "assunto": "Fotossíntese",
  "dificuldade": "facil",
  "comando_questao": "O que eh a fotossíntese?",
  "enunciado": "Qual processo as plantas usam para converter luz solar em energia?",
  "alternativa_a": "Respiração",
  "alternativa_b": "Fotossíntese",
  "alternativa_c": "Digestão",
  "alternativa_d": "Evaporação",
  "alternativa_e": "Transpiração",
  "gabarito": "B",
  "explicacao": "A fotossíntese converte luz solar em energia química."
}

Espero que ajude nos estudos!"""


class FakeResponse:
    """Simula o retorno de resp.json() do endpoint /api/chat do Ollama."""

    def __init__(self, content: str):
        self.content = content

    def json(self):
        return {"message": {"content": self.content}}


class TestGeradorQuestao:
    """Testes para LLMClient.gerar_questao com fixtures simuladas."""

    def test_geracao_valida_primeira_tentativa(self):
        """JSON válido na primeira tentativa deve ser aceito."""
        gerador = LLMClient(modelo="qwen3:4b", provider="ollama")
        fake_json = {"message": {"content": JSON_VALIDO}}
        with patch.object(gerador.__class__, "_fazer_chamada", return_value=fake_json):
            resultado = gerador.gerar_questao("texto de entrada", "Matematica", "Geometria", tentativa_maxima=1)

        assert resultado["questao"] is not None
        assert resultado["tentativa"] == 1
        assert resultado["tentativas_total"] == 1
        assert resultado["erro"] is None
        assert resultado["questao"]["area"] == "Matematica"
        assert resultado["questao"]["gabarito"] == "A"
        assert resultado["questao"]["dificuldade"] == "medio"

    def test_geracao_invalida_primeira_valida_segunda(self):
        """JSON inválido na primeira, válido na segunda deve ser aceito."""
        gerador = LLMClient(modelo="qwen3:4b", provider="ollama")
        fake_invalido = {"message": {"content": JSON_INVALIDO}}
        fake_valido = {"message": {"content": JSON_VALIDO}}
        with patch.object(gerador.__class__, "_fazer_chamada", side_effect=[fake_invalido, fake_valido]):
            resultado = gerador.gerar_questao("texto de entrada", "Matematica", "Geometria")

        assert resultado["questao"] is not None
        assert resultado["tentativa"] == 2
        assert resultado["tentativas_total"] == 2
        assert resultado["erro"] is None

    def test_geracao_invalida_duas_tentativas(self):
        """JSON inválido nas duas tentativas deve retornar erro."""
        gerador = LLMClient(modelo="qwen3:4b", provider="ollama")
        fake_invalido = {"message": {"content": JSON_INVALIDO}}
        with patch.object(gerador.__class__, "_fazer_chamada", return_value=fake_invalido):
            resultado = gerador.gerar_questao("texto de entrada", "Matematica", "Geometria", tentativa_maxima=2)

        assert resultado["questao"] is None
        assert resultado["tentativas_total"] == 2
        assert resultado["erro"] is not None

    def test_saida_com_think_contendo_chaves(self):
        """Resposta com bloco think contendo chaves deve ser limpa e o JSON extraido."""
        gerador = LLMClient(modelo="qwen3:4b", provider="ollama")
        fake_json = {"message": {"content": TEXTO_COM_THINK_CHAVES}}
        with patch.object(gerador.__class__, "_fazer_chamada", return_value=fake_json):
            resultado = gerador.gerar_questao("texto de entrada", "Matematica", "Geometria", tentativa_maxima=1)

        assert resultado["questao"] is not None
        assert resultado["questao"]["area"] == "Matematica"
        assert resultado["questao"]["gabarito"] == "A"

    def test_json_dentro_de_bloco_de_codigo(self):
        """JSON dentro de bloco ```json ... ``` deve ser extraído corretamente."""
        gerador = LLMClient(modelo="qwen3:4b", provider="ollama")
        fake_json = {"message": {"content": TEXTO_JSON_BLOCO_CODIGO}}
        with patch.object(gerador.__class__, "_fazer_chamada", return_value=fake_json):
            resultado = gerador.gerar_questao("texto de entrada", "Matematica", "Geometria", tentativa_maxima=1)

        assert resultado["questao"] is not None
        assert resultado["questao"]["area"] == "Matematica"
        assert resultado["questao"]["gabarito"] == "A"

    def test_json_invalido_nao_parseavel(self):
        """Texto que nao contem JSON válido deve retornar erro."""
        gerador = LLMClient(modelo="qwen3:4b", provider="ollama")
        texto_sem_json = "Este texto nao contem nenhum JSON valido, apenas palavras soltas."
        fake_json = {"message": {"content": texto_sem_json}}
        with patch.object(gerador.__class__, "_fazer_chamada", return_value=fake_json):
            resultado = gerador.gerar_questao("texto de entrada", "Matematica", "Geometria", tentativa_maxima=1)

        assert resultado["questao"] is None
        assert resultado["erro"] is not None

    def test_timeout_tratado(self):
        """Erro de timeout deve ser capturado e retornado como erro."""
        gerador = LLMClient(modelo="qwen3:4b", provider="ollama")
        with patch.object(gerador.__class__, "_fazer_chamada", side_effect=TimeoutError("timeout")):
            resultado = gerador.gerar_questao("texto de entrada", "Matematica", "Geometria", tentativa_maxima=1)

        assert resultado["questao"] is None
        assert resultado["erro"] is not None
        assert "timeout" in resultado["erro"].lower()

    def test_texto_com_prefixo_e_sufixo(self):
        """JSON com texto antes e depois deve ser extraído entre { e }."""
        gerador = LLMClient(modelo="qwen3:4b", provider="ollama")
        fake_json = {"message": {"content": TEXTO_COM_PREFIXO_SUFIXO}}
        with patch.object(gerador.__class__, "_fazer_chamada", return_value=fake_json):
            resultado = gerador.gerar_questao("texto de entrada", "Natureza", "Fotossíntese", tentativa_maxima=1)

        assert resultado["questao"] is not None
        assert resultado["questao"]["area"] == "Natureza"
        assert resultado["questao"]["gabarito"] == "B"

    def test_limpar_resposta_remove_bloco_think(self):
        """_limpar_resposta deve remover blocos <think>...</think>."""
        gerador = LLMClient(modelo="qwen3:4b", provider="ollama")
        texto = "<think> raciocínio aqui </think> {\"area\": \"Matematica\"}"
        limpo = gerador._limpar_resposta(texto)
        assert "<think>" not in limpo
        assert "</think>" not in limpo
        assert '"area": "Matematica"' in limpo

    def test_limpar_resposta_remove_think_com_chaves_antes_json(self):
        """_limpar_resposta deve remover o bloco think antes do JSON valido."""
        gerador = LLMClient(modelo="qwen3:4b", provider="ollama")
        texto = (
            "Preciso gerar uma questão sobre geometria. "
            "Vou criar o gabarito C porque a resposta é 5. "
            "{\n  \"area\": \"Matematica\",\n  \"gabarito\": \"C\"\n}"
            "Aqui está o JSON final: "
            '{"area": "Matematica", "assunto": "Geometria", "dificuldade": "medio", '
            '"comando_questao": "Qual é o valor?", "enunciado": "Quanto é 2+2?", '
            '"alternativa_a": "3", "alternativa_b": "4", "alternativa_c": "5", '
            '"alternativa_d": "6", "alternativa_e": "7", "gabarito": "C", '
            '"explicacao": "2+2 = 4, mas o gabarito é C por teste"}'
        )
        limpo = gerador._limpar_resposta(texto)
        assert '"area": "Matematica"' in limpo
        assert '"gabarito": "C"' in limpo
        assert "Preciso gerar" not in limpo

    def test_validacao_aceita_area_com_acento(self):
        """Modelos costumam escrever 'Matemática'; a area deve ser normalizada."""
        gerador = LLMClient(modelo="teste", provider="ollama")
        dados = dict(QUESTAO_VALIDA)
        dados["area"] = "Matemática"
        questao = gerador._validar_e_montar(
            json.dumps(dados), "Matematica", "Geometria"
        )

        assert questao is not None
        assert questao["area"] == "Matematica"
        assert questao["area_inep"] == "MT"

    def test_validacao_rejeita_gabarito_invalido(self):
        """JSON com gabarito fora de A-E deve ser rejeitado."""
        gerador = LLMClient(modelo="qwen3:4b", provider="ollama")
        dados = dict(QUESTAO_VALIDA)
        dados["gabarito"] = "Z"
        resultado = gerador._validar_e_montar(json.dumps(dados), "Matematica", "Geometria")
        assert resultado is None

    def test_validacao_rejeita_area_invalida(self):
        """JSON com área inválida deve ser rejeitado."""
        gerador = LLMClient(modelo="qwen3:4b", provider="ollama")
        dados = dict(QUESTAO_VALIDA)
        dados["area"] = "Fisica"
        resultado = gerador._validar_e_montar(json.dumps(dados), "Matematica", "Geometria")
        assert resultado is None

    def test_validacao_rejeita_campo_nulo_ou_nao_texto(self):
        """null, numero ou lista nao podem virar texto 'None' e passar."""
        gerador = LLMClient(modelo="teste", provider="ollama")

        for campo, valor in (
            ("enunciado", None),
            ("alternativa_a", 42),
            ("explicacao", ["texto"]),
        ):
            dados = dict(QUESTAO_VALIDA)
            dados[campo] = valor
            resultado = gerador._validar_e_montar(
                json.dumps(dados), "Matematica", "Geometria"
            )
            assert resultado is None, campo

    def test_validacao_rejeita_json_que_nao_e_objeto(self):
        """Uma lista JSON nao pode ser aceita como questao."""
        gerador = LLMClient(modelo="teste", provider="ollama")

        assert gerador._validar_e_montar("[]", "Matematica", "Geometria") is None

    def test_salvar_historico_cria_arquivo(self, tmp_path):
        """Deve criar o arquivo geracoes.jsonl ao salvar."""
        import src.llm_client as lc

        gerador = LLMClient(modelo="teste", provider="ollama")
        gerador.GERACOES_DIR = tmp_path / "data" / "user"
        gerador.GERACOES_FILE = gerador.GERACOES_DIR / "geracoes.jsonl"
        with patch.object(lc, "GERACOES_DIR", gerador.GERACOES_DIR), patch.object(
            lc, "GERACOES_FILE", gerador.GERACOES_FILE
        ):
            resultado = {
                "questao": QUESTAO_VALIDA,
                "tentativa": 1,
                "tentativas_total": 1,
                "tempo_total_s": 1.5,
                "erro": None,
                "modelo": "teste",
            }
            gerador.salvar_historico(resultado)

        assert gerador.GERACOES_FILE.exists()
        with open(gerador.GERACOES_FILE, encoding="utf-8") as f:
            linha = f.readline()
            dados = json.loads(linha)
        assert dados["sucesso"] is True
        assert dados["modelo"] == "teste"

    def test_verificar_questao_libera_questao_salva(self, tmp_path, monkeypatch):
        """Uma questao so pode ser liberada apos ser marcada como verificada."""
        import src.llm_client as lc

        diretorio_usuario = tmp_path / "data" / "user"
        monkeypatch.setattr(lc, "GERACOES_DIR", diretorio_usuario)
        monkeypatch.setattr(
            lc, "QUESTOES_GERADAS_FILE", diretorio_usuario / "questoes_geradas.json"
        )

        lc.salvar_questao_gerada(dict(QUESTAO_VALIDA))
        pendente = lc.listar_questoes_geradas()
        assert pendente[0]["verificada"] == "nao"

        questao = lc.verificar_questao_gerada("gerada-abc123")
        assert questao is not None
        assert questao["verificada"] == "sim"
        assert lc.listar_questoes_geradas()[0]["verificada"] == "sim"


class TestProviderGroq:
    """Testes do provedor Groq e do fallback para o Ollama."""

    def test_auto_usa_groq_quando_ha_chave(self, monkeypatch):
        monkeypatch.setenv("GROQ_API_KEY", "chave-de-teste")
        monkeypatch.setenv("LLM_PROVIDER", "auto")
        monkeypatch.setenv("GROQ_MODEL", "llama-3.3-70b-versatile")
        gerador = LLMClient()
        assert gerador.provider_efetivo == "groq"
        assert gerador.modelo == "llama-3.3-70b-versatile"

    def test_sem_chave_usa_ollama(self, monkeypatch):
        monkeypatch.delenv("GROQ_API_KEY", raising=False)
        monkeypatch.setenv("LLM_PROVIDER", "auto")
        gerador = LLMClient()
        assert gerador.provider_efetivo == "ollama"

    def test_chamada_groq_usa_api_openai_com_json_object(self, monkeypatch):
        monkeypatch.setenv("GROQ_API_KEY", "chave-de-teste")
        gerador = LLMClient(provider="groq")
        fake_resposta = MagicMock(status_code=200)
        fake_resposta.json.return_value = {
            "choices": [{"message": {"content": JSON_VALIDO}}]
        }
        with patch("src.llm_client.requests.post", return_value=fake_resposta) as post:
            resultado = gerador.gerar_questao(
                "texto de entrada", "Matematica", "Geometria", tentativa_maxima=1
            )

        assert resultado["questao"] is not None
        assert resultado["provider"] == "groq"
        chamada = post.call_args
        assert chamada.args[0].endswith("/chat/completions")
        assert chamada.kwargs["headers"]["Authorization"] == "Bearer chave-de-teste"
        assert chamada.kwargs["json"]["response_format"] == {"type": "json_object"}

    def test_fallback_para_ollama_quando_groq_falha(self, monkeypatch):
        monkeypatch.setenv("GROQ_API_KEY", "chave-de-teste")
        gerador = LLMClient(provider="groq")
        with patch.object(
            gerador, "_chamar_groq", side_effect=RuntimeError("sem rede")
        ), patch.object(gerador, "_chamar_ollama", return_value=JSON_VALIDO):
            resultado = gerador.gerar_questao(
                "texto de entrada", "Matematica", "Geometria"
            )

        assert resultado["questao"] is not None
        assert resultado["provider"] == "ollama"
        assert resultado["modelo"] == gerador.ollama_model

    def test_dificuldade_ausente_vira_nao_classificado(self):
        gerador = LLMClient(modelo="teste", provider="ollama")
        dados = json.loads(JSON_VALIDO)
        dados.pop("dificuldade")
        questao = gerador._validar_e_montar(
            json.dumps(dados), "Matematica", "Geometria"
        )

        assert questao is not None
        assert questao["dificuldade"] == "nao_classificado"
        assert questao["nivel"] == "nao_classificado"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
