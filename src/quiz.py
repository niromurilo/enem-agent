"""Simulado do ENEM no terminal.

Este modulo e responsavel por:
- Carregar questoes do banco de dados JSON com filtros
- Apresentar questoes ao usuario no terminal (sem figuras por padrao)
- Receber resposta A-E, registrar chute e medir tempo
- Registrar tipo de erro (6 tipos: conhecimento, interpretacao, calculo,
  estrategia, desatencao, tempo)
- Gravar historico em data/user/historico.jsonl
- Gerar relatorio de desempenho da sessao
"""

from __future__ import annotations

import json
import re
import time
from datetime import datetime
from pathlib import Path

from src.config import DATA_DIR, PROCESSED_DIR, USER_DIR
from src.texto import normalizar_texto, sanitizar_para_terminal

HISTORICO_DIR = USER_DIR
HISTORICO_FILE = HISTORICO_DIR / "historico.jsonl"
QUESTOES_GERADAS_FILE = HISTORICO_DIR / "questoes_geradas.json"
DEMO_FILE = DATA_DIR / "exemplo.json"
DEMO_ANO = 2026

TIPOS_ERRO = {
    "1": "conhecimento",
    "2": "interpretacao",
    "3": "calculo",
    "4": "estrategia",
    "5": "desatencao",
    "6": "tempo",
}


def _carregar_demonstracao() -> list[dict]:
    """Carrega as questoes de exemplo usadas no modo demonstracao.

    O arquivo versionado usa os mesmos campos do banco oficial, mas guarda a
    dificuldade em ``dificuldade`` e nao tem ano. A normalizacao abaixo deixa
    as tres questoes compativeis com filtros, relatorio e interface web.
    """
    if not DEMO_FILE.exists():
        raise ValueError(
            "Arquivo de demonstracao ausente: data/exemplo.json"
        )
    with open(DEMO_FILE, encoding="utf-8") as arquivo:
        dados = json.load(arquivo)
    if not isinstance(dados, list) or not dados:
        raise ValueError("data/exemplo.json deve conter uma lista de questoes")

    questoes = []
    for original in dados:
        questao = dict(original)
        questao["ano"] = int(questao.get("ano") or DEMO_ANO)
        questao["nivel"] = questao.get("nivel") or questao.get("dificuldade")
        questao["tem_imagem"] = bool(questao.get("tem_imagem", False))
        questao["origem"] = "demonstracao"
        questoes.append(questao)
    return questoes


def _conjuntos_processados(demo: bool = False) -> list[tuple[int, list[dict]]]:
    """Le o banco oficial ou o conjunto de demonstracao."""
    if demo:
        return [(DEMO_ANO, _carregar_demonstracao())]

    conjuntos: list[tuple[int, list[dict]]] = []
    for caminho in sorted(PROCESSED_DIR.glob("questoes_*.json")):
        try:
            ano = int(caminho.stem.replace("questoes_", ""))
        except ValueError:
            continue
        with open(caminho, encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
        if isinstance(dados, list):
            conjuntos.append((ano, dados))
    return conjuntos


def _questoes_geradas_verificadas() -> list[dict]:
    """Le as questoes de IA aprovadas que entram no simulado."""
    if not QUESTOES_GERADAS_FILE.exists():
        return []
    with open(QUESTOES_GERADAS_FILE, encoding="utf-8") as arquivo:
        dados = json.load(arquivo)
    if not isinstance(dados, list):
        raise ValueError("questoes_geradas.json deve conter uma lista de questoes")
    return [questao for questao in dados if questao.get("verificada") == "sim"]


def _conjuntos_para_contagem(demo: bool = False) -> list[list[dict]]:
    """Conjuntos usados por carregar_questoes e pelas contagens da interface.

    Inclui as questoes geradas aprovadas para que os numeros exibidos no
    formulario sejam os mesmos numeros que o simulado realmente entrega.
    """
    conjuntos = [dados for _, dados in _conjuntos_processados(demo)]
    if not demo:
        geradas = _questoes_geradas_verificadas()
        if geradas:
            conjuntos.append(geradas)
    return conjuntos


def _questao_utilizavel(questao: dict, com_figuras: bool) -> bool:
    """Indica se a questao pode entrar no simulado com a preferencia atual."""
    if not all(questao.get(f"alternativa_{letra}") for letra in "abcde"):
        return False
    return com_figuras or not questao.get("tem_imagem")


def carregar_questoes(
    ano: int | None = None,
    area: str | None = None,
    nivel: str | None = None,
    habilidade: str | None = None,
    quantidade: int | None = None,
    com_figuras: bool = False,
    demo: bool = False,
) -> list[dict]:
    """Carrega questoes oficiais e geradas revisadas com filtros opcionais."""
    questoes: list[dict] = []

    for conjunto in _conjuntos_para_contagem(demo):
        for questao in conjunto:
            if ano is not None and questao.get("ano") != ano:
                continue
            if area is not None and normalizar_texto(
                questao.get("area", "")
            ) != normalizar_texto(area):
                continue
            if nivel is not None:
                nivel_questao = questao.get("nivel")
                if nivel == "nao_classificado":
                    if nivel_questao not in (None, "", "nao_classificado"):
                        continue
                elif nivel_questao != nivel:
                    continue
            if habilidade is not None and questao.get("habilidade") != habilidade:
                continue
            if not _questao_utilizavel(questao, com_figuras):
                continue
            questoes.append(questao)

    if quantidade is not None:
        questoes = questoes[:quantidade]

    return questoes


def _nivel_corresponde(nivel_questao: object, filtro: str) -> bool:
    """Aplica o filtro de nivel com o mesmo criterio do simulado."""
    if filtro == "nao_classificado":
        return nivel_questao in (None, "", "nao_classificado")
    return nivel_questao == filtro


def _questao_contem(questao: dict, termo: str) -> bool:
    """Busca o termo normalizado no enunciado e nas cinco alternativas."""
    campos = [questao.get("enunciado")]
    campos.extend(questao.get(f"alternativa_{letra}") for letra in "abcde")
    return any(termo in normalizar_texto(str(campo or "")) for campo in campos)


def _resumo_questao(questao: dict, limite: int = 240) -> str:
    """Prepara um resumo curto do enunciado para a lista do banco."""
    texto = str(questao.get("enunciado") or questao.get("comando_questao") or "")
    texto = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", texto)
    texto = " ".join(texto.replace("**", "").split())
    if len(texto) > limite:
        texto = texto[: limite - 1].rstrip() + "…"
    return texto or "Questão sem enunciado."


def buscar_questoes(
    texto: str = "",
    ano: int | None = None,
    area: str | None = None,
    nivel: str | None = None,
    pagina: int = 1,
    por_pagina: int = 20,
    demo: bool = False,
) -> dict:
    """Busca questoes para navegacao, sem alterar o banco.

    A busca ignora acentos e caixa no enunciado e nas alternativas. O
    resultado e paginado e a pagina pedida e ajustada para o intervalo
    valido, de modo que uma URL antiga ou invalida nunca quebra a pagina.
    """
    termo = normalizar_texto(str(texto or "").strip())
    area_normalizada = normalizar_texto(area) if area else None
    por_pagina = max(1, min(int(por_pagina), 100))

    encontradas: list[dict] = []
    for conjunto in _conjuntos_para_contagem(demo):
        for questao in conjunto:
            if not _questao_utilizavel(questao, com_figuras=True):
                continue
            if ano is not None and questao.get("ano") != ano:
                continue
            if area_normalizada is not None and normalizar_texto(
                str(questao.get("area") or "Área não informada")
            ) != area_normalizada:
                continue
            if nivel is not None and not _nivel_corresponde(
                questao.get("nivel"), nivel
            ):
                continue
            if termo and not _questao_contem(questao, termo):
                continue
            encontradas.append(questao)

    total = len(encontradas)
    total_paginas = max(1, (total + por_pagina - 1) // por_pagina)
    pagina = max(1, min(int(pagina), total_paginas))
    inicio = (pagina - 1) * por_pagina
    itens = [
        {**questao, "resumo": _resumo_questao(questao)}
        for questao in encontradas[inicio : inicio + por_pagina]
    ]

    return {
        "total": total,
        "itens": itens,
        "pagina": pagina,
        "por_pagina": por_pagina,
        "total_paginas": total_paginas,
    }


def listar_anos_disponiveis(demo: bool = False) -> list[int]:
    """Lista todos os anos com dados processados."""
    return sorted(ano for ano, _ in _conjuntos_processados(demo))


def listar_areas_disponiveis(ano: int | None = None, demo: bool = False) -> list[str]:
    """Lista todas as areas disponiveis, opcionalmente filtradas por ano."""
    areas = set()
    for ano_conjunto, dados in _conjuntos_processados(demo):
        if ano is not None and ano_conjunto != ano:
            continue
        for questao in dados:
            area = questao.get("area")
            if area:
                areas.add(area)
    return sorted(areas)


def listar_niveis_disponiveis(demo: bool = False) -> list[str]:
    """Lista todos os niveis disponiveis nas questoes."""
    niveis = set()
    for _, dados in _conjuntos_processados(demo):
        for questao in dados:
            nivel = questao.get("nivel")
            if nivel:
                niveis.add(nivel)
    return sorted(niveis)


def ordenar_codigo_habilidade(codigo: str) -> tuple[int, int | str]:
    """Ordena H2 antes de H10 sem quebrar codigos nao numericos."""
    try:
        return (0, int(codigo))
    except (TypeError, ValueError):
        return (1, str(codigo))


def listar_habilidades_disponiveis(
    ano: int | None = None,
    area: str | None = None,
    demo: bool = False,
    com_figuras: bool = False,
) -> list[dict]:
    """Lista habilidades do INEP com area, quantidade e anos de origem.

    O codigo da habilidade (H1, H2, ...) se repete entre areas, por isso a
    area faz parte da chave. A interface web usa esses dados para montar o
    filtro sem misturar, por exemplo, Humanas H1 com Natureza H1.

    A contagem considera apenas questoes que o simulado consegue entregar
    com a preferencia atual de figuras. Assim, o numero exibido no filtro
    e o mesmo numero retornado ao seleciona-lo.
    """
    habilidades: dict[tuple[str, str], dict] = {}
    for conjunto in _conjuntos_para_contagem(demo):
        for questao in conjunto:
            codigo = questao.get("habilidade")
            if not codigo:
                continue
            if ano is not None and questao.get("ano") != ano:
                continue
            area_questao = str(questao.get("area") or "Área não informada")
            if area is not None and normalizar_texto(area_questao) != normalizar_texto(area):
                continue
            if not _questao_utilizavel(questao, com_figuras):
                continue
            chave = (area_questao, str(codigo))
            item = habilidades.setdefault(
                chave,
                {"codigo": str(codigo), "area": area_questao, "total": 0, "anos": set()},
            )
            item["total"] += 1
            if questao.get("ano") is not None:
                item["anos"].add(int(questao["ano"]))

    return [
        {
            "codigo": item["codigo"],
            "area": item["area"],
            "total": item["total"],
            "anos": sorted(item["anos"]),
        }
        for item in sorted(
            habilidades.values(),
            key=lambda valor: (
                valor["area"],
                ordenar_codigo_habilidade(valor["codigo"]),
            ),
        )
    ]


def estatisticas_filtros(
    demo: bool = False,
    com_figuras: bool = False,
) -> dict:
    """Conta apenas as questoes disponiveis para o filtro informado.

    Diferente de :func:`estatisticas_banco`, esta funcao aplica as mesmas
    regras de :func:`carregar_questoes`: alternativas completas e, por
    padrao, nenhuma questao com figura. E a fonte das contagens exibidas no
    formulario de novo simulado.
    """
    anos: dict[int, int] = {}
    areas: dict[str, int] = {}
    niveis: dict[str, int] = {
        "facil": 0,
        "medio": 0,
        "dificil": 0,
        "nao_classificado": 0,
    }
    habilidades_por_area: dict[str, int] = {}
    total = 0

    for conjunto in _conjuntos_para_contagem(demo):
        for questao in conjunto:
            if not _questao_utilizavel(questao, com_figuras):
                continue
            total += 1

            ano_questao = questao.get("ano")
            if ano_questao is not None:
                try:
                    ano_int = int(ano_questao)
                except (TypeError, ValueError):
                    pass
                else:
                    anos[ano_int] = anos.get(ano_int, 0) + 1

            area = str(questao.get("area") or "Área não informada")
            areas[area] = areas.get(area, 0) + 1

            nivel = questao.get("nivel")
            if nivel in ("facil", "medio", "dificil"):
                niveis[nivel] += 1
            else:
                niveis["nao_classificado"] += 1

            if questao.get("habilidade"):
                habilidades_por_area[area] = habilidades_por_area.get(area, 0) + 1

    return {
        "total": total,
        "anos": dict(sorted(anos.items())),
        "areas": dict(sorted(areas.items(), key=lambda item: item[0])),
        "niveis": niveis,
        "habilidades_por_area": dict(
            sorted(habilidades_por_area.items(), key=lambda item: item[0])
        ),
    }


def estatisticas_banco(demo: bool = False) -> dict:
    """Resume o banco local de questoes para a interface web.

    Le os mesmos conjuntos de :func:`carregar_questoes` (processados e
    geradas aprovadas) ou o conjunto de demonstracao. O resultado nao inclui
    textos de questoes, somente contagens agregadas. ``total`` conta apenas
    questoes com as cinco alternativas; ``total_bruto`` preserva o numero de
    registros lidos.
    """
    anos: dict[int, int] = {}
    areas: dict[str, int] = {}
    niveis: dict[str, int] = {
        "facil": 0,
        "medio": 0,
        "dificil": 0,
        "nao_classificado": 0,
    }
    habilidades_por_area: dict[str, int] = {}
    total = 0
    total_bruto = 0
    sem_alternativas = 0
    com_nivel = 0
    com_habilidade = 0
    com_imagem = 0

    for conjunto in _conjuntos_para_contagem(demo):
        total_bruto += len(conjunto)

        for questao in conjunto:
            if not _questao_utilizavel(questao, com_figuras=True):
                sem_alternativas += 1
                continue

            total += 1
            ano_questao = questao.get("ano")
            if ano_questao is not None:
                try:
                    ano_int = int(ano_questao)
                except (TypeError, ValueError):
                    pass
                else:
                    anos[ano_int] = anos.get(ano_int, 0) + 1

            area = str(questao.get("area") or "Área não informada")
            areas[area] = areas.get(area, 0) + 1

            nivel = questao.get("nivel")
            if nivel in ("facil", "medio", "dificil"):
                niveis[nivel] += 1
                com_nivel += 1
            else:
                niveis["nao_classificado"] += 1

            if questao.get("habilidade"):
                com_habilidade += 1
                habilidades_por_area[area] = habilidades_por_area.get(area, 0) + 1
            if questao.get("tem_imagem"):
                com_imagem += 1

    return {
        "total": total,
        "total_bruto": total_bruto,
        "sem_alternativas": sem_alternativas,
        "anos": dict(sorted(anos.items())),
        "areas": dict(sorted(areas.items(), key=lambda item: item[0])),
        "niveis": niveis,
        "habilidades_por_area": dict(
            sorted(habilidades_por_area.items(), key=lambda item: item[0])
        ),
        "com_nivel": com_nivel,
        "com_habilidade": com_habilidade,
        "com_imagem": com_imagem,
    }



class Quiz:
    """Aplica um simulado e registra as respostas do usuario."""

    def __init__(self, questoes: list[dict]) -> None:
        self.questoes = questoes
        self.respostas: list[dict] = []
        self.indice_atual = 0

    @classmethod
    def from_respostas(
        cls, questoes: list[dict], respostas: list[dict]
    ) -> Quiz:
        """Reconstroi um simulado a partir de respostas ja registradas."""
        quiz = cls(questoes)
        quiz.respostas = [dict(resposta) for resposta in respostas]
        quiz.indice_atual = len(respostas)
        return quiz

    def total_questoes_disponiveis(self) -> int:
        """Retorna o total de questoes carregadas."""
        return len(self.questoes)

    def proxima_questao(self) -> dict | None:
        """Retorna a proxima questao ou None se nao houver mais."""
        if self.indice_atual >= len(self.questoes):
            return None
        questao = self.questoes[self.indice_atual]
        self.indice_atual += 1
        return questao

    def registrar_resposta(
        self,
        id_questao: str,
        resposta_usuario: str,
        gabarito: str,
        tipo_erro: str | None = None,
        tempo_s: float | None = None,
        chute: bool = False,
    ) -> None:
        """Registra uma resposta do usuario no simulado."""
        acertou = resposta_usuario.upper() == gabarito.upper()
        self.respostas.append(
            {
                "id_questao": id_questao,
                "resposta_usuario": resposta_usuario.upper(),
                "gabarito": gabarito.upper(),
                "acertou": acertou,
                "tipo_erro": tipo_erro if not acertou else None,
                "tempo_s": tempo_s,
                "chute": chute,
            }
        )

    def salvar_historico(
        self,
        questoes_por_id: dict[str, dict],
        caminho: Path | None = None,
        sessao_id: str | None = None,
    ) -> None:
        """Grava o historico de respostas em data/user/historico.jsonl."""
        caminho = caminho or HISTORICO_FILE
        caminho.parent.mkdir(parents=True, exist_ok=True)
        agora = datetime.now().isoformat()

        with open(caminho, "a", encoding="utf-8") as arquivo:
            for resposta in self.respostas:
                questao = questoes_por_id.get(resposta["id_questao"], {})
                registro = {
                    "data": agora,
                    "sessao_id": sessao_id,
                    "id_questao": resposta["id_questao"],
                    "ano": questao.get("ano"),
                    "area": questao.get("area"),
                    "nivel": questao.get("nivel"),
                    "habilidade": questao.get("habilidade"),
                    "resposta": resposta["resposta_usuario"],
                    "correto": resposta["acertou"],
                    "tempo_s": resposta["tempo_s"],
                    "chute": resposta["chute"],
                    "tipo_erro": resposta["tipo_erro"],
                }
                arquivo.write(json.dumps(registro, ensure_ascii=False) + "\n")

    def calcular_acertos(self) -> int:
        """Retorna o numero total de acertos."""
        return sum(1 for resposta in self.respostas if resposta["acertou"])

    def total_respondidas(self) -> int:
        """Retorna o total de questoes respondidas."""
        return len(self.respostas)

    def percentual_acertos(self) -> float:
        """Retorna o percentual de acertos (0 a 100)."""
        if self.total_respondidas() == 0:
            return 0.0
        return (self.calcular_acertos() / self.total_respondidas()) * 100

    def tempo_medio(self) -> float:
        """Retorna o tempo medio de resposta em segundos."""
        tempos = [
            r["tempo_s"] for r in self.respostas if r["tempo_s"] is not None
        ]
        if not tempos:
            return 0.0
        return sum(tempos) / len(tempos)


def escolher_tipo_erro() -> str:
    """Mostra menu de tipos de erro e retorna a escolha do usuario."""
    print("\nQual foi o tipo de erro?")
    for chave, descricao in TIPOS_ERRO.items():
        print(f"  {chave} - {descricao}")
    while True:
        escolha = input("Escolha (1-6): ").strip()
        if escolha in TIPOS_ERRO:
            return TIPOS_ERRO[escolha]
        print("Opcao invalida. Tente novamente.")


def ler_resposta() -> tuple:
    """Le a resposta do usuario (A-E), rejeitando letra invalida."""
    while True:
        resposta = input("Sua resposta (A-E): ").strip().upper()
        if resposta in ["A", "B", "C", "D", "E"]:
            return resposta, False
        print("Opcao invalida. Digite apenas A, B, C, D ou E.")


def aplicar_simulado(
    questoes: list[dict], niveis_disponiveis: bool = False
) -> Quiz:
    """Executa o simulado interativo no terminal."""
    if not questoes:
        print("Nenhuma questao encontrada com os filtros informados.")
        return Quiz([])

    if not niveis_disponiveis:
        tem_nivel = any(
            q.get("nivel") not in (None, "nao_classificado") for q in questoes
        )
        if not tem_nivel:
            print("\nAviso: nao ha classificacao de nivel "
                  "(facil/medio/dificil) disponivel.")
            print("O simulado sera aplicado por area e ano.\n")

    quiz = Quiz(questoes)

    while True:
        questao = quiz.proxima_questao()
        if questao is None:
            break

        print("\n" + "=" * 60)
        print("Questao " + sanitizar_para_terminal(questao.get("numero", "?")))
        print(
            "Ano: "
            + sanitizar_para_terminal(questao.get("ano", "?"))
            + " | Area: "
            + sanitizar_para_terminal(questao.get("area", "?"))
        )
        if questao.get("nivel"):
            print("Nivel: " + sanitizar_para_terminal(questao["nivel"]))
        print("=" * 60)
        print(sanitizar_para_terminal(questao.get("enunciado", "(sem enunciado)")))
        print()

        for letra in ["a", "b", "c", "d", "e"]:
            texto = sanitizar_para_terminal(questao.get("alternativa_" + letra, ""))
            if texto:
                print(letra.upper() + " " + texto)

        if questao.get("tem_imagem") and questao.get("imagens"):
            print("\n[Figura(s):]")
            for img in questao["imagens"]:
                print("  " + sanitizar_para_terminal(img))

        print()
        inicio = time.time()
        resposta, _ = ler_resposta()
        fim = time.time()
        tempo_s = round(fim - inicio, 2)

        gabarito = questao.get("gabarito", "").upper()
        acertou = resposta == gabarito

        if acertou:
            print("\nCorreto!")
            quiz.registrar_resposta(
                id_questao=questao["id_questao"],
                resposta_usuario=resposta,
                gabarito=gabarito,
                tempo_s=tempo_s,
            )
        else:
            print("\nErrado. O gabarito e a alternativa " + gabarito + ".")
            explicacao = sanitizar_para_terminal(questao.get("explicacao", ""))
            if explicacao:
                print("Explicacao: " + explicacao)
            tipo_erro = escolher_tipo_erro()
            quiz.registrar_resposta(
                id_questao=questao["id_questao"],
                resposta_usuario=resposta,
                gabarito=gabarito,
                tipo_erro=tipo_erro,
                tempo_s=tempo_s,
            )

    return quiz


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Simulado ENEM")
    parser.add_argument("--ano", type=int, help="Filtrar por ano")
    parser.add_argument("--area", type=str, help="Filtrar por area")
    parser.add_argument("--nivel", type=str, help="Filtrar por nivel")
    parser.add_argument("--habilidade", type=str, help="Filtrar por habilidade")
    parser.add_argument("--quantidade", type=int,
                        help="Numero maximo de questoes")
    parser.add_argument("--com-figuras", action="store_true",
                        help="Incluir questoes com figura")
    args = parser.parse_args()

    questoes = carregar_questoes(
        ano=args.ano,
        area=args.area,
        nivel=args.nivel,
        habilidade=args.habilidade,
        quantidade=args.quantidade,
        com_figuras=args.com_figuras,
    )
    quiz = aplicar_simulado(questoes)
    print("\n" + "=" * 60)
    print("SIMULADO ENCERRADO")
    print("Acertos: " + str(quiz.calcular_acertos()) +
          "/" + str(quiz.total_respondidas()))
    print("Percentual: " + format(quiz.percentual_acertos(), ".1f") + "%")
    print("Tempo medio: " + format(quiz.tempo_medio(), ".2f") + "s")
