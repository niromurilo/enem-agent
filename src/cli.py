"""Interface de linha de comando do enem-agent.

Este modulo e responsavel por:
- Apresentar menu interativo de opcoes de treinamento
- Oferecer flags de linha de comando para simulado direto
- Receber respostas e exibir feedback
- Mostrar relatorio final do simulado
- Executar o ciclo completo: gerar -> aprovar -> simular -> relatar
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from src.config import PROCESSED_DIR
from src.console import configurar_saida_utf8
from src.llm_client import (
    LLMClient,
    listar_questoes_geradas,
    salvar_questao_gerada,
    verificar_questao_gerada,
)
from src.loop_agent.contratos import Resultado
from src.loop_agent.estado import ler_estado, salvar_estado
from src.loop_agent.fila import (
    criar_tarefa,
    pegar_tarefa,
    concluir_tarefa,
    contar_por_status,
)
from src.loop_agent.orquestrador import orquestrar
from src.loop_agent.relatorio import gerar_relatorio_simulado
from src.loop_agent.simulado import (
    carregar_questoes_simulado,
    aplicar_simulado,
)
from src.quiz import (
    aplicar_simulado as aplicar_simulado_quiz,
    listar_anos_disponiveis,
    listar_areas_disponiveis,
    listar_niveis_disponiveis,
)
from src.quiz import (
    carregar_questoes as carregar_questoes_quiz,
)
from src.report import gerar_relatorio_texto
from src.texto import sanitizar_para_terminal


def montar_indice_questoes(questoes: list[dict]) -> dict[str, dict]:
    """Monta um dicionario mapeando id_questao para dados da questao."""
    indice: dict[str, dict] = {}
    for q in questoes:
        qid = q.get("id_questao")
        if qid:
            indice[qid] = q
    return indice


def executar_simulado(
    ano: int | None = None,
    area: str | None = None,
    nivel: str | None = None,
    habilidade: str | None = None,
    quantidade: int | None = None,
    com_figuras: bool = False,
    demo: bool = False,
) -> bool:
    """Executa simulado com os filtros informados.

    Retorna ``False`` quando nenhum filtro encontra questoes, para que a CLI
    possa terminar com codigo de erro em vez de fingir sucesso.
    """
    if demo:
        print("\nModo demonstracao: usando as 3 questoes de data/exemplo.json.")
    questoes = carregar_questoes_quiz(
        ano=ano,
        area=area,
        nivel=nivel,
        habilidade=habilidade,
        quantidade=quantidade,
        com_figuras=com_figuras,
        demo=demo,
    )
    if not questoes:
        print("\nNenhuma questao encontrada com os filtros informados.")
        if demo:
            print("Confira se data/exemplo.json existe e tem questoes validas.")
        else:
            print("Baixe o banco oficial com: python -m src.data_enem 2023")
            print("Ou conheca o fluxo com: python main.py simulado --demo")
        return False

    filtros = []
    if ano:
        filtros.append(f"ano={ano}")
    if area:
        filtros.append(f"area={area}")
    if nivel:
        filtros.append(f"nivel={nivel}")
    if habilidade:
        filtros.append(f"habilidade={habilidade}")
    if quantidade:
        filtros.append(f"quantidade={quantidade}")
    if com_figuras:
        filtros.append("com_figuras=True")
    if filtros:
        print("\nFiltros: " + ", ".join(filtros))
    print(f"Total de questoes: {len(questoes)}")
    input("\nPressione Enter para comecar...")

    quiz = aplicar_simulado(questoes, niveis_disponiveis=True)

    print("\n" + "=" * 60)
    print("RESULTADO")
    print("Acertos: " + str(quiz.calcular_acertos()) + "/" + str(quiz.total_respondidas()))
    print("Percentual: " + format(quiz.percentual_acertos(), ".1f") + "%")
    print("Tempo medio: " + format(quiz.tempo_medio(), ".2f") + "s")

    # Gerar relatorio
    indice = montar_indice_questoes(questoes)
    relatorio = gerar_relatorio_texto(quiz.respostas, indice)
    print(relatorio)

    # Salvar historico
    quiz.salvar_historico(indice)
    print("Historico salvo em data/user/historico.jsonl")
    return True


def mostrar_menu_principal() -> str:
    """Mostra o menu principal e retorna a escolha do usuario."""
    print("\n" + "=" * 50)
    print("ENEM-AGENT - Simulado de Estudos")
    print("=" * 50)
    print("1 - Fazer simulado por ano")
    print("2 - Fazer simulado por area")
    print("3 - Fazer simulado por ano e area")
    print("4 - Fazer simulado por nivel")
    print("5 - Fazer simulado por habilidade")
    print("6 - Ver estatisticas do banco de questoes")
    print("0 - Sair")
    print("=" * 50)
    return input("Escolha uma opcao: ").strip()


def mostrar_stats_banco() -> None:
    """Mostra estatisticas do banco de questoes."""
    print("\n=== Estatisticas do Banco de Questoes ===\n")
    total_geral = 0
    total_com_imagem = 0
    total_com_nivel = 0
    for caminho in sorted(PROCESSED_DIR.glob("questoes_*.json")):
        with open(caminho, encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
        ano = caminho.stem.replace("questoes_", "")
        total = len(dados)
        total_geral += total

        areas: dict[str, int] = {}
        for q in dados:
            area = q.get("area", "desconhecida")
            areas[area] = areas.get(area, 0) + 1
            if q.get("tem_imagem"):
                total_com_imagem += 1
            if q.get("nivel") not in (None, "nao_classificado"):
                total_com_nivel += 1

        print(f"Ano {ano}: {total} questoes")
        for area, contagem in sorted(areas.items()):
            print(f"  {area}: {contagem}")

    print(f"\nTotal geral: {total_geral} questoes")
    print(f"Com imagem: {total_com_imagem}")
    print(f"Com nivel classificado: {total_com_nivel}")


def executar_geracao(
    texto: str,
    area: str,
    assunto: str,
    quantidade: int,
    modelo: str | None,
    provider: str | None = None,
) -> None:
    """Gera, registra e deixa questoes pendentes para revisao humana."""
    if quantidade < 1:
        raise ValueError("quantidade deve ser maior que zero")

    cliente = LLMClient(modelo=modelo, provider=provider)
    for indice in range(1, quantidade + 1):
        resultado = cliente.gerar_questao(texto, area, assunto)
        cliente.salvar_historico(resultado)
        questao = resultado.get("questao")
        if questao is None:
            erro = sanitizar_para_terminal(resultado.get("erro"))
            print(f"{indice}/{quantidade}: falhou - {erro}")
            continue
        salvar_questao_gerada(questao)
        print(
            f"{indice}/{quantidade}: criada "
            f"{sanitizar_para_terminal(questao.get('id_questao'))} "
            "(pendente de verificacao)."
        )


def mostrar_questoes_geradas(apenas_pendentes: bool = False) -> None:
    """Lista as questoes geradas e seu estado de revisao."""
    questoes = listar_questoes_geradas()
    if apenas_pendentes:
        questoes = [questao for questao in questoes if questao.get("verificada") != "sim"]
    if not questoes:
        print("Nenhuma questao gerada encontrada.")
        return

    for questao in questoes:
        estado = "verificada" if questao.get("verificada") == "sim" else "pendente"
        identificador = sanitizar_para_terminal(questao.get("id_questao"))
        area = sanitizar_para_terminal(questao.get("area"))
        assunto = sanitizar_para_terminal(questao.get("assunto"))
        print(f"{identificador} | {estado} | {area} | {assunto}")


def _adicionar_argumentos_simulado(parser: argparse.ArgumentParser) -> None:
    """Adiciona os filtros compartilhados pelo comando de simulado."""
    parser.add_argument("--ano", type=int, help="Filtrar por ano")
    parser.add_argument("--area", type=str, help="Filtrar por area")
    parser.add_argument("--nivel", type=str, help="Filtrar por nivel")
    parser.add_argument("--habilidade", type=str, help="Filtrar por habilidade")
    parser.add_argument("--quantidade", type=int, help="Numero maximo de questoes")
    parser.add_argument("--com-figuras", action="store_true", help="Incluir questoes com figura")
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Usar as questoes de exemplo, sem baixar o banco oficial",
    )


def _executar_simulado_por_argumentos(args: argparse.Namespace) -> bool:
    """Executa o simulado a partir de argumentos ja processados."""
    return executar_simulado(
        ano=args.ano,
        area=args.area,
        nivel=args.nivel,
        habilidade=args.habilidade,
        quantidade=args.quantidade,
        com_figuras=args.com_figuras,
        demo=getattr(args, "demo", False),
    )


# ============================================================================
# Funcoes do ciclo completo (Fase 2)
# ============================================================================

def _executar_ciclo_geracao(topico: str, area: str, assunto: str, meta: int) -> Resultado:
    """Etapa 1 do ciclo: gera questoes validadas via orquestrador."""
    print(f"Iniciando ciclo para o topico: {topico}")
    print(f"Area: {area} | Assunto: {assunto} | Meta: {meta} questoes")
    print()

    resultado = orquestrar(
        topico=topico,
        area=area,
        assunto=assunto,
        meta_aprovadas=meta,
    )
    print(resultado.mensagem)
    print()

    if not resultado.sucesso:
        print("Ciclo interrompido: nao foi possivel atingir a meta de questoes aprovadas.")
        print("Relatorio parcial gravado no cofre.")
        raise SystemExit(1)

    return resultado


def _aprovar_questoes_para_simulado(questoes: list[dict]) -> list[dict]:
    """Etapa 2 do ciclo: marca questoes como aprovada_humana."""
    aprovadas = []
    for q in questoes:
        q["status"] = "aprovada_humana"
        q["verificada"] = "sim"
        salvar_questao_gerada(q)
        aprovadas.append(q)
    print(f"{len(aprovadas)} questao(oes) aprovada(s) para o simulado.")
    return aprovadas


def _montar_questoes_simulado(area: str, quantidade: int) -> list[dict]:
    """Etapa 3 do ciclo: carrega questoes oficiais e aprovadas para o simulado."""
    print()
    print("Montando simulado...")
    questoes = carregar_questoes_simulado(
        area=area,
        quantidade=quantidade,
        incluir_oficiais=True,
        incluir_geradas=True,
    )
    if not questoes:
        print("Nenhuma questao disponivel para o simulado.")
        raise SystemExit(1)

    print(f"{len(questoes)} questoes carregadas para o simulado.")
    return questoes


def _executar_simulado_ciclo(questoes: list[dict]) -> dict:
    """Etapa 4 do ciclo: roda o simulado interativo."""
    sessao_id = "ciclo-" + str(int(time.time()))
    resultado = aplicar_simulado(questoes, sessao_id=sessao_id)
    print()
    print(f"Simulado encerrado: {resultado['acertos']}/{resultado['total']} acertos ({resultado['percentual']}%)")
    return resultado


def _gerar_relatorio_ciclo(respostas: list[dict], questoes_por_id: dict, sessao_id: str) -> str:
    """Etapa 5 do ciclo: gera relatorio com recomendacao da IA."""
    print()
    print("Gerando relatorio com recomendacao da IA...")
    caminho = gerar_relatorio_simulado(
        respostas=respostas,
        questoes_por_id=questoes_por_id,
        sessao_id=sessao_id,
    )
    print(f"Relatorio gravado em: {caminho}")
    return caminho


def _executar_comando_ciclo(args: argparse.Namespace) -> None:
    """Executa o ciclo completo: gerar -> aprovar -> simular -> relatar."""
    # 1. GERAR
    resultado = _executar_ciclo_geracao(args.topico, args.area, args.assunto, args.meta)

    # 2. APROVAR
    aprovadas = _aprovar_questoes_para_simulado(resultado.questoes_aprovadas)

    # 3. MONTAR SIMULADO
    questoes_simulado = _montar_questoes_simulado(args.area, args.questoes_simulado)

    # 4. EXECUTAR SIMULADO
    resultado_simulado = _executar_simulado_ciclo(questoes_simulado)

    # 5. RELATORIO
    indice_questoes = {
        str(q.get("id_questao", i)): q for i, q in enumerate(questoes_simulado)
    }
    _gerar_relatorio_ciclo(
        respostas=resultado_simulado["respostas"],
        questoes_por_id=indice_questoes,
        sessao_id=resultado_simulado.get("sessao_id", ""),
    )
    print()
    print("Ciclo concluido com sucesso.")


def _criar_parser_comandos() -> argparse.ArgumentParser:
    """Cria a CLI de subcomandos documentada no README."""
    parser = argparse.ArgumentParser(description="enem-agent")
    subcomandos = parser.add_subparsers(dest="comando", required=True)

    simulado = subcomandos.add_parser("simulado", help="Aplicar um simulado")
    _adicionar_argumentos_simulado(simulado)

    gerar = subcomandos.add_parser("gerar", help="Gerar questoes com IA (Groq/Ollama)")
    gerar.add_argument("--area", required=True, help="Area de conhecimento")
    gerar.add_argument("--assunto", required=True, help="Assunto da questao")
    fonte = gerar.add_mutually_exclusive_group(required=True)
    fonte.add_argument("--texto", help="Texto-base da geracao")
    fonte.add_argument("--arquivo", help="Arquivo de texto-base")
    gerar.add_argument("--quantidade", type=int, default=1, help="Quantidade a gerar")
    gerar.add_argument("--modelo", help="Modelo a usar (Groq ou Ollama)")
    gerar.add_argument(
        "--provider",
        choices=("auto", "groq", "ollama"),
        default=None,
        help="Provedor de IA (padrao: auto, Groq se houver chave)",
    )

    verificar = subcomandos.add_parser("verificar", help="Aprovar questao para o simulado")
    verificar.add_argument("id_questao", help="Identificador da questao gerada")

    aprovar = subcomandos.add_parser("aprovar", help="Aprova questao gerada como aprovada_humana")
    aprovar.add_argument("id_questao", help="Identificador da questao gerada")

    ciclo = subcomandos.add_parser("ciclo", help="Roda o ciclo completo: gerar, validar, aprovar, simular, relatar")
    ciclo.add_argument("topico", help="Topico para gerar questoes")
    ciclo.add_argument("--area", default="Matematica", help="Area do conhecimento")
    ciclo.add_argument("--assunto", default="Geral", help="Assunto da questao")
    ciclo.add_argument("--meta", type=int, default=1, help="Numero de questoes aprovadas alvo")
    ciclo.add_argument("--questoes-simulado", type=int, default=5, help="Numero de questoes no simulado")

    geradas = subcomandos.add_parser("geradas", help="Listar questoes geradas")
    geradas.add_argument("--pendentes", action="store_true", help="Mostrar apenas pendentes")

    web = subcomandos.add_parser("web", help="Abrir a interface web local")
    web.add_argument("--port", type=int, default=5000, help="Porta do servidor (padrao: 5000)")
    web.add_argument(
        "--host",
        default="127.0.0.1",
        help="Endereco de escuta (padrao: 127.0.0.1, apenas local)",
    )
    web.add_argument(
        "--sem-navegador",
        action="store_true",
        help="Nao abrir o navegador automaticamente",
    )
    web.add_argument(
        "--demo",
        action="store_true",
        help="Abrir com as questoes de exemplo, sem baixar o banco oficial",
    )
    return parser


def main() -> None:
    """Executa o menu interativo ou um dos comandos da interface."""
    if len(sys.argv) > 1:
        # Mantem compatibilidade com o uso anterior: python -m src.cli --ano 2023
        if sys.argv[1].startswith("-") and sys.argv[1] not in ("-h", "--help"):
            parser_compatibilidade = argparse.ArgumentParser(description="Simulado ENEM direto")
            _adicionar_argumentos_simulado(parser_compatibilidade)
            executou = _executar_simulado_por_argumentos(
                parser_compatibilidade.parse_args()
            )
            if not executou:
                raise SystemExit(1)
            return

        parser = _criar_parser_comandos()
        args = parser.parse_args()
        if args.comando == "simulado":
            if not _executar_simulado_por_argumentos(args):
                raise SystemExit(1)
        elif args.comando == "gerar":
            if args.quantidade < 1:
                parser.error("--quantidade deve ser maior que zero")
            texto = Path(args.arquivo).read_text(encoding="utf-8") if args.arquivo else args.texto
            executar_geracao(
                texto,
                args.area,
                args.assunto,
                args.quantidade,
                args.modelo,
                args.provider,
            )
        elif args.comando == "verificar":
            questao = verificar_questao_gerada(args.id_questao)
            if questao is None:
                print(f"Questao nao encontrada: {args.id_questao}")
                raise SystemExit(1)
            print(f"Questao {args.id_questao} verificada e liberada para o simulado.")
        elif args.comando == "aprovar":
            questao = verificar_questao_gerada(args.id_questao)
            if questao is None:
                print(f"Questao nao encontrada: {args.id_questao}")
                raise SystemExit(1)
            questao["status"] = "aprovada_humana"
            questao["verificada"] = "sim"
            salvar_questao_gerada(questao)
            print(f"Questao {args.id_questao} aprovada como aprovada_humana e liberada para o simulado.")
        elif args.comando == "ciclo":
            _executar_comando_ciclo(args)
        elif args.comando == "geradas":
            mostrar_questoes_geradas(args.pendentes)
        elif args.comando == "web":
            from src.web import executar

            executar(
                host=args.host,
                port=args.port,
                abrir_navegador=not args.sem_navegador,
                demo=args.demo,
            )
        return

    # Menu interativo
    while True:
        escolha = mostrar_menu_principal()

        if escolha == "0":
            print("\nAte a proxima! Bons estudos.")
            break

        elif escolha == "1":
            anos = listar_anos_disponiveis()
            print("\nAnos disponiveis:")
            for i, ano in enumerate(anos, 1):
                print(f"  {i} - {ano}")
            try:
                opcao = int(input("Escolha o ano (numero): ")) - 1
                if 0 <= opcao < len(anos):
                    executar_simulado(ano=anos[opcao])
                else:
                    print("Opcao invalida.")
            except ValueError:
                print("Digite um numero valido.")

        elif escolha == "2":
            areas = listar_areas_disponiveis()
            print("\nAreas disponiveis:")
            for i, area in enumerate(areas, 1):
                print(f"  {i} - {area}")
            try:
                opcao = int(input("Escolha a area (numero): ")) - 1
                if 0 <= opcao < len(areas):
                    executar_simulado(area=areas[opcao])
                else:
                    print("Opcao invalida.")
            except ValueError:
                print("Digite um numero valido.")

        elif escolha == "3":
            anos = listar_anos_disponiveis()
            print("\nAnos disponiveis:")
            for i, ano in enumerate(anos, 1):
                print(f"  {i} - {ano}")
            try:
                opcao_ano = int(input("Escolha o ano (numero): ")) - 1
                if not (0 <= opcao_ano < len(anos)):
                    print("Opcao invalida.")
                    continue
                ano = anos[opcao_ano]

                areas = listar_areas_disponiveis(ano=ano)
                print("\nAreas disponiveis para este ano:")
                for i, area in enumerate(areas, 1):
                    print(f"  {i} - {area}")
                opcao_area = int(input("Escolha a area (numero): ")) - 1
                if not (0 <= opcao_area < len(areas)):
                    print("Opcao invalida.")
                    continue
                area = areas[opcao_area]

                executar_simulado(ano=ano, area=area)
            except ValueError:
                print("Digite um numero valido.")

        elif escolha == "4":
            niveis = listar_niveis_disponiveis()
            print("\nNiveis disponiveis:")
            for i, nivel in enumerate(niveis, 1):
                print(f"  {i} - {nivel}")
            try:
                opcao = int(input("Escolha o nivel (numero): ")) - 1
                if 0 <= opcao < len(niveis):
                    executar_simulado(nivel=niveis[opcao])
                else:
                    print("Opcao invalida.")
            except ValueError:
                print("Digite um numero valido.")

        elif escolha == "5":
            print("\nHabilidades disponiveis (apenas questoes com INEP ligado):")
            # Listar habilidades unicas de questoes com nivel classificado
            habilidades = set()
            for caminho in sorted(PROCESSED_DIR.glob("questoes_*.json")):
                with open(caminho, encoding="utf-8") as arquivo:
                    dados = json.load(arquivo)
                for q in dados:
                    hab = q.get("habilidade")
                    if hab and q.get("nivel") not in (None, "nao_classificado"):
                        habilidades.add(hab)
            habilidades_ordenadas = sorted(habilidades)
            if not habilidades_ordenadas:
                print("  Nenhuma habilidade disponivel (nenhum ano com ligacao INEP aprovada).")
                continue
            for i, hab in enumerate(habilidades_ordenadas, 1):
                print(f"  {i} - {hab}")
            try:
                opcao = int(input("Escolha a habilidade (numero): ")) - 1
                if 0 <= opcao < len(habilidades_ordenadas):
                    executar_simulado(habilidade=habilidades_ordenadas[opcao])
                else:
                    print("Opcao invalida.")
            except ValueError:
                print("Digite um numero valido.")

        elif escolha == "6":
            mostrar_stats_banco()

        else:
            print("Opcao invalida. Tente novamente.")


if __name__ == "__main__":
    configurar_saida_utf8()
    main()
