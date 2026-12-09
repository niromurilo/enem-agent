"""Mede acerto de gabarito dos modelos em questoes oficiais do ENEM.

Diferente de ``benchmark_geracao.py`` (que mede JSON valido e latencia), este
script responde a pergunta que importa para a qualidade: quantas questoes o
modelo acerta de fato?

A amostra usa apenas questoes oficiais sem imagem, com as cinco alternativas
completas e gabarito. A selecao e deterministica por ``--seed`` e o resultado
traz intervalo de confianca de Wilson, quebra por area/ano e os erros
individuais.

Uso:
    python evals/avaliar_acerto.py --provider ollama --modelo qwen3:8b --quantidade 20
    python evals/avaliar_acerto.py --provider ollama --modelo qwen3:8b --quantidade 20 --embaralhar
    python evals/avaliar_acerto.py --provider openrouter --modelo nvidia/nemotron-3-ultra-550b-a55b:free --quantidade 20

Os resultados ficam em ``evals/acerto/``. O JSONL e gravado a cada questao,
entao uma execucao interrompida continua de onde parou.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import re
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.llm_client import LLMClient
from src.quiz import carregar_questoes
from src.texto import normalizar_texto, redigir_segredos, sanitizar_para_terminal

EVALS_DIR = Path(__file__).resolve().parent
SAIDA_DIR = EVALS_DIR / "acerto"
LETRAS = ("A", "B", "C", "D", "E")
AREAS = ("Matematica", "Linguagens", "Natureza", "Humanas")
PROVIDERS = ("auto", "groq", "openrouter", "ollama")

SISTEMA = (
    "Voce e um professor especialista em ENEM. Resolva a questao e escolha a "
    "unica alternativa correta. Nao explique, nao mostre raciocinio e nao "
    "repita as alternativas. Responda somente com uma letra: A, B, C, D ou E."
)


def _pct(valor: float) -> str:
    """Formata uma fracao como porcentagem no padrao brasileiro."""
    return f"{valor * 100:.1f}%".replace(".", ",")


def _slug(valor: object) -> str:
    """Transforma um nome de modelo/provedor em nome de arquivo seguro."""
    if valor is None:
        return "modelo"
    texto = re.sub(r"[^A-Za-z0-9._-]+", "-", str(valor)).strip("-")
    return texto or "modelo"


def _formatar_alternativas(alternativas: dict[str, str]) -> str:
    return "\n".join(f"{letra}) {alternativas[letra]}" for letra in LETRAS)


def montar_prompt(
    questao: dict[str, Any],
    alternativas: dict[str, str],
    *,
    pedir_apenas_letra: bool = True,
) -> str:
    """Monta o prompt de resolucao com enunciado, comando e alternativas."""
    partes = [
        f"Area: {questao.get('area') or 'nao informada'}",
        f"Ano: {questao.get('ano') or 'nao informado'}",
        "",
    ]
    enunciado = str(questao.get("enunciado") or "").strip()
    comando = str(questao.get("comando_questao") or "").strip()
    if enunciado:
        partes.append(enunciado)
    if comando and comando not in enunciado:
        partes.extend(["", comando])
    instrucao = (
        "Responda apenas com a letra da alternativa correta."
        if pedir_apenas_letra
        else "Siga o formato de saída pedido nas instruções do sistema."
    )
    partes.extend(
        [
            "",
            _formatar_alternativas(alternativas),
            "",
            instrucao,
        ]
    )
    return "\n".join(partes).strip()


def extrair_letra(
    resposta: str | None, alternativas: dict[str, str] | None = None
) -> str | None:
    """Extrai a letra escolhida de uma resposta livre do modelo.

    Aceita ``C``, ``(C)``, ``C) ...``, ``Alternativa C``, ``Letra C``,
    ``Resposta: C`` e o texto integral de uma alternativa. Quando a resposta
    e ambigua, devolve ``None`` em vez de chutar.
    """
    if not resposta:
        return None

    texto = re.sub(
        r"<think\b[^>]*>.*?</think\s*>",
        "",
        resposta,
        flags=re.DOTALL | re.IGNORECASE,
    )
    texto = re.sub(r"</?think\b[^>]*>", "", texto, flags=re.IGNORECASE)
    texto = re.sub(r"```(?:json)?", "", texto).replace("```", "")
    texto = re.sub(r"\*\*|__", "", texto)
    texto = re.sub(r"(?m)^\s*#+\s*", "", texto)
    texto = texto.strip()
    if not texto:
        return None

    # 1. Resposta que e so a letra: "C", "(C)", "C.".
    achado = re.fullmatch(r"\s*\(?\s*([A-Ea-e])\s*\)?\s*[.)\-:]?\s*", texto)
    if achado:
        return achado.group(1).upper()

    # Alguns modelos respondem a letra na primeira linha e explicam depois.
    primeira_linha = texto.splitlines()[0].strip()
    achado = re.fullmatch(
        r"\s*\(?\s*([A-Ea-e])\s*\)?\s*[.)\-:]?\s*", primeira_linha
    )
    if achado:
        return achado.group(1).upper()

    # 2. Resposta que comeca com a letra e um delimitador: "C) ...".
    achado = re.match(r"^\s*\(?\s*([A-Ea-e])\s*\)?\s*[.)\-:]\s+", texto)
    if achado:
        return achado.group(1).upper()

    # 3. Frases explicativas: prioriza "resposta", depois "letra" e "alternativa".
    padroes = (
        r"\bresposta(?:\s+correta)?\s*(?:[eé]|:|-)?\s*(?:a\s+)?"
        r"(?:alternativa\s+|letra\s+)?\(?\s*([A-Ea-e])\b",
        r"\bletra\s*(?:correta\s*)?[:\-]?\s*\(?\s*([A-Ea-e])\b",
        r"\b(?:alternativa|op[çc][aã]o)\s*(?:correta|escolhida)?\s*"
        r"(?:[eé]|:|-)?\s*(?:a\s+)?(?:letra\s+)?\(?\s*([A-Ea-e])\b",
    )
    for padrao in padroes:
        achado = re.search(padrao, texto, flags=re.IGNORECASE)
        if achado:
            return achado.group(1).upper()

    # 4. Letra entre parenteses em qualquer posicao.
    achado = re.search(r"\(\s*([A-Ea-e])\s*\)", texto)
    if achado:
        return achado.group(1).upper()

    # 5. O modelo repetiu o texto integral de uma alternativa.
    if alternativas:
        normalizado = normalizar_texto(texto)
        iguais = [
            letra
            for letra, texto_alternativa in alternativas.items()
            if normalizar_texto(texto_alternativa) == normalizado
        ]
        if len(iguais) == 1:
            return iguais[0]

    # 6. Ultimo recurso: resposta curta com exatamente uma letra maiuscula
    # isolada (ex.: "Eu escolho A"). Evita tratar o artigo "A" de uma frase
    # longa como resposta.
    letras = set(re.findall(r"\b[A-E]\b", texto))
    if len(texto) <= 30 and len(letras) == 1:
        return letras.pop()
    return None


def embaralhar_alternativas(
    questao: dict[str, Any], seed: int
) -> tuple[dict[str, str], str]:
    """Embaralha as alternativas e remapeia o gabarito.

    Serve para diferenciar resolucao real de memorizacao do gabarito oficial:
    se o acerto cair muito com as alternativas embaralhadas, o modelo pode
    estar reconhecendo a questao em vez de resolve-la.
    """
    originais = {
        letra: str(questao.get(f"alternativa_{letra.lower()}") or "")
        for letra in LETRAS
    }
    ordem = list(LETRAS)
    random.Random(f"{seed}:{questao.get('id_questao', '')}").shuffle(ordem)
    novas = {
        nova: originais[antiga] for nova, antiga in zip(LETRAS, ordem, strict=True)
    }

    gabarito = str(questao.get("gabarito") or "").strip().upper()
    novo_gabarito = next(
        (
            nova
            for nova, antiga in zip(LETRAS, ordem, strict=True)
            if antiga == gabarito
        ),
        None,
    )
    if novo_gabarito is None:
        raise ValueError(
            f"Questao {questao.get('id_questao')} com gabarito invalido: {gabarito!r}"
        )
    return novas, novo_gabarito


def selecionar_questoes(
    questoes: list[dict[str, Any]], quantidade: int, seed: int
) -> list[dict[str, Any]]:
    """Seleciona uma amostra determinística balanceada por área.

    A amostra alterna entre as áreas para não concentrar todas as questões em
    uma única disciplina. Com 20 questões, por exemplo, ficam 5 por área (a
    diferença de tamanho entre as áreas do banco é pequena).
    """
    if quantidade < 1:
        raise ValueError("quantidade deve ser pelo menos 1")
    if quantidade >= len(questoes):
        selecionadas = list(questoes)
    else:
        rng = random.Random(seed)
        grupos: dict[str, list[dict[str, Any]]] = {}
        for questao in questoes:
            area = str(questao.get("area") or "nao informada")
            grupos.setdefault(area, []).append(questao)
        for grupo in grupos.values():
            rng.shuffle(grupo)

        areas = sorted(grupos)
        selecionadas = []
        indice = 0
        while len(selecionadas) < quantidade:
            grupo = grupos[areas[indice % len(areas)]]
            if grupo:
                selecionadas.append(grupo.pop())
            indice += 1
            if not any(grupos.values()):
                break

    return sorted(
        selecionadas,
        key=lambda q: (
            int(q.get("ano") or 0),
            int(q.get("numero") or 0),
            str(q.get("id_questao") or ""),
        ),
    )


def carregar_oficiais(
    area: str | None = None, ano: int | None = None
) -> list[dict[str, Any]]:
    """Carrega questoes oficiais sem imagem, com alternativas e gabarito."""
    questoes = carregar_questoes(area=area, ano=ano, com_figuras=False)
    validas: list[dict[str, Any]] = []
    for original in questoes:
        if original.get("origem") != "oficial":
            continue
        questao = dict(original)
        questao["gabarito"] = str(questao.get("gabarito") or "").strip().upper()
        if questao["gabarito"] not in LETRAS:
            continue
        validas.append(questao)
    return validas


def _wilson(acertos: int, total: int, z: float = 1.96) -> tuple[float, float]:
    """Intervalo de confianca de Wilson para uma proporcao."""
    if total <= 0:
        return 0.0, 0.0
    proporcao = acertos / total
    denominador = 1 + z * z / total
    centro = (proporcao + z * z / (2 * total)) / denominador
    margem = (
        z
        * math.sqrt(
            proporcao * (1 - proporcao) / total + z * z / (4 * total * total)
        )
        / denominador
    )
    return max(0.0, centro - margem), min(1.0, centro + margem)


def _percentil(valores: list[float], percentual: float) -> float:
    if not valores:
        return 0.0
    ordenados = sorted(valores)
    indice = min(
        len(ordenados) - 1,
        max(0, math.ceil(percentual / 100 * len(ordenados)) - 1),
    )
    return ordenados[indice]


def agregar(registros: list[dict[str, Any]]) -> dict[str, Any]:
    """Resume acertos, respostas, latencia e recortes por area/ano."""
    total = len(registros)
    acertos = sum(1 for registro in registros if registro.get("correto"))
    falhas = sum(1 for registro in registros if registro.get("erro"))
    sem_letra = sum(
        1
        for registro in registros
        if not registro.get("erro") and not registro.get("letra")
    )
    respondidas = total - falhas - sem_letra
    tempos = [
        float(registro["tempo_s"])
        for registro in registros
        if isinstance(registro.get("tempo_s"), (int, float))
        and float(registro["tempo_s"]) > 0
    ]
    limite_inferior, limite_superior = _wilson(acertos, total)

    por_area: dict[str, dict[str, Any]] = {}
    por_ano: dict[str, dict[str, Any]] = {}
    for registro in registros:
        for chave, destino in (
            (str(registro.get("area") or "nao informada"), por_area),
            (str(registro.get("ano") or "nao informado"), por_ano),
        ):
            bucket = destino.setdefault(
                chave,
                {"total": 0, "acertos": 0, "falhas": 0, "sem_letra": 0},
            )
            bucket["total"] += 1
            if registro.get("correto"):
                bucket["acertos"] += 1
            if registro.get("erro"):
                bucket["falhas"] += 1
            elif not registro.get("letra"):
                bucket["sem_letra"] += 1

    for bucket in [*por_area.values(), *por_ano.values()]:
        bucket["acuracia"] = (
            bucket["acertos"] / bucket["total"] if bucket["total"] else 0.0
        )
        bucket["acuracia_respondidas"] = (
            bucket["acertos"] / (bucket["total"] - bucket["falhas"] - bucket["sem_letra"])
            if bucket["total"] - bucket["falhas"] - bucket["sem_letra"] > 0
            else 0.0
        )

    return {
        "total": total,
        "acertos": acertos,
        "erros": total - acertos - sem_letra - falhas,
        "sem_letra": sem_letra,
        "falhas_tecnicas": falhas,
        "respondidas": respondidas,
        "acuracia": acertos / total if total else 0.0,
        "acuracia_ic95": [limite_inferior, limite_superior],
        "acuracia_respondidas": acertos / respondidas if respondidas else 0.0,
        "taxa_resposta": respondidas / total if total else 0.0,
        "ganho_sobre_chute": (acertos / total - 0.2) if total else 0.0,
        "tempo_medio_s": statistics.mean(tempos) if tempos else 0.0,
        "tempo_p50_s": _percentil(tempos, 50),
        "tempo_p95_s": _percentil(tempos, 95),
        "por_area": por_area,
        "por_ano": por_ano,
    }


def _ler_registros(caminho: Path) -> dict[str, dict[str, Any]]:
    """Le o JSONL de progresso e indexa pelo id da questao."""
    existentes: dict[str, dict[str, Any]] = {}
    if not caminho.exists():
        return existentes
    with caminho.open(encoding="utf-8") as arquivo:
        for linha in arquivo:
            linha = linha.strip()
            if not linha:
                continue
            try:
                registro = json.loads(linha)
            except json.JSONDecodeError:
                continue
            if isinstance(registro, dict) and registro.get("id_questao"):
                existentes[str(registro["id_questao"])] = registro
    return existentes


def _tabela_md(titulo: str, recortes: dict[str, dict[str, Any]]) -> list[str]:
    linhas = [f"## {titulo}", "", "| Chave | Acertos | Total | Acurácia |", "|---|---:|---:|---:|"]
    for chave, bucket in sorted(recortes.items()):
        linhas.append(
            f"| {chave} | {bucket['acertos']} | {bucket['total']} | "
            f"{_pct(bucket['acuracia'])} |"
        )
    linhas.append("")
    return linhas


def _salvar(
    resumo: dict[str, Any], registros: list[dict[str, Any]], jsonl: Path
) -> tuple[Path, Path]:
    """Grava o resumo em JSON e um relatorio legivel em Markdown."""
    json_path = jsonl.with_suffix(".json")
    md_path = jsonl.with_suffix(".md")
    json_path.write_text(
        json.dumps(resumo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    limites = resumo["acuracia_ic95"]
    ganho = f"{resumo['ganho_sobre_chute'] * 100:+.1f}".replace(".", ",")
    linhas = [
        f"# Acerto de gabarito — {resumo['provider']} / {resumo['modelo']}",
        "",
        f"- Data: {resumo['gerado_em']}",
        f"- Prompt: {resumo.get('prompt_rotulo') or 'padrao'} "
        f"(sha256 {resumo.get('prompt_hash') or '-'})",
        f"- Amostra: {resumo['total']} questões oficiais sem imagem "
        f"(seed {resumo['seed']}, modo "
        f"{'embaralhado' if resumo['embaralhado'] else 'original'}, "
        f"balanceada por área)",
        f"- Acertos: {resumo['acertos']}/{resumo['total']} "
        f"({_pct(resumo['acuracia'])}) — IC95 "
        f"{_pct(limites[0])}-{_pct(limites[1])}",
        f"- Respondidas: {resumo['respondidas']}/{resumo['total']} "
        f"({_pct(resumo['taxa_resposta'])}) · sem letra: {resumo['sem_letra']} · "
        f"falhas técnicas: {resumo['falhas_tecnicas']}",
        f"- Acerto entre respondidas: {_pct(resumo['acuracia_respondidas'])}",
        f"- Chute aleatório: 20,0% · ganho: {ganho} p.p.",
        f"- Tempo: média {resumo['tempo_medio_s']:.1f}s · "
        f"p50 {resumo['tempo_p50_s']:.1f}s · p95 {resumo['tempo_p95_s']:.1f}s",
        f"- Provedores usados: {', '.join(resumo['provedores_usados']) or 'nenhum'}",
        "",
    ]
    linhas.extend(_tabela_md("Por área", resumo["por_area"]))
    linhas.extend(_tabela_md("Por ano", resumo["por_ano"]))

    erros = [registro for registro in registros if not registro.get("correto")]
    linhas.extend(["## Erros e ausências", ""])
    if not erros:
        linhas.append("Nenhum erro na amostra.")
    else:
        linhas.extend(
            [
                "| Questão | Área | Gabarito | Resposta | Tempo |",
                "|---|---|---|---|---:|",
            ]
        )
        for registro in erros:
            resposta = sanitizar_para_terminal(registro.get("resposta") or "")
            resposta = re.sub(r"\s+", " ", resposta).strip()[:80] or "—"
            tempo = float(registro.get("tempo_s") or 0)
            linhas.append(
                f"| {registro.get('id_questao')} | {registro.get('area')} | "
                f"{registro.get('gabarito')} | {registro.get('letra') or resposta} | "
                f"{tempo:.1f}s |"
            )
    linhas.append("")

    md_path.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return json_path, md_path


def _imprimir_resumo(resumo: dict[str, Any], jsonl: Path) -> None:
    limites = resumo["acuracia_ic95"]
    print("")
    print(f"=== {resumo['provider']} / {resumo['modelo']} ===")
    print(
        f"Acertos: {resumo['acertos']}/{resumo['total']} "
        f"({_pct(resumo['acuracia'])}) — IC95 "
        f"{_pct(limites[0])}-{_pct(limites[1])}"
    )
    print(
        f"Respondidas: {resumo['respondidas']}/{resumo['total']} | "
        f"sem letra: {resumo['sem_letra']} | "
        f"falhas técnicas: {resumo['falhas_tecnicas']}"
    )
    print(
        f"Tempo: média {resumo['tempo_medio_s']:.1f}s | "
        f"p50 {resumo['tempo_p50_s']:.1f}s | "
        f"p95 {resumo['tempo_p95_s']:.1f}s"
    )
    print(f"Relatório: {jsonl.with_suffix('.md')}")


def executar_modelo(
    *,
    provider: str,
    modelo: str | None,
    selecionadas: list[dict[str, Any]],
    seed: int,
    quantidade: int,
    embaralhar: bool,
    think: bool,
    num_predict: int,
    timeout: int | None,
    refazer: bool,
    area: str | None,
    ano: int | None,
    system_prompt: str = SISTEMA,
    prompt_rotulo: str | None = None,
    prompt_arquivo: str | None = None,
    formato_livre: bool = False,
) -> dict[str, Any]:
    """Executa a amostra em um modelo e grava o progresso a cada questao."""
    cliente = LLMClient(modelo=modelo, provider=provider)
    if provider != "auto":
        cliente.provedores = [p for p in cliente.provedores if p.nome == provider]
        if not cliente.provedores:
            raise ValueError(f"Provedor desconhecido: {provider}")
        if provider in ("groq", "openrouter") and not cliente.provedores[0].ativo:
            raise ValueError(
                f"O provedor {provider} está sem chave configurada no .env."
            )
    cliente.think = think
    if timeout is not None:
        cliente.timeout = timeout

    modelo_efetivo = modelo or cliente.modelo
    sufixo = ""
    if area:
        sufixo += f"_{_slug(area)}"
    if ano:
        sufixo += f"_{ano}"
    modo = "embaralhado" if embaralhar else "original"
    if think:
        modo += "_think"
    if prompt_rotulo:
        sufixo += f"_{_slug(prompt_rotulo)}"
    nome = (
        f"{_slug(provider)}_{_slug(modelo_efetivo)}_seed{seed}"
        f"_n{len(selecionadas)}_{modo}{sufixo}"
    )
    prompt_hash = hashlib.sha256(system_prompt.encode("utf-8")).hexdigest()[:12]
    SAIDA_DIR.mkdir(parents=True, exist_ok=True)
    jsonl = SAIDA_DIR / f"{nome}.jsonl"

    existentes = {} if refazer else _ler_registros(jsonl)
    registros: list[dict[str, Any]] = []
    modo_arquivo = "w" if refazer else "a"

    print(
        f"\nAvaliando {provider} / {modelo_efetivo} em {len(selecionadas)} "
        f"questões (seed {seed}, {modo})..."
    )
    with jsonl.open(modo_arquivo, encoding="utf-8") as saida:
        for indice, questao in enumerate(selecionadas, start=1):
            identificador = str(questao.get("id_questao"))
            if identificador in existentes:
                registro = existentes[identificador]
                registros.append(registro)
                status = "acertou" if registro.get("correto") else "errou"
                print(
                    f"[{indice}/{len(selecionadas)}] {identificador} "
                    f"(retomado: {status})"
                )
                continue

            if embaralhar:
                alternativas, gabarito = embaralhar_alternativas(questao, seed)
            else:
                alternativas = {
                    letra: str(questao.get(f"alternativa_{letra.lower()}") or "")
                    for letra in LETRAS
                }
                gabarito = questao["gabarito"]

            inicio = time.perf_counter()
            resposta = ""
            provider_real = None
            erro = None
            try:
                resposta, provider_real = cliente.chamar_mensagens(
                    [
                        {"role": "system", "content": system_prompt},
                        {
                            "role": "user",
                            "content": montar_prompt(
                                questao,
                                alternativas,
                                pedir_apenas_letra=not formato_livre,
                            ),
                        },
                    ],
                    timeout=cliente.timeout,
                    schema=None,
                    temperature=0.0,
                    num_predict=num_predict,
                )
            except Exception as exc:
                erro = redigir_segredos(str(exc))
            tempo = time.perf_counter() - inicio

            letra = extrair_letra(resposta, alternativas) if resposta else None
            correto = letra == gabarito
            registro = {
                "id_questao": identificador,
                "ano": questao.get("ano"),
                "area": questao.get("area"),
                "gabarito": gabarito,
                "letra": letra,
                "correto": correto,
                "tempo_s": round(tempo, 2),
                "provider_real": provider_real,
                "erro": erro,
                "resposta": sanitizar_para_terminal(resposta)[:2000],
                "embaralhado": embaralhar,
            }
            registros.append(registro)
            saida.write(json.dumps(registro, ensure_ascii=False) + "\n")
            saida.flush()

            if erro:
                print(f"[{indice}/{len(selecionadas)}] {identificador} ERRO: {erro}")
            else:
                marca = "OK" if correto else "ERRO"
                print(
                    f"[{indice}/{len(selecionadas)}] {identificador} "
                    f"respondeu {letra or '?'} / gabarito {gabarito} "
                    f"({marca}) {tempo:.1f}s"
                )

    resumo = agregar(registros)
    provedores = sorted(
        {registro.get("provider_real") for registro in registros if registro.get("provider_real")}
    )
    resumo.update(
        {
            "gerado_em": datetime.now().isoformat(timespec="seconds"),
            "provider": provider,
            "modelo": modelo_efetivo,
            "seed": seed,
            "quantidade_solicitada": quantidade,
            "embaralhado": embaralhar,
            "think": think,
            "num_predict": num_predict,
            "prompt_rotulo": prompt_rotulo,
            "prompt_arquivo": prompt_arquivo,
            "prompt_hash": prompt_hash,
            "formato_livre": formato_livre,
            "provedores_usados": provedores,
            "arquivo_respostas": jsonl.relative_to(EVALS_DIR.parent).as_posix(),
        }
    )
    json_path, md_path = _salvar(resumo, registros, jsonl)
    resumo["arquivo_json"] = str(json_path)
    resumo["arquivo_md"] = str(md_path)
    _imprimir_resumo(resumo, jsonl)
    return resumo


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Mede acerto de gabarito em questões oficiais do ENEM."
    )
    parser.add_argument(
        "--provider",
        choices=PROVIDERS,
        default="ollama",
        help="Provedor a avaliar (padrão: ollama, para não gastar nuvem sem pedir)",
    )
    parser.add_argument(
        "--modelo",
        action="append",
        help="Modelo a usar; pode repetir para comparar vários",
    )
    parser.add_argument("--quantidade", type=int, default=20, help="Questões na amostra")
    parser.add_argument("--seed", type=int, default=42, help="Semente da amostragem")
    parser.add_argument("--area", choices=AREAS, help="Restringe a uma área")
    parser.add_argument("--ano", type=int, help="Restringe a um ano")
    parser.add_argument(
        "--embaralhar",
        action="store_true",
        help="Embaralha alternativas para detectar memorização do gabarito",
    )
    parser.add_argument(
        "--think",
        action="store_true",
        help="Usa o modo de raciocínio do modelo (mais lento; útil em modelos R1)",
    )
    parser.add_argument(
        "--num-predict",
        type=int,
        default=None,
        help="Máximo de tokens por resposta (padrão: 200 direto, 1200 livre, 3000 com --think)",
    )
    parser.add_argument(
        "--system-prompt-arquivo",
        type=Path,
        help="Arquivo UTF-8 com um system prompt alternativo para testar",
    )
    parser.add_argument(
        "--formato-livre",
        action="store_true",
        help="Não força 'apenas a letra'; usa o formato pedido no system prompt",
    )
    parser.add_argument(
        "--rotulo",
        help="Nome curto do prompt, usado no relatório e no nome dos arquivos",
    )
    parser.add_argument("--timeout", type=int, help="Timeout por chamada, em segundos")
    parser.add_argument(
        "--refazer",
        action="store_true",
        help="Ignora o progresso salvo e refaz a amostra",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Só lista as questões sorteadas, sem chamar o modelo",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    if args.quantidade < 1:
        parser.error("--quantidade deve ser pelo menos 1")
    if args.num_predict is not None and args.num_predict < 1:
        parser.error("--num-predict deve ser pelo menos 1")
    if args.formato_livre and not args.system_prompt_arquivo:
        parser.error("--formato-livre exige --system-prompt-arquivo")

    system_prompt = SISTEMA
    prompt_rotulo = args.rotulo
    prompt_arquivo = None
    if args.system_prompt_arquivo:
        caminho_prompt = args.system_prompt_arquivo
        if not caminho_prompt.is_file():
            parser.error(f"arquivo de prompt não encontrado: {caminho_prompt}")
        system_prompt = caminho_prompt.read_text(encoding="utf-8").strip()
        if not system_prompt:
            parser.error("o arquivo de prompt está vazio")
        prompt_arquivo = caminho_prompt.as_posix()
        if not prompt_rotulo:
            prompt_rotulo = caminho_prompt.stem

    questoes = carregar_oficiais(area=args.area, ano=args.ano)
    if not questoes:
        print("Nenhuma questão oficial sem imagem encontrada com esses filtros.")
        return 1
    selecionadas = selecionar_questoes(questoes, args.quantidade, args.seed)
    if args.dry_run:
        print(
            f"{len(selecionadas)} questões de {len(questoes)} disponíveis "
            f"(seed {args.seed}):"
        )
        for questao in selecionadas:
            print(
                f"- {questao.get('id_questao')} | {questao.get('area')} | "
                f"gabarito {questao.get('gabarito')}"
            )
        return 0

    modelos = args.modelo or [None]
    num_predict = args.num_predict or (
        3000 if args.think else (1200 if args.formato_livre else 200)
    )

    for modelo in modelos:
        executar_modelo(
            provider=args.provider,
            modelo=modelo,
            selecionadas=selecionadas,
            seed=args.seed,
            quantidade=args.quantidade,
            embaralhar=args.embaralhar,
            think=args.think,
            num_predict=num_predict,
            timeout=args.timeout,
            refazer=args.refazer,
            area=args.area,
            ano=args.ano,
            system_prompt=system_prompt,
            prompt_rotulo=prompt_rotulo,
            prompt_arquivo=prompt_arquivo,
            formato_livre=args.formato_livre,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
