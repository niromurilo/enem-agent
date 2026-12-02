"""Sessoes de simulado da interface web.

As sessoes ficam em memoria, no processo local do Flask. O identificador
opaco e enviado em um cookie HttpOnly e nunca e gravado em disco. Ao final,
apenas as respostas sao persistidas no historico local em JSONL.
"""

from __future__ import annotations

import secrets
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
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


class SessaoStore:
    """Armazena sessoes em memoria com expiracao e limite de quantidade."""

    def __init__(self, ttl_segundos: int = 6 * 60 * 60, maximo: int = 100) -> None:
        self.ttl_segundos = ttl_segundos
        self.maximo = maximo
        self._sessoes: dict[str, SessaoSimulado] = {}
        self._lock = threading.RLock()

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
            while len(self._sessoes) > self.maximo:
                mais_antiga = min(
                    self._sessoes.values(),
                    key=lambda item: item.criada_em,
                )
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

    def limpar(self) -> None:
        """Remove todas as sessoes (usado em testes)."""
        with self._lock:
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

    def avancar(self, sessao: SessaoSimulado) -> None:
        """Avanca depois de uma resposta correta."""
        with self._lock:
            self._exigir_estado(sessao, "correta")
            self._avancar(sessao)

    def encerrar(self, sessao: SessaoSimulado) -> None:
        """Finaliza a sessao mesmo que nem todas as questoes tenham sido vistas."""
        with self._lock:
            if sessao.estado != "finalizada":
                self._finalizar(sessao)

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
