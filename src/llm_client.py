"""Cliente para modelos de linguagem com fallback automático entre provedores.

Ordem de tentativas:
1. Groq (nuvem) - openai/gpt-oss-120b
2. OpenRouter (nuvem) - nvidia/nemotron-3-ultra-550b-a55b:free
3. Ollama (local) - modelo definido em LLM_MODEL (padrao: qwen3:8b)

Quando um provedor falha (erro de conexão, rate limit, chave inválida),
o cliente tenta automaticamente o próximo na lista.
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
            "URL do provedor invalida: informe uma URL completa "
            "(ex.: https://api.groq.com/openai/v1)"
        )
    if partes.scheme == "http" and partes.hostname not in (
        "localhost",
        "127.0.0.1",
        "::1",
    ):
        raise ValueError(
            "URL do provedor deve usar https:// para proteger a chave da API "
            "(http:// so e permitido em localhost)"
        )
    return url


class ProvedorIA:
    """Representa um provedor de IA com suas configuracoes."""

    def __init__(
        self,
        nome: str,
        tipo: str,
        api_key: str,
        base_url: str,
        modelo: str,
        ativo: bool = True,
    ):
        self.nome = nome
        self.tipo = tipo
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.modelo = modelo
        self.ativo = ativo
        self.erros_consecutivos = 0
        self.ultimo_erro: str | None = None


class LLMClient:
    """Cliente para modelos de linguagem com fallback automático entre provedores.

    Ordem de tentativas:
    1. Groq (nuvem)
    2. OpenRouter (nuvem)
    3. Ollama (local)

    Quando um provedor falha (erro de conexão, rate limit, chave inválida),
    o cliente tenta automaticamente o próximo na lista.
    """

    def __init__(
        self,
        modelo: str | None = None,
        provider: str | None = None,
    ) -> None:
        self.provider_override = (provider or os.getenv("LLM_PROVIDER") or "auto").strip().lower()
        if self.provider_override not in ("auto", "groq", "openrouter", "ollama"):
            raise ValueError(
                "LLM_PROVIDER invalido: use auto, groq, openrouter ou ollama "
                f"(recebido: {self.provider_override!r})"
            )

        self.provedores: list[ProvedorIA] = []

        # 1. Groq
        groq_key = os.getenv("GROQ_API_KEY", "").strip()
        groq_url = _validar_base_url(
            os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1")
        )
        groq_modelo = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
        self.provedores.append(
            ProvedorIA(
                nome="groq",
                tipo="groq",
                api_key=groq_key,
                base_url=groq_url,
                modelo=groq_modelo,
                ativo=bool(groq_key),
            )
        )

        # 2. OpenRouter
        openrouter_key = os.getenv("OPENROUTER_API_KEY", "").strip()
        openrouter_url = _validar_base_url(
            os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
        )
        openrouter_modelo = os.getenv(
            "OPENROUTER_MODEL", "nvidia/nemotron-3-ultra-550b-a55b:free"
        )
        self.provedores.append(
            ProvedorIA(
                nome="openrouter",
                tipo="openrouter",
                api_key=openrouter_key,
                base_url=openrouter_url,
                modelo=openrouter_modelo,
                ativo=bool(openrouter_key),
            )
        )

        # 3. Ollama (local)
        ollama_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        ollama_modelo = os.getenv("LLM_MODEL", "qwen3:8b")
        self.provedores.append(
            ProvedorIA(
                nome="ollama",
                tipo="ollama",
                api_key="",
                base_url=ollama_url,
                modelo=ollama_modelo,
                ativo=True,
            )
        )

        self.temperature = float(os.getenv("LLM_TEMPERATURE", "0.1"))
        self.num_predict = int(os.getenv("LLM_NUM_PREDICT", "1500"))
        self.think = os.getenv("LLM_THINK", "false").lower() == "true"
        self.stream = os.getenv("LLM_STREAM", "false").lower() == "true"
        self.keep_alive = os.getenv("LLM_KEEP_ALIVE", "30m")
        self.timeout = int(os.getenv("LLM_TIMEOUT", "300"))

        self.modelo_override = modelo
        self.provedor_efetivo: str | None = None
        self._selecionar_provedor_inicial()

        # --- Propriedades de compatibilidade com a API antiga ---
        # Alguns testes e codigo externo acessam atributos individuais.
        # Mantemos propriedades que delegam para a lista de provedores.
        self._groq_provedor = next(
            (p for p in self.provedores if p.nome == "groq"), None
        )
        self._ollama_provedor = next(
            (p for p in self.provedores if p.nome == "ollama"), None
        )

    # --- Propriedades de compatibilidade ---

    @property
    def provider(self) -> str:
        """Alias para provider_override (API antiga)."""
        return self.provider_override

    @property
    def groq_api_key(self) -> str:
        """Chave da API do Groq (API antiga)."""
        return self._groq_provedor.api_key if self._groq_provedor else ""

    @property
    def groq_base_url(self) -> str:
        """URL base do Groq (API antiga)."""
        return self._groq_provedor.base_url if self._groq_provedor else ""

    @property
    def groq_model(self) -> str:
        """Modelo do Groq (API antiga)."""
        return self._groq_provedor.modelo if self._groq_provedor else ""

    @property
    def ollama_model(self) -> str:
        """Modelo do Ollama (API antiga)."""
        return self._ollama_provedor.modelo if self._ollama_provedor else ""

    @property
    def base_url(self) -> str:
        """URL base do Ollama (API antiga)."""
        return self._ollama_provedor.base_url if self._ollama_provedor else ""

    @property
    def fallback_ollama(self) -> bool:
        """Sempre True — o Ollama é o fallback final (API antiga)."""
        return True

    @property
    def provider_efetivo(self) -> str | None:
        """Alias para provedor_efetivo (compatibilidade com testes antigos)."""
        return self.provedor_efetivo

    @property
    def modelo(self) -> str:
        """Modelo do provedor efetivo (API antiga)."""
        if self.modelo_override:
            return self.modelo_override
        for p in self.provedores:
            if p.nome == self.provedor_efetivo:
                return p.modelo
        return self.provedores[0].modelo if self.provedores else ""

    def _provedores_disponiveis(self) -> list[str]:
        """Nomes dos provedores na ordem de tentativa (API antiga)."""
        return [p.nome for p in self._provedores_ordenados()]

    def _modelo_para_antigo(self, provider: str) -> str:
        """Retorna o modelo para um provedor pelo nome (API antiga)."""
        for p in self.provedores:
            if p.nome == provider:
                return self._modelo_para(p)
        raise ValueError(f"Provedor desconhecido: {provider}")

    def _chamar_provider(
        self,
        provider: str | None,
        messages: list[dict[str, str]],
        timeout: int,
        temperature: float | None = None,
        num_predict: int | None = None,
        schema: dict[str, Any] | None = None,
    ) -> str:
        """Despacho por nome de provedor (API antiga).

        ``None`` usa o primeiro provedor configurado, o que mantem a chamada
        segura quando ainda nao ha provedor efetivo definido.
        """
        for p in self.provedores:
            if provider is None or p.nome == provider:
                return self._chamar_provedor(
                    p, messages, timeout, temperature, num_predict, schema
                )
        raise ValueError(f"Provedor desconhecido: {provider}")

    def _fazer_chamada(self, payload: dict[str, Any], timeout: int) -> dict[str, Any]:
        """Executa a requisicao HTTP para o Ollama (API antiga, para testes)."""
        resp = requests.post(f"{self.base_url}/api/chat", json=payload, timeout=timeout)
        resp.raise_for_status()
        return resp.json()

    def _selecionar_provedor_inicial(self) -> None:
        """Seleciona o provedor inicial com base na configuracao."""
        if self.provider_override != "auto":
            # Escolha explicita: nao troca de provedor nem cai para a nuvem.
            for p in self.provedores:
                if p.nome == self.provider_override:
                    self.provedor_efetivo = p.nome
                    return
        for p in self.provedores:
            if p.ativo:
                self.provedor_efetivo = p.nome
                return
        self.provedor_efetivo = self.provedores[0].nome if self.provedores else None

    def _provedores_ordenados(self) -> list[ProvedorIA]:
        """Retorna provedores na ordem de tentativa.

        Em ``auto``, tenta o provedor efetivo e depois os demais ativos. Com
        um provedor explicito (por exemplo, ``ollama``), retorna apenas ele:
        isso evita enviar prompts locais para a nuvem sem o usuario pedir.
        """
        if not self.provedores:
            return []

        if self.provider_override != "auto":
            escolhidos = [
                p for p in self.provedores if p.nome == self.provider_override
            ]
            if self.provider_override != "ollama":
                # Provedor de nuvem explicito ainda pode cair para o Ollama,
                # mas nunca envia um prompt local para a nuvem.
                escolhidos += [p for p in self.provedores if p.nome == "ollama"]
            return escolhidos

        provedores_ativos = [p for p in self.provedores if p.ativo]
        if not provedores_ativos:
            provedores_ativos = list(self.provedores)

        # Coloca o provedor efetivo primeiro, depois os outros na ordem original
        ordenados = []
        if self.provedor_efetivo:
            for p in provedores_ativos:
                if p.nome == self.provedor_efetivo:
                    ordenados.append(p)
                    break
        for p in provedores_ativos:
            if p.nome != self.provedor_efetivo:
                ordenados.append(p)

        return ordenados

    def _modelo_para(self, provedor: ProvedorIA) -> str:
        """Retorna o modelo para o provedor especificado."""
        if self.modelo_override:
            return self.modelo_override
        return provedor.modelo

    def _chamar_provedor(
        self,
        provedor: ProvedorIA,
        messages: list[dict[str, str]],
        timeout: int,
        temperature: float | None,
        num_predict: int | None,
        schema: dict[str, Any] | None,
    ) -> str:
        """Chama um provedor especifico e retorna o conteudo da resposta."""
        if provedor.tipo == "groq":
            return self._chamar_groq(
                provedor, messages, timeout, temperature, num_predict, schema
            )
        elif provedor.tipo == "openrouter":
            return self._chamar_openrouter(
                provedor, messages, timeout, temperature, num_predict, schema
            )
        elif provedor.tipo == "ollama":
            return self._chamar_ollama(
                provedor, messages, timeout, temperature, num_predict, schema
            )
        else:
            raise ValueError(f"Provedor desconhecido: {provedor.tipo}")

    def _chamar_groq(
        self,
        provedor: ProvedorIA,
        messages: list[dict[str, str]],
        timeout: int,
        temperature: float | None,
        num_predict: int | None,
        schema: dict[str, Any] | None,
    ) -> str:
        """Chama a API do Groq (compatível com OpenAI)."""
        if not provedor.api_key:
            raise RuntimeError("GROQ_API_KEY ausente; configure o .env")

        payload: dict[str, Any] = {
            "model": self._modelo_para(provedor),
            "messages": messages,
            "temperature": temperature if temperature is not None else self.temperature,
            "max_tokens": num_predict if num_predict is not None else self.num_predict,
            "stream": False,
        }
        if schema is not None:
            payload["response_format"] = {"type": "json_object"}

        resp = requests.post(
            f"{provedor.base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {provedor.api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=timeout,
        )
        if resp.status_code >= 400:
            raise RuntimeError(f"Groq HTTP {resp.status_code}: {redigir_segredos(resp.text[:300])}")
        data = resp.json()
        return data["choices"][0]["message"]["content"] or ""

    def _chamar_openrouter(
        self,
        provedor: ProvedorIA,
        messages: list[dict[str, str]],
        timeout: int,
        temperature: float | None,
        num_predict: int | None,
        schema: dict[str, Any] | None,
    ) -> str:
        """Chama a API do OpenRouter (compatível com OpenAI)."""
        if not provedor.api_key:
            raise RuntimeError("OPENROUTER_API_KEY ausente; configure o .env")

        payload: dict[str, Any] = {
            "model": self._modelo_para(provedor),
            "messages": messages,
            "temperature": temperature if temperature is not None else self.temperature,
            "max_tokens": num_predict if num_predict is not None else self.num_predict,
            "stream": False,
        }
        if schema is not None:
            payload["response_format"] = {"type": "json_object"}

        resp = requests.post(
            f"{provedor.base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {provedor.api_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://github.com/niromurilo/enem-agent",
                "X-Title": "enem-agent",
            },
            json=payload,
            timeout=timeout,
        )
        if resp.status_code >= 400:
            raise RuntimeError(
                f"OpenRouter HTTP {resp.status_code}: "
                f"{redigir_segredos(resp.text[:300])}"
            )
        data = resp.json()
        return data["choices"][0]["message"]["content"] or ""

    def _chamar_ollama(
        self,
        provedor: ProvedorIA,
        messages: list[dict[str, str]],
        timeout: int,
        temperature: float | None,
        num_predict: int | None,
        schema: dict[str, Any] | None,
    ) -> str:
        """Chama o Ollama local e devolve o conteúdo da mensagem."""
        payload: dict[str, Any] = {
            "model": self._modelo_para(provedor),
            "messages": messages,
            "stream": self.stream,
            "think": self.think,
            "keep_alive": self.keep_alive,
            "options": {
                "temperature": temperature if temperature is not None else self.temperature,
                "num_predict": num_predict if num_predict is not None else self.num_predict,
            },
        }
        if schema is not None:
            payload["format"] = schema

        data = self._fazer_chamada(payload, timeout)
        return data.get("message", {}).get("content", "") or ""

    def chamar_mensagens(
        self,
        messages: list[dict[str, str]],
        *,
        timeout: int | None = None,
        schema: dict[str, Any] | None = None,
        temperature: float | None = None,
        num_predict: int | None = None,
    ) -> tuple[str, str]:
        """Chama os provedores na ordem, com fallback, e devolve (texto, provedor).

        Diferente de ``_chamar_provider``, esta funcao tenta Groq, OpenRouter e
        Ollama em sequencia. Ela levanta ``RuntimeError`` quando todos falham,
        para que o chamador decida se tenta novamente.
        """
        erros: list[str] = []
        for provedor in self._provedores_ordenados():
            try:
                conteudo = self._chamar_provedor(
                    provedor,
                    messages,
                    timeout if timeout is not None else self.timeout,
                    temperature,
                    num_predict,
                    schema,
                )
                if not conteudo.strip():
                    raise RuntimeError("resposta vazia")
                self.provedor_efetivo = provedor.nome
                return conteudo, provedor.nome
            except Exception as exc:
                provedor.erros_consecutivos += 1
                provedor.ultimo_erro = str(exc)
                erros.append(f"{provedor.nome}: {redigir_segredos(str(exc))}")
        raise RuntimeError(
            "todos os provedores falharam: " + (" | ".join(erros) or "nenhum ativo")
        )

    def ask(
        self,
        prompt: str,
        system_prompt: str | None = None,
        temperature: float | None = None,
        num_predict: int | None = None,
    ) -> str:
        """Envia o prompt e retorna a resposta do modelo (com fallback automático)."""
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        ultima_erro = None
        for provedor in self._provedores_ordenados():
            try:
                return self._chamar_provedor(
                    provedor,
                    messages,
                    self.timeout,
                    temperature,
                    num_predict,
                    schema=None,
                )
            except Exception as exc:
                provedor.erros_consecutivos += 1
                provedor.ultimo_erro = str(exc)
                ultima_erro = f"{provedor.nome}: {exc}"
                continue

        detalhe = redigir_segredos(ultima_erro or "nenhum provedor disponível")
        return f"[Erro ao consultar o modelo: {detalhe}]"

    def gerar_questao(
        self,
        texto_entrada: str,
        area: str,
        assunto: str,
        tentativa_maxima: int = 2,
        timeout: int | None = None,
    ) -> dict[str, Any]:
        """Gera uma questão a partir de um texto de entrada.

        Usa JSON schema no Ollama e response_format json_object no Groq/OpenRouter
        para forçar saída estruturada. Tenta provedores em ordem até obter sucesso.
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

        for provedor in self._provedores_ordenados():
            modelo = self._modelo_para(provedor)
            for tentativa in range(1, tentativa_maxima + 1):
                tentativas_feitas += 1
                try:
                    texto_bruto = self._chamar_provedor(
                        provedor,
                        [
                            {"role": "system", "content": sistema},
                            {"role": "user", "content": usuario},
                        ],
                        timeout=timeout,
                        schema=schema,
                        temperature=self.temperature,
                        num_predict=self.num_predict,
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
                            "provider": provedor.nome,
                        }
                    erros.append(
                        f"{provedor.nome}: validacao falhou "
                        "(campos obrigatorios ausentes ou invalidos)"
                    )
                except Exception as exc:
                    erros.append(f"{provedor.nome}: {exc}")
                    break

        tempo_total = round(time.time() - inicio_total, 2)
        return {
            "questao": None,
            "tentativa": None,
            "tentativas_total": tentativas_feitas,
            "tempo_total_s": tempo_total,
            "erro": redigir_segredos(" | ".join(erros)) if erros else None,
            "modelo": self.modelo_override or self.provedores[0].modelo,
            "provider": self.provedor_efetivo or "nenhum",
        }

    def _limpar_resposta(self, texto: str) -> str:
        """Remove blocos think e marcadores de código da resposta do modelo."""
        if not texto:
            return ""

        texto = re.sub(
            r"<think\b[^>]*>.*?</think\s*>",
            "",
            texto,
            flags=re.DOTALL | re.IGNORECASE,
        )
        texto = re.sub(r"</?think\b[^>]*>", "", texto, flags=re.IGNORECASE)

        match_json_bloco = re.search(r"```json\s*(.*?)\s*```", texto, flags=re.DOTALL)
        if match_json_bloco:
            texto = match_json_bloco.group(1)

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
        """Valida o JSON gerado e monta o dicionário da questão.

        Retorna None se a validação falhar.
        """
        try:
            dados = json.loads(texto_json)
        except json.JSONDecodeError:
            return None
        if not isinstance(dados, dict):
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
            valor = dados.get(campo)
            # Rejeita null, numeros e listas: o contrato exige texto nao vazio.
            if not isinstance(valor, str) or not valor.strip():
                return None

        gabarito = dados["gabarito"].strip().upper()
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
        """Registra a geração em data/user/geracoes.jsonl."""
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

    def status_provedores(self) -> list[dict[str, Any]]:
        """Retorna o status de todos os provedores para diagnóstico."""
        resultado = []
        for p in self.provedores:
            resultado.append(
                {
                    "nome": p.nome,
                    "tipo": p.tipo,
                    "modelo": p.modelo,
                    "ativo": p.ativo,
                    "erros_consecutivos": p.erros_consecutivos,
                    "ultimo_erro": p.ultimo_erro,
                    "eh_efetivo": p.nome == self.provedor_efetivo,
                }
            )
        return resultado


def listar_questoes_geradas() -> list[dict[str, Any]]:
    """Retorna as questões geradas localmente, ou uma lista vazia se não houver."""
    if not QUESTOES_GERADAS_FILE.exists():
        return []
    with open(QUESTOES_GERADAS_FILE, encoding="utf-8") as arquivo:
        questoes = json.load(arquivo)
    if not isinstance(questoes, list):
        raise ValueError("questoes_geradas.json deve conter uma lista de questões")
    return questoes


def salvar_questao_gerada(questao: dict[str, Any]) -> None:
    """Persiste uma questão no banco local do usuário.

    Se já existir uma questão com o mesmo ``id_questao``, ela é atualizada em
    vez de duplicada — necessário para a transição ``aprovada_auto`` →
    ``aprovada_humana``.
    """
    questoes = listar_questoes_geradas()
    id_questao = questao.get("id_questao")
    if id_questao:
        for indice, existente in enumerate(questoes):
            if existente.get("id_questao") == id_questao:
                questoes[indice] = questao
                break
        else:
            questoes.append(questao)
    else:
        questoes.append(questao)
    GERACOES_DIR.mkdir(parents=True, exist_ok=True)
    arquivo_temporario = QUESTOES_GERADAS_FILE.with_suffix(".tmp")
    with open(arquivo_temporario, "w", encoding="utf-8") as arquivo:
        json.dump(questoes, arquivo, ensure_ascii=False, indent=2)
    arquivo_temporario.replace(QUESTOES_GERADAS_FILE)


def verificar_questao_gerada(id_questao: str) -> dict[str, Any] | None:
    """Marca uma questão gerada como revisada e pronta para o simulado."""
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
    """Lê um arquivo de texto e gera uma questão a partir do seu conteúdo."""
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
    """Gera uma questão a partir de um texto fornecido diretamente."""
    gerador = LLMClient(modelo=modelo)
    resultado = gerador.gerar_questao(texto, area, assunto)
    gerador.salvar_historico(resultado)
    return resultado


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Gerador de questões ENEM")
    parser.add_argument("--texto", type=str, help="Texto para gerar questão")
    parser.add_argument("--arquivo", type=str, help="Arquivo com o texto")
    parser.add_argument("--area", type=str, required=True, help="Área do conhecimento")
    parser.add_argument("--assunto", type=str, required=True, help="Assunto da questão")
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
        print("Questão gerada com sucesso!")
        print(json.dumps(resultado["questao"], ensure_ascii=False, indent=2))
    else:
        print(
            "Erro ao gerar questão: "
            + sanitizar_para_terminal(resultado["erro"])
        )
        sys.exit(1)
