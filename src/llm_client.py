"""Cliente para modelos de linguagem: Groq (nuvem) com fallback Ollama (local).

O Groq usa a API compativel com OpenAI (POST /chat/completions) e responde
rapido sem depender da maquina do usuario. Quando a chave nao esta configurada
ou a chamada falha, o cliente cai automaticamente para o Ollama local
(POST /api/chat), preservando o uso offline.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
import uuid
from datetime import datetime
from typing import Any
from urllib.parse import urlparse

import requests
from dotenv import load_dotenv

from src.config import BASE_DIR, USER_DIR
from src.texto import normalizar_texto, redigir_segredos, sanitizar_para_terminal

load_dotenv(BASE_DIR / ".env")

GERACOES_DIR = USER_DIR
GERACOES_FILE = GERACOES_DIR / "geracoes.jsonl"
QUESTOES_GERADAS_FILE = GERACOES_DIR / "questoes_geradas.json"


def _validar_base_url(url: str) -> str:
    """Garante que a URL do provedor use HTTPS (exceto em localhost)."""
    partes = urlparse(url)
    if partes.scheme not in ("http", "https") or not partes.netloc:
        raise ValueError(
            "GROQ_BASE_URL invalida: informe uma URL completa "
            "(ex.: https://api.groq.com/openai/v1)"
        )
    if partes.scheme == "http" and partes.hostname not in (
        "localhost",
        "127.0.0.1",
        "::1",
    ):
        raise ValueError(
            "GROQ_BASE_URL deve usar https:// para proteger a chave da API "
            "(http:// so e permitido em localhost)"
        )
    return url


class LLMClient:
    """Gera questoes via Groq (nuvem) com fallback para o Ollama local."""

    PROVIDERS_VALIDOS = ("auto", "groq", "ollama")

    def __init__(self, modelo: str | None = None, provider: str | None = None) -> None:
        self.provider = (provider or os.getenv("LLM_PROVIDER") or "auto").strip().lower()
        if self.provider not in self.PROVIDERS_VALIDOS:
            raise ValueError(
                "LLM_PROVIDER invalido: use auto, groq ou ollama "
                f"(recebido: {self.provider!r})"
            )

        self.groq_api_key = os.getenv("GROQ_API_KEY", "").strip()
        self.groq_base_url = _validar_base_url(
            os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1").rstrip("/")
        )
        self.groq_model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")

        self.base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        self.ollama_model = os.getenv("LLM_MODEL", "qwen3:4b")
        self.temperature = float(os.getenv("LLM_TEMPERATURE", "0.2"))
        self.num_predict = int(os.getenv("LLM_NUM_PREDICT", "900"))
        self.think = os.getenv("LLM_THINK", "false").lower() == "true"
        self.stream = os.getenv("LLM_STREAM", "false").lower() == "true"
        self.keep_alive = os.getenv("LLM_KEEP_ALIVE", "30m")
        self.timeout = int(os.getenv("LLM_TIMEOUT", "120"))
        self.fallback_ollama = (
            os.getenv("LLM_FALLBACK_OLLAMA", "true").lower() == "true"
        )

        self.provider_efetivo = self._resolver_provider()
        padrao = (
            self.groq_model
            if self.provider_efetivo == "groq"
            else self.ollama_model
        )
        self.modelo = modelo or padrao

    def _resolver_provider(self) -> str:
        """Resolve 'auto' para groq quando ha chave; senao, cai para ollama."""
        if self.provider != "auto":
            return self.provider
        return "groq" if self.groq_api_key else "ollama"

    def _provedores_disponiveis(self) -> list[str]:
        """Ordem de tentativa: provedor efetivo e, se for o caso, o fallback."""
        provedores = [self.provider_efetivo]
        if (
            self.provider_efetivo == "groq"
            and self.fallback_ollama
            and "ollama" not in provedores
        ):
            provedores.append("ollama")
        return provedores

    def _modelo_para(self, provider: str) -> str:
        """Um modelo explicito vale para o provedor principal; fallback usa o seu."""
        if provider == self.provider_efetivo:
            return self.modelo
        return self.ollama_model

    def ask(
        self,
        prompt: str,
        system_prompt: str | None = None,
        temperature: float | None = None,
        num_predict: int | None = None,
    ) -> str:
        """Envia o prompt e retorna a resposta do modelo (com fallback)."""
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        ultima_erro = None
        for provider in self._provedores_disponiveis():
            try:
                return self._chamar_provider(
                    provider,
                    messages,
                    timeout=self.timeout,
                    temperature=temperature,
                    num_predict=num_predict,
                    schema=None,
                )
            except Exception as exc:
                ultima_erro = f"{provider}: {exc}"
        return f"[Erro ao consultar o modelo: {redigir_segredos(ultima_erro)}]"

    def _fazer_chamada(self, payload: dict[str, Any], timeout: int) -> dict[str, Any]:
        """Executa a requisicao HTTP para o Ollama e retorna os dados JSON."""
        resp = requests.post(f"{self.base_url}/api/chat", json=payload, timeout=timeout)
        resp.raise_for_status()
        return resp.json()

    def _chamar_ollama(
        self,
        messages: list[dict[str, str]],
        timeout: int,
        temperature: float | None,
        num_predict: int | None,
        schema: dict[str, Any] | None,
    ) -> str:
        """Chama o Ollama e devolve o conteudo da mensagem."""
        payload: dict[str, Any] = {
            "model": self._modelo_para("ollama"),
            "messages": messages,
            "stream": self.stream,
            "think": self.think,
            "keep_alive": self.keep_alive,
            "options": {
                "temperature": (
                    temperature if temperature is not None else self.temperature
                ),
                "num_predict": (
                    num_predict if num_predict is not None else self.num_predict
                ),
            },
        }
        if schema is not None:
            payload["format"] = schema
        data = self._fazer_chamada(payload, timeout)
        return data.get("message", {}).get("content", "") or ""

    def _chamar_groq(
        self,
        messages: list[dict[str, str]],
        timeout: int,
        temperature: float | None,
        num_predict: int | None,
        schema: dict[str, Any] | None,
    ) -> str:
        """Chama a API compativel com OpenAI do Groq e devolve o conteudo."""
        if not self.groq_api_key:
            raise RuntimeError(
                "GROQ_API_KEY ausente; configure o .env ou use LLM_PROVIDER=ollama"
            )

        payload: dict[str, Any] = {
            "model": self._modelo_para("groq"),
            "messages": messages,
            "temperature": (
                temperature if temperature is not None else self.temperature
            ),
            "max_tokens": (
                num_predict if num_predict is not None else self.num_predict
            ),
            "stream": False,
        }
        if schema is not None:
            payload["response_format"] = {"type": "json_object"}

        resp = requests.post(
            f"{self.groq_base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {self.groq_api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=timeout,
        )
        if resp.status_code >= 400:
            raise RuntimeError(
                f"Groq HTTP {resp.status_code}: "
                f"{redigir_segredos(resp.text[:300])}"
            )
        data = resp.json()
        return data["choices"][0]["message"]["content"] or ""

    def _chamar_provider(
        self,
        provider: str,
        messages: list[dict[str, str]],
        timeout: int,
        temperature: float | None = None,
        num_predict: int | None = None,
        schema: dict[str, Any] | None = None,
    ) -> str:
        """Despacha a chamada para o provedor escolhido."""
        if provider == "groq":
            return self._chamar_groq(
                messages, timeout, temperature, num_predict, schema
            )
        return self._chamar_ollama(
            messages, timeout, temperature, num_predict, schema
        )

    def gerar_questao(
        self,
        texto_entrada: str,
        area: str,
        assunto: str,
        tentativa_maxima: int = 2,
        timeout: int | None = None,
    ) -> dict[str, Any]:
        """Gera uma questao a partir de um texto de entrada.

        Usa JSON schema no Ollama e response_format json_object no Groq para
        forcar saida estruturada.
        """
        timeout = timeout if timeout is not None else self.timeout
        schema = {
            "type": "object",
            "properties": {
                "area": {"type": "string"},
                "assunto": {"type": "string"},
                "comando_questao": {"type": "string"},
                "enunciado": {"type": "string"},
                "alternativa_a": {"type": "string"},
                "alternativa_b": {"type": "string"},
                "alternativa_c": {"type": "string"},
                "alternativa_d": {"type": "string"},
                "alternativa_e": {"type": "string"},
                "gabarito": {"type": "string"},
                "explicacao": {"type": "string"},
            },
            "required": [
                "area",
                "assunto",
                "comando_questao",
                "enunciado",
                "alternativa_a",
                "alternativa_b",
                "alternativa_c",
                "alternativa_d",
                "alternativa_e",
                "gabarito",
                "explicacao",
            ],
        }

        sistema = (
            "Voce e um especialista em questoes do ENEM. Gere UMA questao de "
            "multipla escolha com 5 alternativas (A-E) com base no texto "
            "fornecido. Responda APENAS com um objeto JSON valido, sem texto "
            "adicional, sem marcadores de codigo, sem tags think. Os campos "
            "obrigatorios sao: area, assunto, comando_questao, enunciado, "
            "alternativa_a, alternativa_b, alternativa_c, alternativa_d, "
            "alternativa_e, gabarito, explicacao. "
            "Nao inclua imagens ou figuras."
        )

        usuario = (
            "Area: " + area + "\n"
            "Assunto: " + assunto + "\n"
            "Texto base: " + texto_entrada + "\n"
        )

        inicio_total = time.time()
        erros: list[str] = []
        tentativas_feitas = 0

        for provider in self._provedores_disponiveis():
            modelo = self._modelo_para(provider)
            for tentativa in range(1, tentativa_maxima + 1):
                tentativas_feitas += 1
                try:
                    texto_bruto = self._chamar_provider(
                        provider,
                        [
                            {"role": "system", "content": sistema},
                            {"role": "user", "content": usuario},
                        ],
                        timeout=timeout,
                        schema=schema,
                    )
                    texto_limpo = self._limpar_resposta(texto_bruto)
                    questao = self._validar_e_montar(texto_limpo, area, assunto)
                    if questao is not None:
                        tempo_total = round(time.time() - inicio_total, 2)
                        return {
                            "questao": questao,
                            "tentativa": tentativa,
                            "tentativas_total": tentativas_feitas,
                            "tempo_total_s": tempo_total,
                            "erro": None,
                            "modelo": modelo,
                            "provider": provider,
                        }
                    erros.append(
                        f"{provider}: validacao falhou "
                        "(campos obrigatorios ausentes ou invalidos)"
                    )
                except Exception as exc:
                    erros.append(f"{provider}: {exc}")
                    # Falha de conexao/API: nao adianta repetir o mesmo provedor.
                    break

        tempo_total = round(time.time() - inicio_total, 2)
        return {
            "questao": None,
            "tentativa": None,
            "tentativas_total": tentativas_feitas,
            "tempo_total_s": tempo_total,
            "erro": redigir_segredos(" | ".join(erros)) if erros else None,
            "modelo": self.modelo,
            "provider": self.provider_efetivo,
        }

    def _limpar_resposta(self, texto: str) -> str:
        """Remove blocos think e marcadores de codigo da resposta do modelo.

        Extrai o JSON entre o primeiro { e o ultimo }, ignorando qualquer
        texto antes ou depois (incluindo tags think e blocos de codigo).
        """
        # Primeiro, extrair conteúdo dentro de blocos ```json ... ```
        match_json_bloco = re.search(r"```json\s*(.*?)\s*```", texto, flags=re.DOTALL)
        if match_json_bloco:
            texto = match_json_bloco.group(1)

        # Remover blocos think
        texto = re.sub(r"<think>.*?</think>", "", texto, flags=re.DOTALL | re.IGNORECASE)
        texto = re.sub(r"```.*?```", "", texto, flags=re.DOTALL)
        texto = re.sub(r"```json\s*", "", texto)
        texto = re.sub(r"```", "", texto)
        texto = texto.strip()
        inicio = texto.find("{")
        fim = texto.rfind("}")
        if inicio != -1 and fim != -1 and fim > inicio:
            texto = texto[inicio : fim + 1]
        return texto

    def _validar_e_montar(
        self, texto_json: str, _area: str, assunto: str
    ) -> dict[str, Any] | None:
        """Valida o JSON gerado e monta o dicionario da questao.

        Retorna None se a validacao falhar.
        """
        try:
            dados = json.loads(texto_json)
        except json.JSONDecodeError:
            return None

        campos_obrigatorios = [
            "area",
            "assunto",
            "comando_questao",
            "enunciado",
            "alternativa_a",
            "alternativa_b",
            "alternativa_c",
            "alternativa_d",
            "alternativa_e",
            "gabarito",
            "explicacao",
        ]
        for campo in campos_obrigatorios:
            if campo not in dados or not str(dados[campo]).strip():
                return None

        gabarito = str(dados["gabarito"]).strip().upper()
        if gabarito not in ("A", "B", "C", "D", "E"):
            return None

        dificuldade = normalizar_texto(str(dados.get("dificuldade", "")))
        if dificuldade not in ("facil", "medio", "dificil"):
            dificuldade = "nao_classificado"

        mapa_areas = {
            "matematica": "Matematica",
            "linguagens": "Linguagens",
            "natureza": "Natureza",
            "humanas": "Humanas",
        }
        area_normalizada = normalizar_texto(str(dados["area"]))
        area = mapa_areas.get(area_normalizada)
        if area is None:
            return None

        questao = {
            "id_questao": "gerada-" + uuid.uuid4().hex[:12],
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
            "assunto": str(dados["assunto"]).strip() or assunto.strip(),
            "dificuldade": dificuldade,
            "comando_questao": str(dados["comando_questao"]).strip(),
            "habilidade": None,
            "nivel": "nao_classificado",
            "parametro_b": None,
            "fonte": "gerada",
            "enunciado": str(dados["enunciado"]).strip(),
            "alternativa_a": str(dados["alternativa_a"]).strip(),
            "alternativa_b": str(dados["alternativa_b"]).strip(),
            "alternativa_c": str(dados["alternativa_c"]).strip(),
            "alternativa_d": str(dados["alternativa_d"]).strip(),
            "alternativa_e": str(dados["alternativa_e"]).strip(),
            "gabarito": gabarito,
            "explicacao": str(dados["explicacao"]).strip(),
            "tem_imagem": False,
            "imagens": [],
            "origem": "gerada",
            "verificada": "nao",
        }
        return questao

    def salvar_historico(self, resultado: dict[str, Any]) -> None:
        """Registra a geracao em data/user/geracoes.jsonl."""
        GERACOES_DIR.mkdir(parents=True, exist_ok=True)
        registro = {
            "data": datetime.now().isoformat(),
            "modelo": resultado.get("modelo"),
            "provider": resultado.get("provider"),
            "tentativa": resultado.get("tentativa"),
            "tentativas_total": resultado.get("tentativas_total"),
            "tempo_total_s": resultado.get("tempo_total_s"),
            "sucesso": resultado.get("questao") is not None,
            "erro": resultado.get("erro"),
        }
        with open(GERACOES_FILE, "a", encoding="utf-8") as arquivo:
            arquivo.write(json.dumps(registro, ensure_ascii=False) + "\n")


def listar_questoes_geradas() -> list[dict[str, Any]]:
    """Retorna as questoes geradas localmente, ou uma lista vazia se nao houver."""
    if not QUESTOES_GERADAS_FILE.exists():
        return []
    with open(QUESTOES_GERADAS_FILE, encoding="utf-8") as arquivo:
        questoes = json.load(arquivo)
    if not isinstance(questoes, list):
        raise ValueError("questoes_geradas.json deve conter uma lista de questoes")
    return questoes


def salvar_questao_gerada(questao: dict[str, Any]) -> None:
    """Persiste uma questao pendente de revisao no banco local do usuario."""
    questoes = listar_questoes_geradas()
    questoes.append(questao)
    GERACOES_DIR.mkdir(parents=True, exist_ok=True)
    arquivo_temporario = QUESTOES_GERADAS_FILE.with_suffix(".tmp")
    with open(arquivo_temporario, "w", encoding="utf-8") as arquivo:
        json.dump(questoes, arquivo, ensure_ascii=False, indent=2)
    arquivo_temporario.replace(QUESTOES_GERADAS_FILE)


def verificar_questao_gerada(id_questao: str) -> dict[str, Any] | None:
    """Marca uma questao gerada como revisada e pronta para o simulado."""
    questoes = listar_questoes_geradas()
    questao_encontrada = next(
        (questao for questao in questoes if questao.get("id_questao") == id_questao),
        None,
    )
    if questao_encontrada is None:
        return None

    questao_encontrada["verificada"] = "sim"
    arquivo_temporario = QUESTOES_GERADAS_FILE.with_suffix(".tmp")
    with open(arquivo_temporario, "w", encoding="utf-8") as arquivo:
        json.dump(questoes, arquivo, ensure_ascii=False, indent=2)
    arquivo_temporario.replace(QUESTOES_GERADAS_FILE)
    return questao_encontrada


def gerar_questao_de_arquivo(
    caminho_arquivo: str,
    area: str,
    assunto: str,
    modelo: str | None = None,
) -> dict[str, Any]:
    """Le um arquivo de texto e gera uma questao a partir do seu conteúdo."""
    with open(caminho_arquivo, encoding="utf-8") as f:
        texto = f.read()
    gerador = LLMClient(modelo=modelo)
    resultado = gerador.gerar_questao(texto, area, assunto)
    gerador.salvar_historico(resultado)
    return resultado


def gerar_questao_de_texto(
    texto: str,
    area: str,
    assunto: str,
    modelo: str | None = None,
) -> dict[str, Any]:
    """Gera uma questao a partir de um texto fornecido diretamente."""
    gerador = LLMClient(modelo=modelo)
    resultado = gerador.gerar_questao(texto, area, assunto)
    gerador.salvar_historico(resultado)
    return resultado


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Gerador de questoes ENEM")
    parser.add_argument("--texto", type=str, help="Texto para gerar questao")
    parser.add_argument("--arquivo", type=str, help="Arquivo com o texto")
    parser.add_argument("--area", type=str, required=True, help="Area do conhecimento")
    parser.add_argument("--assunto", type=str, required=True, help="Assunto da questao")
    parser.add_argument("--modelo", type=str, help="Nome do modelo Ollama")
    args = parser.parse_args()

    if args.arquivo:
        resultado = gerar_questao_de_arquivo(
            args.arquivo, args.area, args.assunto, args.modelo
        )
    elif args.texto:
        resultado = gerar_questao_de_texto(
            args.texto, args.area, args.assunto, args.modelo
        )
    else:
        print("Erro: informe --texto ou --arquivo")
        sys.exit(1)

    if resultado["questao"]:
        print("Questao gerada com sucesso!")
        print(json.dumps(resultado["questao"], ensure_ascii=False, indent=2))
    else:
        print(
            "Erro ao gerar questao: "
            + sanitizar_para_terminal(resultado["erro"])
        )
        sys.exit(1)
