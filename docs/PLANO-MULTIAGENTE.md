# PLANO MULTIAGENTE — enem-agent

*Pesquisa de 1º de dezembro de 2026 · gratuito, com execução local e provedores gratuitos opcionais na nuvem · Windows 10, Python 3.14 e Ollama (qwen3:8b)*

## Como usar este documento (leia primeiro)

**Atalho:** se você prefere que o Hermes faça a montagem e a Fase 1 por você, pule para a seção 8. Os passos abaixo são o caminho manual.

Este arquivo é o prompt completo. Modelos locais de 4B têm pouca memória de contexto, então **não cole tudo no chat**. Faça assim:

1. Exporte este documento como Markdown e salve duas cópias: no cofre, `C:\Segundo Cérebro\enem-agent\PLANO-MULTIAGENTE.md`, e no repositório, `C:\Users\MATEUS\Documents\enem-agent\docs\PLANO-MULTIAGENTE.md`.
2. Coloque o arquivo `loop_minimo.py` (enviado junto no chat) em `exemplos/`, dentro do repositório.
3. Crie o `AGENTS.md` na raiz do repositório com as regras da seção 0. Hermes e OpenCode carregam esse arquivo sozinhos ao abrir a pasta do projeto.
4. Cole **só o prompt curto** abaixo, primeiro no OpenCode e depois no Hermes, e execute **uma fase por vez**.

Nos próximos trechos, **cofre** é `C:\Segundo Cérebro\enem-agent` e **repo** é `C:\Users\MATEUS\Documents\enem-agent`. Assumi que o seu “Open Code” é o OpenCode (opencode.ai).

**Prompt curto para o OpenCode**

```text
Leia AGENTS.md e docs/PLANO-MULTIAGENTE.md (seções 0 a 6).
Trabalhe em duas etapas. Etapa 1, no modo Plan: mostre o plano da FASE 1 em até 10 linhas e espere eu dizer ok.
Etapa 2, no modo Build: implemente SÓ a Fase 1, em passos pequenos e com testes (pytest).
Ao terminar cada tarefa, atualize o card em C:\Segundo Cérebro\enem-agent\tarefas\ (status: review, responsavel: hermes) e pare.
Não faça push. Não escreva fora do repositório e da pasta enem-agent do cofre.
```

No OpenCode, a tecla Tab alterna entre os modos Plan e Build.

**Prompt curto para o Hermes**

```text
Leia AGENTS.md e docs/PLANO-MULTIAGENTE.md (seções 0, 3, 6 e 7).
Seu papel é executor e QA. Pegue o card com responsavel: hermes e status: review em C:\Segundo Cérebro\enem-agent\tarefas\.
Rode pytest, ruff check e o teste de fumaça com o Ollama, e procure segredos no git diff.
Passou: commit na branch do card e status: done. Falhou: escreva o erro no card e devolva para responsavel: opencode (máximo de 3 idas e vindas; na terceira, status: blocked e me avise).
Não faça push nem merge sem minha aprovação.
```

## 0. Missão e regras (copie para o AGENTS.md)

**Missão:** transformar o enem-agent em um sistema multiagente simples e seguro, que gera, valida e usa questões do ENEM 2027 e escreve relatórios no cofre do Obsidian, tudo local e gratuito.

Regras para Hermes e OpenCode:

1. **Onde pode escrever:** só no repo e no cofre (`C:\Users\MATEUS\Documents\enem-agent` e `C:\Segundo Cérebro\enem-agent`). Nunca altere outras notas do cofre.
2. **Sem segredos:** nenhuma chave, token ou senha no código, nos logs, nas notas ou no git. Configuração sensível só em `.env`, que fica no `.gitignore`.
3. **Local por padrão, nuvem só se configurada:** o Ollama roda em `http://localhost:11434`; Groq e OpenRouter são opcionais e gratuitos, ativados apenas quando a chave está no `.env`. Nada de API paga.
4. **Python 3.14 no Windows:** use `pathlib` e `encoding="utf-8"` em todo `open`, `read_text` e `write_text`. Caminhos com espaço e acento (`Segundo Cérebro`) vão sempre entre aspas.
5. **Passos pequenos:** uma tarefa por vez, uma branch por tarefa (`agente/T-001-nome`), commits pequenos e testes antes de pedir revisão.
6. **Nada de loop infinito:** toda repetição tem limite (tentativas, tempo, orçamento), lido de `config.json`.
7. **Um dono por arquivo:** cada arquivo tem um agente que escreve nele (tabela da seção 3); os outros só leem.
8. **Na dúvida, pare:** marque o card como `blocked` e explique em 3 linhas.
9. **Só com aprovação humana:** `git push`, apagar arquivos e qualquer comando destrutivo.

## 1. O que é um agente loop / multiagente orquestrado

Em uma frase: **vários “funcionários” de IA, cada um com um papel estreito, passam o trabalho de um para o outro até a tarefa ficar pronta.**

- **Agente** = modelo de IA + instruções (o papel) + ferramentas (ler e escrever arquivos, rodar código) + memória.
- **Especialista (worker)** = agente que faz uma coisa só, como gerar uma questão ou corrigir uma prova.
- **Orquestrador** = quem decide a ordem, entrega o resultado de um para o outro e decide **quando parar**. Ele não precisa ser uma IA.
- **Loop** = o ciclo “faz → confere → corrige → repete”, até cumprir o critério de sucesso ou estourar um limite.

O guia *Building Effective Agents*, da Anthropic, separa dois jeitos de construir: **workflow** (o código define o caminho e a IA preenche cada passo) e **agente** (a própria IA decide o caminho). A recomendação é começar pelo mais simples, e workflows são mais previsíveis. Dos cinco padrões que o guia descreve, o que mais combina com você é o **avaliador-otimizador**: um Gerador cria, um Validador avalia e devolve a lista de problemas, e o Gerador corrige. Com um modelo de 4B, **use workflow**: o orquestrador é código Python comum e a IA só gera e confere conteúdo.

**Exemplos reais (dez/2026):**

| Projeto | Ideia | Situação |
| --- | --- | --- |
| AutoGPT | Agente autônomo que se planeja sozinho em loop (famoso em 2023) | Difícil de controlar com modelo pequeno: não use para começar |
| CrewAI | “Equipe” com papéis (Agent), tarefas (Task) e Crew | Oficialmente só Python 3.10 a 3.13: **não instala no seu 3.14** |
| LangGraph | Grafo de estados: nós são passos, arestas são decisões; tem limite de passos (`recursion_limit`) contra loop | Bom para a Fase 3 (opcional) |
| OpenAI Swarm | Agentes e “handoffs” (passar a vez); experimento educacional de 2024 | Substituído pelo OpenAI Agents SDK |
| AutoGen | Agentes que conversam entre si (Microsoft) | Em manutenção; o sucessor é o Microsoft Agent Framework 1.0 (abr/2026) |

**Como os agentes se comunicam:** (1) **chamada de função** no mesmo programa; (2) **arquivos compartilhados**, o “quadro-negro” (JSON para máquinas, Markdown para humanos); (3) **fila de tarefas** em pastas (pendente, em andamento, concluído). Você usa a (1) dentro do enem-agent e a (2) e a (3) entre Hermes e OpenCode, com o cofre do Obsidian como memória.

## 2. Ferramentas gratuitas recomendadas

| Ferramenta | Para quê | Usar quando |
| --- | --- | --- |
| **Ollama** (você já tem) | Roda os modelos; API local em `localhost:11434` (e `/v1`, compatível com OpenAI) | Sempre |
| **`ollama` + `pydantic`** (Python) | Chamar o modelo e forçar a resposta em JSON no formato certo. Pydantic 2.12 ou mais novo já suporta Python 3.14 | Fases 1 a 3 |
| **Python puro** | Orquestrador sem framework: mais fácil de entender e depurar | **Fases 1 e 2** |
| **pytest e ruff** | Testes e checagem de estilo | Sempre |
| **LangGraph** | Orquestração em grafo, com limite de passos e checkpoints | Fase 3, só se o Python puro ficar confuso |
| **Hermes Agent** | Executa comandos, testes e git; lê `AGENTS.md`; tem memória, skills e subagentes | Desenvolvimento |
| **OpenCode** | Planeja e escreve código; modos `plan` e `build`; agentes próprios em `.opencode/agents/` | Desenvolvimento |
| **Obsidian** (cofre) | Memória compartilhada: são só arquivos `.md` em disco, sem plugin | Sempre |

**Deixe de lado por enquanto:** CrewAI (exige Python menor que 3.14 e é pesado), AutoGen (em manutenção), OpenAI Agents SDK e Microsoft Agent Framework (mais configuração do que você precisa). Sobre o LangGraph: pacotes de terceiros o testam no Python 3.14, mas há relato de que o `langgraph dev` (Studio) pode pedir 3.13. Instale e teste antes de planejar a Fase 3 em cima dele.

**Três armadilhas que a pesquisa encontrou:**

1. **Contexto do Ollama.** OpenCode e Hermes precisam de janela de 16k tokens ou mais, e o padrão do Ollama costuma ser pequeno demais: a ferramenta trava ou esquece o que leu. Crie uma variante: `ollama run qwen3:8b`, depois `/set parameter num_ctx 16384`, `/save qwen3-8b-16k` e `/bye`.
2. **O JSON do Ollama pode ser ignorado.** Há relatos no GitHub do Ollama de que o formato estruturado (`format`) é ignorado quando o raciocínio é desligado (`think=False`) nos modelos qwen3.5 e, em algumas versões, também no qwen3. Um comentário diz que a 0.31.2 corrigiu. Por isso: atualize o Ollama, **sempre valide o JSON** com pydantic e tente consertar uma vez (o `loop_minimo.py` já faz isso). Teste `think` ligado e desligado e meça o tempo.
3. **Python 3.14 é novo.** Se algum pacote não instalar, crie o ambiente com o 3.13 (`py -3.13 -m venv .venv`; instale o 3.13 pelo python.org, se precisar).

**Configuração:**

- **Hermes + Ollama:** rode `hermes setup`, escolha *Quick setup*, depois *More providers* e *Custom endpoint*, use a URL `http://127.0.0.1:11434/v1`, deixe a chave em branco e escolha o modelo.
- **OpenCode + Ollama:** crie o `opencode.json` da seção 6. A chave (`apiKey`) pode ser qualquer texto, como `ollama`; sem ela o OpenCode pode travar sem mostrar erro.

**Repositórios públicos para estudar:**

- `NousResearch/hermes-agent` e `anomalyco/opencode`: as ferramentas que você usa (o Hermes tem um `AGENTS.md` bem detalhado).
- `crewAIInc/crewAI`, `langchain-ai/langgraph`, `openai/openai-agents-python` e `microsoft/agent-framework`: para ver como os frameworks organizam agentes (só leitura).
- `00PrabalK00/Continuum` e `elmokirk/owledge`: memória compartilhada e “handoff” entre agentes de código usando arquivos; boa inspiração para o quadro de tarefas.
- Fórum do Obsidian, “two-agent AI chief of staff”: padrão de nota de handoff mais um `LOCK.md` dentro do cofre.

## 3. Arquitetura proposta para o enem-agent

**Duas camadas (não misture):**

- **Camada A, o produto:** agentes Python que chamam o Ollama quando *você estuda*.
- **Camada B, o desenvolvimento:** Hermes e OpenCode, que *construem* o produto, coordenados por cards no cofre.

```text
CAMADA A (produto)                                MEMÓRIA COMPARTILHADA
 você -> Orquestrador (código, sem IA)  <---->    repo:  data/estado.json, data/eventos.jsonl
          |-- Gerador   (IA)  cria questão        cofre: relatorios/*.md
          |-- Validador (regras + IA resolve às cegas)
          |-- Simulado  (código) monta e corrige a prova
          '-- Relatório (código calcula + IA aconselha)

CAMADA B (desenvolvimento)
 você -> cards em cofre/tarefas/T-001-*.md
          OpenCode (plan, build) --review--> Hermes (testa, git) --done ou volta--> OpenCode
```

**Agentes da camada A e seus donos:**

| Agente | Tipo | O que faz | Único dono de |
| --- | --- | --- | --- |
| Orquestrador | código | Decide a ordem, aplica os limites, registra eventos | `data/eventos.jsonl` |
| Gerador | IA (qwen3:8b) | Cria 1 questão por chamada, em texto estruturado; corrige usando o feedback do validador | `data/rascunhos/` |
| Validador | regras | (1) regras em código: 5 alternativas, sem repetição, tamanho, duplicata; o validador por IA está desabilitado | o campo `status` da questão |
| Simulado | código | Sorteia questões (INEP + aprovadas), controla o tempo e corrige | `data/respostas.jsonl` |
| Relatório | código + IA | O código calcula acertos por área e habilidade; a IA escreve 5 a 8 linhas de recomendação | `cofre/relatorios/*.md` |
| Planejador (Fase 3) | código + IA | Transforma os pontos fracos em pedidos para o Gerador, fechando o loop | `fila/` |

**Regra de ouro:** questão feita por IA **nunca** entra no simulado sem a sua aprovação. O `status` segue `rascunho`, `validada_auto`, `aprovada_humana`, e cada questão tem `origem: inep` ou `origem: ia`. Um modelo de 4B erra gabarito, então o validador dá um *parecer*, não uma sentença. Os agentes de IA rodam **em sequência**: com um modelo só e um PC comum, rodar em paralelo não acelera e pode travar o Ollama.

**Como se comunicam:**

- Dentro da camada A: chamadas de função e estado em arquivos. O “contrato” entre os agentes são os formatos pydantic (`Questao`, `Parecer`): se o JSON não bate, é rejeitado.
- Entre Hermes e OpenCode: **cards em Markdown** no cofre (modelo na seção 5).
- Fila de tarefas (Fase 2): pastas `fila/pendente`, `em_andamento`, `concluido` e `falhou`. Pegar uma tarefa é **mover o arquivo** para `em_andamento`: se dois processos tentarem ao mesmo tempo, só um consegue.

**Memória no cofre (os agentes só escrevem dentro dele):**

```text
cofre/
  00-painel.md          status geral (o Hermes atualiza)
  PLANO-MULTIAGENTE.md  este documento
  tarefas/              cards T-001-*.md (o quadro)
  decisoes/             notas curtas: por que escolhemos X
  relatorios/           relatórios de geração e de desempenho
  logs/                 resumo diário em Markdown (o Hermes escreve)
```

Use frontmatter YAML, tags e links `[[nota]]` para o Obsidian mostrar tudo no grafo. O JSON de máquina fica no repositório (`data/`, no `.gitignore`), não no cofre.

**Como evitar loop infinito e contradição:**

1. **Limites duros** em `config.json`: máximo de tentativas e de rodadas, tempo por chamada (hoje cerca de 41 s) e orçamento diário de chamadas.
2. **Duas paradas:** por sucesso (meta atingida) e por orçamento (acabou o limite). Estourou: status `bloqueada` e uma nota no cofre.
3. **Idempotência:** cada questão tem um hash, então rodar duas vezes não duplica.
4. **Dono único + escrita atômica** (`os.replace`) + trava (`data/lock.json` com horário; considerada velha após 30 minutos).
5. **Hierarquia de decisão:** regras em código, depois IA validadora, depois IA geradora, e você acima de todas.
6. **Feedback estruturado:** os agentes trocam listas de problemas em JSON e não conversam livremente. Sem debate, sem briga.
7. **Sem progresso:** o mesmo erro 3 vezes seguidas encerra o ciclo.
8. **Botão de pânico:** se existir o arquivo `parar.flag`, o orquestrador termina a rodada e sai.
9. **Humano no loop em 3 pontos:** aprovar questões, aprovar merge e destravar card `blocked`.
10. **Log de eventos** (`eventos.jsonl`): cada agente lê as últimas linhas ao começar, e assim “sabe o que o outro fez”.
11. **No desenvolvimento:** no máximo 3 idas e vindas entre OpenCode e Hermes por card.

## 4. Plano de implementação em fases

### Fase 0: preparação (você + Hermes, cerca de 1 hora)

- Atualize o Ollama, confira com `ollama --version` e crie a variante de 16k (seção 2).
- No repo, rode:

```text
python -m venv .venv
.venv\Scripts\activate
pip install -U ollama pydantic pytest ruff
python exemplos\loop_minimo.py "funções do 2º grau"
```

(Se `python` não for reconhecido, use o caminho completo do Python 3.14.)

- Crie `AGENTS.md`, `config.json`, `.gitignore` (com `.venv/`, `.env`, `data/` e `__pycache__/`) e as pastas do cofre.
- **Pronto quando:** o exemplo gera pelo menos 1 questão aprovada e o relatório aparece no cofre.

### Fase 1: gerador, validador e orquestrador mínimo (OpenCode escreve, Hermes testa)

Objetivo: com 1 comando, gerar 2 questões aprovadas de um tópico.

- **T-001** Contratos `Questao` e `Parecer` (pydantic) em `enem_agent/nucleo/contratos.py`.
- **T-002** `llm.py`: chamada ao Ollama com JSON, conserto de resposta e timeout.
- **T-003** `validador.py` (regras) e **T-004** `gerador.py`.
- **T-005** `orquestrador.py`: loop com limites, log de eventos e relatório no cofre.
- **T-006** Testes com **modelo falso** (provar que o loop para mesmo se a IA só devolver lixo) e 1 teste real marcado com `@pytest.mark.ollama`.
- **T-007** Comando `python -m enem_agent gerar "tópico" --meta 2`.
- **Pronto quando:** `pytest` verde; pelo menos 1 questão `validada_auto` em até 6 tentativas; relatório no cofre.

### Fase 2: mais agentes e fila de tarefas

- **T-008** Simulado: reaproveite o simulado que você já tem; ele lê o banco do INEP e as questões `aprovada_humana` e grava `respostas.jsonl`.
- **T-009** Relatório: o código calcula, a IA escreve a recomendação; grava `relatorios/AAAA-MM-DD.md` com frontmatter.
- **T-010** Comando `aprovar` (no terminal) para você aceitar ou rejeitar as questões `validada_auto`.
- **T-011** Fila em pastas + trava (o pacote `filelock` ajuda).
- **T-012** Painel `00-painel.md`, atualizado pelo Hermes.
- Opcional: incluir no banco as provas de 2024 e 2025 (confira os arquivos no site do INEP).
- **Pronto quando:** o ciclo gerar, validar, aprovar, simular e relatar roda do começo ao fim, e dois processos nunca pegam a mesma tarefa.

### Fase 3: orquestração completa (fechar o loop)

- **T-013** ✅ Planejador: lê o relatório, escolhe as 3 habilidades mais fracas e cria pedidos para o Gerador. Implementado em `src/loop_agent/planejador.py`, com testes em `tests/test_planejador.py`.
- **T-014** ✅ Travas globais: `max_rodadas`, orçamento diário, “sem progresso” e `parar.flag`. Implementado no `orquestrador.py`, com testes em `tests/test_travas.py`.
- **T-015** ✅ Comando único `python -m src.cli ciclo` (uma rodada completa). O ciclo marca `aprovada_auto` (não entra no simulado) e chama o planejador; o simulado interativo saiu do ciclo. T-015a/b concluídos; T-015c (smoke real) é opcional.
- **T-016** (opcional) `scripts/despachar.py`: lê os cards e chama `opencode run --agent build ...` e `hermes chat --query-file ...`, uma etapa por vez, com limite de 3 idas e vindas e merge aprovado por você.
- **T-017** (opcional) Migrar o orquestrador para LangGraph, só se o Python puro estiver difícil de manter.
- **T-018** (opcional) Agendar a geração noturna no Agendador de Tarefas do Windows.
- **Pronto quando:** `ciclo` roda sozinho, marca `aprovada_auto`, chama o planejador, para nos limites, escreve o relatório e obedece ao `parar.flag`.

## 5. Exemplos de código

**Estrutura de pastas sugerida (no repo):**

```text
enem-agent/
  AGENTS.md               regras para Hermes e OpenCode (seção 0)
  opencode.json           provedor Ollama do OpenCode (seção 6)
  config.json             limites do loop, sem segredos
  .gitignore              .venv/  .env  data/  __pycache__/
  enem_agent/
    __main__.py           python -m enem_agent gerar "tópico"
    orquestrador.py
    nucleo/               llm.py  estado.py  contratos.py
    agentes/              gerador.py  validador.py  simulado.py  relatorio.py
  exemplos/loop_minimo.py
  tests/
  data/                   estado.json, eventos.jsonl, rascunhos/  (fora do git)
  docs/PLANO-MULTIAGENTE.md
```

**Exemplo mínimo de loop com Ollama.** O arquivo `loop_minimo.py` (enviado junto no chat, com cerca de 130 linhas) reúne tudo o que a Fase 1 precisa: contratos pydantic, chamada ao Ollama com JSON e conserto, regras em código, a IA resolvendo a questão sem ver o gabarito, estado em JSON com escrita atômica, log em JSONL e relatório em Markdown no cofre. Rode com `python exemplos\loop_minimo.py "funções do 2º grau"`. Eu testei a lógica de controle (conserto de JSON, repasse de feedback, bloqueio de duplicata e parada por limite) com um Ollama simulado. O teste com o modelo de verdade é o primeiro passo da Fase 0.

O coração dele, resumido, é este laço:

```python
while novas < META_APROVADAS and tentativa < MAX_TENTATIVAS:     # duas travas anti-loop
    tentativa += 1
    q = chamar_llm(SYS_GERADOR, f"Tópico: {topico}. {feedback}", Questao)
    problemas = regras(q, estado)                                 # validador 1: código puro
    if not problemas:
        p = chamar_llm(SYS_VALIDADOR, sem_gabarito(q), Parecer)   # validador 2: IA resolve às cegas
        if p.resposta != q.gabarito:
            problemas.append(f"o validador marcou {p.resposta}, mas o gabarito diz {q.gabarito}")
    if problemas:
        feedback = "Corrija: " + "; ".join(problemas)             # volta para o gerador
        continue
    estado["aprovadas"].append(q.model_dump())                    # só aqui a questão entra no banco
    salvar_json(DADOS / "estado.json", estado)
    novas += 1; feedback = ""
```

E assim ele salva o estado compartilhado sem risco de deixar arquivo pela metade:

```python
def salvar_json(caminho, dados):
    tmp = caminho.with_suffix(".tmp")
    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, caminho)          # troca atômica
```

**Card de tarefa (o “quadro” dos agentes)**, em `cofre/tarefas/T-001-contratos.md`:

```markdown
---
id: T-001
titulo: Contratos Questao e Parecer
responsavel: opencode      # opencode | hermes | humano
status: todo               # todo | doing | review | done | blocked
idas_e_vindas: 0           # +1 a cada devolução; ao chegar em 3, vira blocked
branch: agente/T-001-contratos
atualizado: 2026-12-01 20:30
---
## Objetivo
Criar as classes Questao e Parecer em enem_agent/nucleo/contratos.py.
## Critérios de aceite
- [ ] pytest passa
- [ ] 5 alternativas e gabarito entre A e E
## Resultado (quem executou preenche)
## Log
- 2026-12-01 20:30 humano: card criado
```

**`config.json` (limites, nenhum segredo):**

```json
{
  "modelo": "qwen3:8b",
  "meta_aprovadas": 2,
  "max_tentativas_por_tarefa": 6,
  "max_rodadas": 3,
  "sem_progresso_limite": 3,
  "timeout_s": 180,
  "orcamento_chamadas_dia": 200,
  "parar_flag": "parar.flag"
}
```

## 6. Como Hermes e OpenCode dividem o trabalho

|  | OpenCode | Hermes |
| --- | --- | --- |
| Papel | Arquiteto e programador | Executor, QA e git |
| Faz | Plano (modo `plan`), código, refatoração e testes unitários | Roda `pytest` e `ruff`, teste de fumaça com o Ollama, caça segredos, cria branch e commit, atualiza painel e logs, agenda tarefas |
| Não faz | Commit final, painel, rodar o ciclo completo | Features grandes, refatoração por conta própria |
| Pega | Card `todo` com `responsavel: opencode` | Card `review` com `responsavel: hermes` |
| Entrega | Código + card em `review` | Card em `done` (com commit) ou devolvido com o erro |
| Chamada sem interface | `opencode run --agent build "tarefa"` | `hermes chat --query-file prompt.txt` ou `hermes -z "tarefa"` |

**Fluxo de uma tarefa:**

1. Você (ou o OpenCode) cria o card com objetivo e critérios de aceite.
2. O OpenCode, no modo `plan`, propõe; você diz “ok”; no modo `build` ele implementa na branch, escreve os testes e passa o card para `review`, com responsável `hermes`.
3. O Hermes verifica. Passou: commit e `done`. Falhou: escreve o erro no card, soma 1 em `idas_e_vindas` e devolve ao OpenCode.
4. Na 3ª devolução o card vira `blocked` e quem decide é você.
5. Você aprova o merge na `main`.

**Dicas para modelos pequenos:** tarefas de no máximo 3 arquivos; `AGENTS.md` curto (ele entra em toda mensagem); peça “mostre o diff antes de salvar”; uma fase por vez.

**OpenCode.** Crie o `opencode.json` na raiz do repo:

```json
{
  "$schema": "https://opencode.ai/config.json",
  "provider": {
    "ollama": {
      "npm": "@ai-sdk/openai-compatible",
      "name": "Ollama (local)",
      "options": { "baseURL": "http://localhost:11434/v1", "apiKey": "ollama" },
      "models": { "qwen3-4b-16k": { "name": "qwen3 4b 16k" } }
    }
  },
  "model": "ollama/qwen3-4b-16k"
}
```

Agentes próprios ficam em `.opencode/agents/`, e o nome do arquivo vira o nome do agente. Exemplo, salvo como `.opencode/agents/revisor.md` (chame com `@revisor`):

```markdown
---
description: Revisa mudanças do enem-agent sem editar arquivos
mode: subagent
---
Aponte bugs, falta de teste, risco de loop infinito e segredos no código. Não edite nada.
```

Confira `opencode --version` e `opencode run --help`: existem a documentação V1 e a V2 do OpenCode, e algumas chaves de configuração mudaram de nome entre elas.

**Hermes.** Ele lê o `AGENTS.md` da pasta onde você o inicia; o `SOUL.md` é só personalidade, deixe como está. O Hermes tem um quadro próprio (`hermes kanban`, em SQLite) e subagentes (`delegate_task`), mas o OpenCode não lê SQLite: **o quadro em Markdown é a fonte da verdade**. Para chamar sem interface, prefira `hermes chat --query-file prompt.txt`: o texto chega sem ser interpretado pelo terminal, o que evita problemas com aspas e acentos no Windows.

## 7. Checklist de conclusão (Definition of Done)

**Funciona**

- [x] `pytest` passa, incluindo o teste com modelo falso que prova que o loop para sozinho.
- [ ] `python -m enem_agent gerar "tópico"` gera pelo menos 1 questão `validada_auto` em até `max_tentativas`.
- [x] `python -m src.cli ciclo` roda uma rodada completa, marca `aprovada_auto`, chama o planejador e escreve o relatório em `relatorios/`, legível no Obsidian.
- [x] Questão com `origem: ia` só entra no simulado se estiver `aprovada_humana`.
- [x] `parar.flag` interrompe o ciclo, e todos os limites vêm do `config.json`.

**Trabalho em equipe**

- [ ] Hermes e OpenCode trocam trabalho só por cards, e cada card tem log.
- [ ] Nenhum card passou de 3 idas e vindas sem virar `blocked`.
- [ ] O `git log` mostra commits pequenos em branches `agente/T-xxx`; só você faz merge na `main`.

**Segurança e qualidade**

- [ ] `git grep -i -E "api_key|token|secret|senha"` não encontra segredos, e o `.env` está no `.gitignore`.
- [ ] Nada foi escrito fora do repo e do cofre (`C:\Segundo Cérebro\enem-agent`).
- [ ] Todo arquivo é aberto com `encoding="utf-8"`, e tudo funciona com o caminho que tem espaço e acento.
- [ ] Funciona sem internet: desligue o Wi-Fi e rode o ciclo, só com o Ollama local.
- [ ] Existe um `README.md` curto: como rodar, como parar e como adicionar um agente novo.

## 8. Modo automático: o Hermes faz por você

Cole um prompt só no Hermes: ele monta tudo (Parte A) e, depois do seu “ok”, chama o OpenCode para escrever o código de cada card (Parte B). Não fica 100% sem você: com modelo de 4B ele erra de vez em quando, por isso o prompt tem paradas, no máximo 3 tentativas por card e um log para retomar de onde parou. Como o enem-agent já tem gerador e simulado, o prompt manda o Hermes olhar o código existente e adaptar o plano, sem mover nada.

**O que você faz (3 passos):**

1. Copie a pasta do cofre para outro lugar. É o backup: os agentes vão escrever nela.
2. Salve na pasta `Downloads` o `loop_minimo.py` (veio no chat) e este documento exportado como Markdown, com qualquer nome.
3. Deixe o Ollama rodando, abra o Hermes dentro da pasta do projeto e cole o prompt abaixo.

**Prompt mestre (cole no Hermes):**

```text
MODO AUTOMÁTICO. Você é o executor e o QA. Siga os passos na ordem e ponha aspas em todos os caminhos.
Ao fim de cada passo, acrescente uma linha (hora, passo, resultado) em COFRE\logs\AAAA-MM-DD.md, com a data de hoje. Se for interrompido, leia esse log e continue do passo seguinte.

PROJETO = enem-agent
REPO = C:\Users\MATEUS\Documents\enem-agent
COFRE = C:\Segundo Cérebro\enem-agent
ARQUIVOS = C:\Users\MATEUS\Downloads   (deve ter loop_minimo.py e o plano exportado em .md)
MODELO_OPENCODE =                      (vazio = o modelo que o OpenCode já usa)

REGRAS: escreva só em REPO e COFRE. Nunca faça git push nem merge. Nunca apague nem sobrescreva arquivo que já existe: mostre a diferença e pergunte. Nunca grave segredos. Se um comando falhar 2 vezes ou faltar algo, PARE e me explique em 3 linhas.

PARTE A: MONTAGEM
A0. Pergunte se já fiz backup do cofre (s/n). Se n, pare.
A1. Confirme que REPO é um repositório git (git status; se não for, git init) e crie a branch agente/fase-0.
A2. Liste os arquivos .py de REPO e escreva em COFRE\decisoes\mapa-do-repo.md, em até 10 linhas, onde ficam hoje o banco de questões, o gerador, o simulado e o relatório. Não mova nem renomeie nada: o plano se adapta ao projeto, não o contrário.
A3. Copie loop_minimo.py para REPO\exemplos\. Copie o plano (o .md mais recente de ARQUIVOS cujo nome comece com "Prompt para Hermes" ou "PLANO") para REPO\docs\PLANO-MULTIAGENTE.md e para COFRE\PLANO-MULTIAGENTE.md. Crie as pastas que faltarem: REPO\tests, REPO\data, COFRE\tarefas, COFRE\decisoes, COFRE\relatorios, COFRE\logs.
A4. Crie REPO\AGENTS.md com as 9 regras da seção 0 do plano, com o mesmo texto.
A5. Crie REPO\config.json (conteúdo da seção 5 do plano). Acrescente ao REPO\.gitignore, sem apagar nada: .venv/  .env  __pycache__/  .pytest_cache/  .ruff_cache/  data/estado.json  data/eventos.jsonl  data/rascunhos/  data/respostas.jsonl  (não ignore a pasta data inteira: ela pode ter o banco de questões).
A6. Crie REPO\opencode.json só com esta trava (não mexa no provedor nem no modelo):
{"$schema":"https://opencode.ai/config.json","permission":{"bash":{"*":"allow","git push *":"deny","git commit *":"deny","rm *":"deny","del *":"deny","rmdir *":"deny","Remove-Item *":"deny"}}}
A7. Em REPO rode: python -m venv .venv   e depois   .venv\Scripts\python -m pip install -U ollama pydantic pytest ruff
A8. Rode .venv\Scripts\python exemplos\loop_minimo.py "funções do 2º grau" (leva alguns minutos; o Ollama precisa estar rodando). Mostre o resultado e o arquivo criado em COFRE\relatorios\.
A9. Leia a Fase 1 do plano (seção 4). Crie em COFRE\tarefas\ um card por tarefa, de T-001 a T-007, no modelo da seção 5: responsavel: opencode, status: todo, critérios de aceite curtos e testáveis e a exigência de pelo menos 1 teste novo em REPO\tests\. Em cada card, diga qual arquivo existente em REPO deve ser reaproveitado (veja o mapa-do-repo.md).
A10. git add só dos arquivos que você criou e git commit -m "chore: estrutura multiagente (fase 0)". Sem push.
PARE. Mostre um resumo (criado, falhou, pendente) e espere eu dizer "ok".

PARTE B: FASE 1 (só depois do meu "ok")
Para cada card, de T-001 a T-007, em ordem:
B1. Marque o card com status: doing e crie a branch agente/T-00X-nome a partir da branch atual (git switch -c).
B2. Em REPO, rode: opencode run "Execute o card anexado, seguindo o AGENTS.md. Altere só o que o card pede. Não faça commit. Termine com um resumo de 5 linhas." --auto --agent build --file "<caminho do card>"   (se MODELO_OPENCODE estiver preenchido, acrescente --model MODELO_OPENCODE)
B3. Rode .venv\Scripts\python -m pytest -q  e  .venv\Scripts\python -m ruff check <arquivos que o card criou ou alterou>
B4. Passou: git add só dos arquivos do card, git commit -m "T-00X: título do card", copie o resumo para "## Resultado" do card e marque status: done.
B5. Falhou: escreva o erro no card, some 1 em idas_e_vindas e repita o B2 incluindo o erro no texto. Na 3ª falha, marque status: blocked, PARE e me avise.
Se o opencode não existir, não aceitar --auto ou ficar parado por mais de 10 minutos, PARE e me avise.
No fim, rode o comando de gerar questões que o T-007 criou (meta 2) e mostre o resultado. Explique em 5 linhas como eu faço o merge da última branch na main e como desfaço. Não faça merge nem push.
```

**Como ele funciona e o que vigiar:**

- **Quem faz o quê:** o Hermes roda comandos, testes e git; o OpenCode escreve o código, chamado por `opencode run`. Só o Hermes escreve no cofre.
- **Branches:** uma por card, cada uma criada a partir da anterior. No fim, você faz o merge só da última.
- **Travas:** `--auto` aprova os pedidos de permissão do OpenCode, mas as regras `deny` do `opencode.json` continuam valendo ([permissões do OpenCode](https://opencode.ai/docs/permissions.md)). Elas bloqueiam `git push`, `git commit` e os comandos de apagar mais comuns. São travas extras: mantenha o backup.
- **Se o Hermes se perder:** reinicie e diga “leia o log de hoje em logs/ e continue do passo seguinte”.
- **Se o OpenCode errar muito:** a qualidade depende do modelo. Preencha `MODELO_OPENCODE` com um modelo maior que caiba no seu PC.
- **Versão em código:** se preferir um laço sem IA, peça ao OpenCode o `scripts/despachar.py` (tarefa T-016 da Fase 3).
- **Primeira vez:** vigie a Parte A. Este prompt ainda não foi testado com o seu Hermes e o seu OpenCode.

## 9. Usar em outros projetos

Sim, serve para qualquer projeto de código: a parte de desenvolvimento (Hermes e OpenCode trabalhando por cards) não depende do ENEM. Só o “produto” do enem-agent é específico dele.

| Parte | Serve em outro projeto? |
| --- | --- |
| Regras do `AGENTS.md`, cards e fluxo OpenCode → Hermes | Sim, sem mudar nada |
| Modo automático (seção 8) | Sim: troque as variáveis e a lista de cards |
| Padrão do `loop_minimo.py` (gerar, conferir, corrigir, com limites) | Sim, para qualquer tarefa desse tipo: troque contratos, prompts e regras |
| `pytest`, `ruff`, Python 3.14 | Só se o projeto for Python; senão use os equivalentes da linguagem |
| Gerador e validador de questões, simulado, relatório, `status` das questões | Não: são do enem-agent |

**Como montar um kit reaproveitável:**

1. Quando o enem-agent estiver funcionando, peça ao Hermes: “crie `C:\Segundo Cérebro\_kit-agentes` com o AGENTS.md, o modelo de card, o config.json, o opencode.json e o prompt mestre, trocando os nomes do enem-agent por `{{PROJETO}}`, `{{REPO}}` e `{{COFRE}}`”.
2. Para um projeto novo, crie a pasta do repositório e a pasta `C:\Segundo Cérebro\<projeto>` no cofre.
3. Cole o prompt mestre trocando 4 variáveis: PROJETO, REPO, COFRE e OBJETIVO. No lugar dos cards do enem-agent, peça ao OpenCode, no modo Plan, de 5 a 8 cards pequenos a partir do OBJETIVO. Aprove e siga.
4. Regras que valem para todos os projetos (sem push, UTF-8, sem segredos) ficam no kit. O que muda por projeto (linguagem, comandos de teste, limites) fica no `AGENTS.md` e no `config.json` dele.

**Dois atalhos úteis:** mova o agente `revisor.md` para `~/.config/opencode/agents/` e ele passa a valer em todos os projetos. O Hermes também tem skills (instruções reaproveitáveis): peça a ele que guarde o procedimento do prompt mestre como uma skill.

**Limite honesto:** modelos de 4B só dão conta de cards pequenos (até 3 arquivos). Em projetos maiores, divida mais os cards ou use um modelo maior no OpenCode.

## Fontes consultadas (dezembro de 2026)

- Hermes + Ollama: https://docs.ollama.com/integrations/hermes.md
- Hermes, guia Windows/WSL2: https://hermes-agent.nousresearch.com/docs/user-guide/windows-wsl-quickstart
- Hermes, CLI: https://hermes-agent.nousresearch.com/docs/user-guide/cli
- Hermes, arquivos de contexto: https://hermes-agent.nousresearch.com/docs/guides/tips
- OpenCode, agentes: https://opencode.ai/v1/docs/agents.md
- OpenCode, CLI: https://opencode.ai/docs/en/cli
- OpenCode com Ollama: https://github.com/p-lemonish/ollama-x-opencode e https://towardsdatascience.com/build-your-own-local-ai-coding-agent-with-gemma-4-and-opencode-2/
- Ollama, JSON ignorado com o raciocínio desligado: https://github.com/ollama/ollama/issues/14645
- CrewAI, versões de Python aceitas: https://raw.githubusercontent.com/crewAIInc/crewAI/main/lib/crewai/pyproject.toml
- Pydantic 2.12 e Python 3.14: https://pydantic.dev/articles/pydantic-v2-12-release.md
- LangGraph, limite de recursão: https://docs.langchain.com/oss/python/langgraph/errors/GRAPH_RECURSION_LIMIT.md
- Anthropic, Building Effective Agents: https://www.anthropic.com/research/building-effective-agents
- AutoGen em manutenção: https://github.com/microsoft/autogen
- Swarm substituído pelo Agents SDK: https://raw.githubusercontent.com/openai/swarm/HEAD/README.md
- Padrão de handoff no Obsidian: https://forum.obsidian.md/t/how-i-built-a-two-agent-ai-chief-of-staff-inside-obsidian-and-you-can-too/116508
- Memória compartilhada entre agentes: https://github.com/00PrabalK00/Continuum
