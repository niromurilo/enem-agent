"""Rotas de geracao e revisao de questoes com IA."""

from __future__ import annotations

from flask import (
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask.typing import ResponseReturnValue

from src import quiz as quiz_mod
from src.llm_client import (
    LLMClient,
    listar_questoes_geradas,
    salvar_questao_gerada,
    verificar_questao_gerada,
)
from src.texto import redigir_segredos, sanitizar_para_terminal
from src.web.rotas.comum import PROVIDERS_VALIDOS, _modo_demo, bp


@bp.get("/geradas")
def geradas():
    if _modo_demo():
        flash("A revisão de questões de IA fica indisponível no modo demonstração.", "info")
        return redirect(url_for("rotas.index"))
    try:
        questoes = listar_questoes_geradas()
    except (OSError, ValueError) as exc:
        flash(f"Não foi possível ler as questões geradas: {exc}", "erro")
        questoes = []
    questoes.sort(
        key=lambda questao: (
            questao.get("verificada") == "sim",
            str(questao.get("id_questao") or ""),
        )
    )
    return render_template(
        "geradas.html",
        questoes=questoes,
        pendentes=sum(
            1 for questao in questoes if questao.get("verificada") != "sim"
        ),
    )


@bp.post("/geradas/verificar")
def verificar_gerada():
    if _modo_demo():
        flash("A revisão de questões de IA fica indisponível no modo demonstração.", "info")
        return redirect(url_for("rotas.index"))
    id_questao = request.form.get("id_questao", "").strip()
    if not id_questao or len(id_questao) > 120:
        flash("Identificador de questão inválido.", "erro")
        return redirect(url_for("rotas.geradas"))
    try:
        questao = verificar_questao_gerada(id_questao)
    except (OSError, ValueError) as exc:
        flash(f"Não foi possível verificar a questão: {exc}", "erro")
        return redirect(url_for("rotas.geradas"))
    if questao is None:
        flash("Questão gerada não encontrada.", "erro")
    else:
        flash(f"Questão {id_questao} aprovada para os próximos simulados.", "sucesso")
    return redirect(url_for("rotas.geradas"))


@bp.get("/gerar")
def gerar():
    if _modo_demo():
        flash("A geração de questões fica indisponível no modo demonstração.", "info")
        return redirect(url_for("rotas.index"))
    stats = quiz_mod.estatisticas_banco()
    return render_template(
        "gerar.html",
        areas=sorted(stats["areas"].keys()),
        valores={
            "area": request.args.get("area", ""),
            "assunto": request.args.get("assunto", ""),
            "texto": "",
            "quantidade": "1",
            "provider": "auto",
            "modelo": "",
        },
        erros=[],
    )


@bp.post("/gerar")
def gerar_questoes() -> ResponseReturnValue:
    if _modo_demo():
        flash("A geração de questões fica indisponível no modo demonstração.", "info")
        return redirect(url_for("rotas.index"))
    stats = quiz_mod.estatisticas_banco()
    valores = {
        "area": request.form.get("area", "").strip(),
        "assunto": request.form.get("assunto", "").strip(),
        "texto": request.form.get("texto", "").strip(),
        "quantidade": request.form.get("quantidade", "1").strip(),
        "provider": request.form.get("provider", "auto").strip().lower(),
        "modelo": request.form.get("modelo", "").strip(),
    }
    erros: list[str] = []
    if not valores["area"] or valores["area"] not in stats["areas"]:
        erros.append("Escolha uma área válida.")
    if not valores["assunto"] or len(valores["assunto"]) > 120:
        erros.append("Informe um assunto com até 120 caracteres.")
    if len(valores["texto"]) < 20:
        erros.append("Cole um texto-base com pelo menos 20 caracteres.")
    if len(valores["texto"]) > 20000:
        erros.append("O texto-base deve ter no máximo 20.000 caracteres.")
    if valores["provider"] not in PROVIDERS_VALIDOS:
        erros.append("Provedor de IA inválido.")
    try:
        quantidade = int(valores["quantidade"])
    except ValueError:
        quantidade = 0
    if not 1 <= quantidade <= 3:
        erros.append("Gere entre 1 e 3 questões por vez.")
        quantidade = 1

    if erros:
        return (
            render_template(
                "gerar.html",
                areas=sorted(stats["areas"].keys()),
                valores=valores,
                erros=erros,
            ),
            400,
        )

    resultados = []
    try:
        cliente = LLMClient(
            modelo=valores["modelo"] or None,
            provider=valores["provider"],
        )
        for _ in range(quantidade):
            resultado = cliente.gerar_questao(
                valores["texto"],
                valores["area"],
                valores["assunto"],
            )
            cliente.salvar_historico(resultado)
            questao = resultado.get("questao")
            if questao is not None:
                salvar_questao_gerada(questao)
            resultados.append(
                {
                    "ok": questao is not None,
                    "id": (
                        sanitizar_para_terminal(questao.get("id_questao"))
                        if questao
                        else None
                    ),
                    "erro": (
                        sanitizar_para_terminal(
                            redigir_segredos(resultado.get("erro"))
                        )
                        if resultado.get("erro")
                        else None
                    ),
                    "modelo": sanitizar_para_terminal(resultado.get("modelo")),
                    "provider": sanitizar_para_terminal(resultado.get("provider")),
                }
            )
    except Exception as exc:
        flash(
            "Não foi possível concluir a geração: "
            f"{sanitizar_para_terminal(redigir_segredos(exc))}",
            "erro",
        )
        return (
            render_template(
                "gerar.html",
                areas=sorted(stats["areas"].keys()),
                valores=valores,
                erros=[],
            ),
            502,
        )

    return render_template(
        "gerar_resultado.html",
        resultados=resultados,
        area=valores["area"],
        assunto=valores["assunto"],
    )
