"""Sessoes de simulado da interface web.

As sessoes podem ser persistidas em disco (JSON por sessao, escrita atomica,
TTL de 6h) ou ficar apenas em memoria. O identificador opaco e enviado em um
cookie HttpOnly. Ao final, apenas as respostas sao persistidas no historico
local em JSONL.
"""

from __future__ import annotations

import contextlib
import json
import secrets
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from src.quiz import Quiz

TIPOS_ERRO_VALIDOS = (
    "conhecimento",
    "interpretacao",
    "calculo",
    "estrategia",
    "desatencao",
    "tempo",
)

ESTADOS_VALIDOS = ("respondendo", "correta", "errada", "finalizada")


@dataclass
class SessaoSimulado:
    """Estado de um simulado em andamento."""

    id: str
    questoes: list[dict[str, Any]]
    filtros: dict[str, Any]
    criada_em: datetime
    respostas: list[dict[str, Any]] = field(default_factory=list)
    indice: int = 0
    estado: str = "respondendo"
    inicio_questao: float = field(default_factory=time.monotonic)
    finalizada_em: datetime | None = None
    historico_salvo: bool = False
    aviso_historico: str | None = None

    @property
    def total(self) -> int:
        """Total de questoes escolhidas para a sessao."""
        return len(self.questoes)

    @property
    def respondidas(self) -> int:
        """Total de respostas ja registradas."""
        return len(self.respostas)

    @property
    def questao_atual(self) -> dict[str, Any] | None:
        """Questao que esta sendo exibida agora."""
        if 0 <= self.indice < len(self.questoes):
            return self.questoes[self.indice]
        return None

    @property
    def ultima_resposta(self) -> dict[str, Any] | None:
        """Ultima resposta registrada, usada na tela de feedback."""
        return self.respostas[-1] if self.respostas else None

    @property
    def ultima_questao(self) -> dict[str, Any] | None:
        """Questao correspondente ao feedback atual."""
        return self.questao_atual

    @property
    def percentual(self) -> float:
        """Percentual de acertos da sessao (0 a 100)."""
        if not self.respostas:
            return 0.0
        acertos = sum(1 for resposta in self.respostas if resposta["acertou"])
        return (acertos / len(self.respostas)) * 100

    @property
    def tempo_decorrido(self) -> float:
        """Segundos desde o inicio da questao atual."""
        return max(0.0, time.monotonic() - self.inicio_questao)

    def to_json(self) -> dict[str, Any]:
        """Serializa a sessao para JSON (compatível com persistência em disco)."""
        return {
            "id": self.id,
            "questoes": self.questoes,
            "filtros": self.filtros,
            "criada_em": self.criada_em.isoformat(),
            "respostas": self.respostas,
            "indice": self.indice,
            "estado": self.estado,
            "finalizada_em": self.finalizada_em.isoformat() if self.finalizada_em else None,
            "historico_salvo": self.historico_salvo,
            "aviso_historico": self.aviso_historico,
        }

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> SessaoSimulado:
        """Reconstrói a sessao a partir de dados JSON."""
        sessao = cls(
            id=data["id"],
            questoes=data["questoes"],
            filtros=data["filtros"],
            criada_em=datetime.fromisoformat(data["criada_em"]),
            respostas=data.get("respostas", []),
            indice=data.get("indice", 0),
            estado=data.get("estado", "respondendo"),
            finalizada_em=(
                datetime.fromisoformat(data["finalizada_em"])
                if data.get("finalizada_em")
                else None
            ),
            historico_salvo=data.get("historico_salvo", False),
            aviso_historico=data.get("aviso_historico"),
        )
        # Reseta o timer da questao atual para o momento da restauracao
        sessao.inicio_questao = time.monotonic()
        return sessao


class SessaoStore:
    """Armazena sessoes em memoria com expiracao e limite de quantidade.

    Se `diretorio` for informado, as sessoes sao persistidas em JSON por sessao
    (escrita atomica via arquivo temporario + replace). Sessoes demo nao sao
    persistidas. Falhas de disco sao tratadas como best-effort e nao quebram
    o fluxo do simulado.
    """

    def __init__(
        self,
        ttl_segundos: int = 6 * 60 * 60,
        maximo: int = 100,
        diretorio: Path | None = None,
    ) -> None:
        self.ttl_segundos = ttl_segundos
        self.maximo = maximo
        self._sessoes: dict[str, SessaoSimulado] = {}
        self._lock = threading.RLock()
        self._diretorio = diretorio
        if self._diretorio is not None:
            self._diretorio.mkdir(parents=True, exist_ok=True)
            self._carregar_snapshots()

    def _caminho_snapshot(self, sessao_id: str) -> Path:
        if self._diretorio is None:
            raise RuntimeError("diretorio de sessoes nao configurado")
        return self._diretorio / f"{sessao_id}.json"

    def _salvar_snapshot(self, sessao: SessaoSimulado) -> None:
        """Salva a sessao em disco (best-effort, falha nao quebra o fluxo)."""
        if self._diretorio is None:
            return
        if sessao.filtros.get("demo"):
            return
        if sessao.estado == "finalizada":
            self._remover_snapshot(sessao.id)
            return
        with contextlib.suppress(OSError):
            caminho = self._caminho_snapshot(sessao.id)
            temp = caminho.with_suffix(".tmp")
            with temp.open("w", encoding="utf-8") as f:
                json.dump(sessao.to_json(), f, ensure_ascii=False)
            temp.replace(caminho)

    def _remover_snapshot(self, sessao_id: str) -> None:
        """Remove o snapshot da sessao (best-effort)."""
        if self._diretorio is None:
            return
        with contextlib.suppress(OSError):
            self._caminho_snapshot(sessao_id).unlink(missing_ok=True)

    def _carregar_snapshots(self) -> None:
        """Carrega snapshots validos do diretorio, ignorando corrompidos/expirados."""
        if self._diretorio is None:
            return
        with contextlib.suppress(OSError):
            for arquivo in self._diretorio.glob("*.json"):
                try:
                    with arquivo.open("r", encoding="utf-8") as f:
                        data = json.load(f)
                    sessao = SessaoSimulado.from_json(data)
                    # Verifica TTL apos restaurar
                    if (datetime.now() - sessao.criada_em).total_seconds() > self.ttl_segundos:
                        arquivo.unlink(missing_ok=True)
                        continue
                    # Sessao finalizada nao deve ser restaurada como ativa
                    if sessao.estado == "finalizada":
                        arquivo.unlink(missing_ok=True)
                        continue
                    with self._lock:
                        self._sessoes[sessao.id] = sessao
                except (
                    OSError,
                    TypeError,
                    json.JSONDecodeError,
                    KeyError,
                    ValueError,
                ):
                    # JSON corrompido ou invalido: ignora e remove o arquivo
                    with contextlib.suppress(OSError):
                        arquivo.unlink(missing_ok=True)

    def criar(
        self,
        questoes: list[dict[str, Any]],
        filtros: dict[str, Any],
    ) -> SessaoSimulado:
        """Cria uma sessao com identificador aleatorio e dificil de adivinhar."""
        with self._lock:
            self._podar()
            sessao = SessaoSimulado(
                id=secrets.token_urlsafe(24),
                questoes=questoes,
                filtros=dict(filtros),
                criada_em=datetime.now(),
            )
            self._sessoes[sessao.id] = sessao
            self._salvar_snapshot(sessao)
            while len(self._sessoes) > self.maximo:
                mais_antiga = min(
                    self._sessoes.values(),
                    key=lambda item: item.criada_em,
                )
                self._remover_snapshot(mais_antiga.id)
                self._sessoes.pop(mais_antiga.id, None)
            return sessao

    def obter(self, sessao_id: str) -> SessaoSimulado | None:
        """Retorna a sessao se ela ainda existir e nao tiver expirado."""
        with self._lock:
            self._podar()
            return self._sessoes.get(sessao_id)

    def remover(self, sessao_id: str) -> None:
        """Remove uma sessao especifica."""
        with self._lock:
            self._sessoes.pop(sessao_id, None)
            self._remover_snapshot(sessao_id)

    def limpar(self) -> None:
        """Remove todas as sessoes (usado em testes)."""
        with self._lock:
            if self._diretorio is not None:
                for sessao_id in list(self._sessoes.keys()):
                    self._remover_snapshot(sessao_id)
            self._sessoes.clear()

    def responder(self, sessao: SessaoSimulado, alternativa: str) -> bool:
        """Registra a alternativa escolhida e retorna se o usuario acertou."""
        with self._lock:
            self._exigir_estado(sessao, "respondendo")
            questao = sessao.questao_atual
            if questao is None:
                raise ValueError("Nao ha questao disponivel para responder.")

            alternativa = (alternativa or "").strip().upper()
            if alternativa not in {"A", "B", "C", "D", "E"}:
                raise ValueError("Escolha uma alternativa entre A e E.")
            if not questao.get(f"alternativa_{alternativa.lower()}"):
                raise ValueError("Alternativa indisponivel para esta questao.")

            gabarito = str(questao.get("gabarito") or "").strip().upper()
            acertou = alternativa == gabarito
            tempo_s = round(min(3600.0, sessao.tempo_decorrido), 2)
            sessao.respostas.append(
                {
                    "id_questao": questao["id_questao"],
                    "resposta_usuario": alternativa,
                    "gabarito": gabarito,
                    "acertou": acertou,
                    "tipo_erro": None,
                    "tempo_s": tempo_s,
                    "chute": False,
                }
            )
            sessao.estado = "correta" if acertou else "errada"
            self._salvar_snapshot(sessao)
            return acertou

    def classificar_erro(
        self,
        sessao: SessaoSimulado,
        tipo_erro: str | None,
    ) -> None:
        """Registra o tipo de erro e avanca para a proxima questao."""
        with self._lock:
            self._exigir_estado(sessao, "errada")
            if tipo_erro:
                tipo_erro = tipo_erro.strip().lower()
                if tipo_erro not in TIPOS_ERRO_VALIDOS:
                    raise ValueError("Tipo de erro invalido.")
            if not sessao.respostas:
                raise ValueError("Nenhuma resposta pendente de classificacao.")
            sessao.respostas[-1]["tipo_erro"] = tipo_erro or None
            self._avancar(sessao)
            self._salvar_snapshot(sessao)

    def avancar(self, sessao: SessaoSimulado) -> None:
        """Avanca depois de uma resposta correta."""
        with self._lock:
            self._exigir_estado(sessao, "correta")
            self._avancar(sessao)
            self._salvar_snapshot(sessao)

    def encerrar(self, sessao: SessaoSimulado) -> None:
        """Finaliza a sessao mesmo que nem todas as questoes tenham sido vistas."""
        with self._lock:
            if sessao.estado != "finalizada":
                self._finalizar(sessao)
                self._remover_snapshot(sessao.id)

    def _avancar(self, sessao: SessaoSimulado) -> None:
        """Move o indice; se acabaram as questoes, finaliza e salva o historico."""
        if len(sessao.respostas) >= len(sessao.questoes):
            self._finalizar(sessao)
            return
        sessao.indice = len(sessao.respostas)
        sessao.estado = "respondendo"
        sessao.inicio_questao = time.monotonic()

    def _finalizar(self, sessao: SessaoSimulado) -> None:
        """Persiste o historico uma unica vez e marca a sessao como finalizada."""
        if not sessao.historico_salvo:
            if sessao.respostas and not sessao.filtros.get("demo"):
                questoes_por_id = {
                    questao["id_questao"]: questao for questao in sessao.questoes
                }
                quiz = Quiz.from_respostas(sessao.questoes, sessao.respostas)
                try:
                    quiz.salvar_historico(
                        questoes_por_id,
                        sessao_id=sessao.id,
                    )
                except OSError as exc:
                    sessao.aviso_historico = (
                        "Nao foi possivel gravar o historico local: "
                        f"{exc.__class__.__name__}"
                    )
            sessao.historico_salvo = True
        sessao.estado = "finalizada"
        sessao.finalizada_em = datetime.now()
        sessao.inicio_questao = time.monotonic()

    @staticmethod
    def _exigir_estado(sessao: SessaoSimulado, esperado: str) -> None:
        if sessao.estado != esperado:
            raise ValueError(
                "Esta acao nao esta disponivel no estado atual do simulado."
            )

    def _podar(self) -> None:
        """Remove sessoes expiradas; chamado sempre que o armazenamento e usado."""
        agora = datetime.now()
        expiradas = [
            sessao_id
            for sessao_id, sessao in self._sessoes.items()
            if (agora - sessao.criada_em).total_seconds() > self.ttl_segundos
        ]
        for sessao_id in expiradas:
            self._sessoes.pop(sessao_id, None)
            self._remover_snapshot(sessao_id)
