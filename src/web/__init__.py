"""Interface web local do enem-agent.

A aplicacao escuta apenas em 127.0.0.1 por padrao. Nao ha autenticacao
porque o servidor e local e de uso pessoal; ainda assim, as sessoes usam
identificadores aleatorios, cookies HttpOnly e protecao contra POST
cross-site.
"""

from __future__ import annotations

import secrets
import threading
import webbrowser

from flask import Flask, abort, jsonify, render_template, request
from werkzeug.exceptions import HTTPException

from src.config import HISTORICO_DEMO_FILE, SESSOES_ATIVAS_DIR
from src.rotulos import (
    rotulo_area,
    rotulo_habilidade,
    rotulo_nivel,
    rotulo_provider,
    rotulo_tipo_erro,
)
from src.web.formatacao import (
    formatar_data_hora,
    formatar_duracao,
    renderizar_texto,
)
from src.web.sessoes import SessaoStore


def create_app(config: dict | None = None) -> Flask:
    """Cria a aplicacao Flask com as rotas e as protecoes basicas."""
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.config.update(
        SECRET_KEY=secrets.token_hex(32),
        MAX_CONTENT_LENGTH=1_000_000,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        TEMPLATES_AUTO_RELOAD=False,
        ENEM_DEMO=False,
        ENEM_HISTORICO_SEED=None,
    )
    if config:
        app.config.update(config)
    sessoes_dir = app.config.get("ENEM_SESSOES_DIR")
    app.extensions["enem_sessoes"] = SessaoStore(diretorio=sessoes_dir)

    app.jinja_env.globals.update(
        rotulo_area=rotulo_area,
        rotulo_nivel=rotulo_nivel,
        rotulo_habilidade=rotulo_habilidade,
        rotulo_tipo_erro=rotulo_tipo_erro,
        rotulo_provider=rotulo_provider,
        formatar_data_hora=formatar_data_hora,
        formatar_duracao=formatar_duracao,
        renderizar_texto=renderizar_texto,
    )

    from src.web.rotas import bp

    app.register_blueprint(bp)

    @app.before_request
    def bloquear_post_cross_site():
        if request.method not in {"POST", "PUT", "PATCH", "DELETE"}:
            return None
        if request.headers.get("Sec-Fetch-Site") == "cross-site":
            abort(403)
        origem = request.headers.get("Origin")
        if origem and origem.rstrip("/") != request.host_url.rstrip("/"):
            abort(403)
        return None

    @app.after_request
    def cabecalhos_de_seguranca(resposta):
        resposta.headers.setdefault("X-Content-Type-Options", "nosniff")
        resposta.headers.setdefault("X-Frame-Options", "DENY")
        resposta.headers.setdefault("Referrer-Policy", "same-origin")
        resposta.headers.setdefault(
            "Permissions-Policy",
            "camera=(), microphone=(), geolocation=()",
        )
        resposta.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; "
            "img-src 'self' https://enem.dev data:; "
            "style-src 'self' 'unsafe-inline'; "
            "script-src 'self'; "
            "font-src 'self'; "
            "connect-src 'self'; "
            "base-uri 'none'; "
            "form-action 'self'; "
            "frame-ancestors 'none'",
        )
        if resposta.mimetype == "text/html":
            resposta.headers.setdefault("Cache-Control", "no-store")
        return resposta

    @app.errorhandler(HTTPException)
    def tratar_erro_http(erro: HTTPException):
        if request.path.startswith("/api/"):
            return (
                jsonify({"erro": erro.description, "status": erro.code}),
                erro.code,
            )
        mensagens = {
            400: ("Requisição inválida", "Confira os dados enviados e tente novamente."),
            403: (
                "Acesso bloqueado",
                "Esta ação só pode ser feita pela própria interface local.",
            ),
            404: (
                "Página não encontrada",
                "O endereço não existe ou o simulado expirou.",
            ),
            405: (
                "Método não permitido",
                "Essa ação não é permitida neste endereço.",
            ),
        }
        titulo, mensagem = mensagens.get(
            erro.code or 500,
            ("Algo deu errado", "Tente novamente em instantes."),
        )
        return (
            render_template(
                "erro.html",
                codigo=erro.code or 500,
                titulo=titulo,
                mensagem=mensagem,
            ),
            erro.code or 500,
        )

    @app.errorhandler(Exception)
    def tratar_erro_inesperado(erro: Exception):
        app.logger.exception("Erro inesperado na interface web: %s", erro)
        if request.path.startswith("/api/"):
            return jsonify({"erro": "Erro interno", "status": 500}), 500
        return (
            render_template(
                "erro.html",
                codigo=500,
                titulo="Algo deu errado",
                mensagem=(
                    "O servidor local encontrou um erro inesperado. "
                    "Volte ao início e tente novamente."
                ),
            ),
            500,
        )

    return app


def executar(
    host: str = "127.0.0.1",
    port: int = 5000,
    abrir_navegador: bool = True,
    demo: bool = False,
) -> None:
    """Sobe o servidor local e, opcionalmente, abre o navegador."""
    config: dict[str, object] = {"ENEM_DEMO": demo}
    if demo:
        config["ENEM_HISTORICO_SEED"] = HISTORICO_DEMO_FILE
    else:
        config["ENEM_SESSOES_DIR"] = SESSOES_ATIVAS_DIR
    app = create_app(config)
    endereco = f"http://{host}:{port}"
    if demo:
        print("Modo demonstracao: usando as 3 questoes de data/exemplo.json.")
    if host not in {"127.0.0.1", "localhost", "::1"}:
        print(
            "Aviso: a interface foi configurada para escutar fora do "
            "localhost. Use apenas em uma rede confiavel."
        )
    print(f"enem-agent web disponivel em {endereco}")
    print("Pressione Ctrl+C para encerrar.")
    if abrir_navegador:
        threading.Timer(0.8, lambda: webbrowser.open(endereco)).start()
    try:
        app.run(
            host=host,
            port=port,
            debug=False,
            use_reloader=False,
            threaded=True,
        )
    except OSError as exc:
        print(f"Não foi possível iniciar o servidor: {exc}")
