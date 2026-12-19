# Decisões de Projeto — enem-agent

## Decisões gerais

- O escopo deste repositório é apenas o `enem-agent`.
- Questões geradas pela IA só entram no simulado após serem marcadas como verificadas pelo usuário.
- Não subir provas oficiais do INEP para o GitHub; guardar localmente e apontar link oficial.
- `data/raw/` e `data/processed/` não versionados (`.gitignore` blindado).
- `data/user/` no `.gitignore` (arquivos de usuário locais: historico.jsonl, geracoes.jsonl, questoes_geradas.json).
- `.env` nunca commitado; apenas `.env.example` com valores seguros/falsos.
- Não versionar questões, imagens, cache ou histórico.
- Commits pequenos e descritivos; releases marcadas por tag na branch `main`.

## Decisões da Etapa 1 (dados)

- Anos da API enem.dev: 2009 a 2023; baixados 2017–2023.
- Total de questões baixadas: 1.251 (2017: 183, 2018: 182, 2019: 179, 2020: 180, 2021: 183, 2022: 183, 2023: 178 após deduplicação).
- Duplicatas no cache (números 50, 100, 150) são idênticas — corrigido com deduplicação por (ano, número, idioma).
- Lacunas de número existem na API bruta (não erro do downloader) — documentadas, não corrigidas.

## Decisões da Etapa 2 (níveis)

- Níveis só calculados para 2023 (microdados INEP disponíveis); 2017–2022 ficam com `nivel = nao_classificado`.
- 2 questões com gabarito divergente (posições 4 e 164) não recebem parâmetro B nem habilidade.
- Correção de área: CO_PROVA é por área, não por dia — 17 áreas corrigidas usando SG_AREA do INEP.
- Não aplicar ligação automática para 2017–2022 (sem CSVs disponíveis).

## Decisões da Etapa 3 (simulado)

- Etapa 3: só questões sem figura por padrão; `--com-figuras` inclui as demais.
- Questões com imagem são excluídas do simulado por padrão. Use `--com-figuras` para incluí-las (cerca de 28% a 40% das questões têm imagem).

## Decisões da Etapa 4 (gerador IA)

- Gerador usa IA com três provedores: **Groq (nuvem, principal)**, **OpenRouter (nuvem, fallback)** e **Ollama (local, fallback)**.
- Groq `openai/gpt-oss-120b` como padrão; Ollama `qwen3:8b` como fallback offline.
- Medição real (5 gerações por modelo, `evals/benchmark_geracao.py`):
  - Groq `openai/gpt-oss-120b`: 5/5 JSON válido (100%), 1,66s em média.
  - Groq `openai/gpt-oss-20b`: 5/5 (100%), 0,92s em média.
  - Ollama `qwen3:4b`: 5/5 (100%), 74,6s em média.
  - Groq `qwen/qwen3.8-27b`: 2/5 (40%); as 3 falhas foram HTTP 429 (limite de 1.000 tokens de saída/min). Não usar em lote.
- `LLM_PROVIDER=auto` tenta Groq quando `GROQ_API_KEY` existe; se a chamada falhar, tenta OpenRouter (se houver chave) e depois o Ollama local. Um provedor explícito não envia prompts locais para a nuvem.
- Questões geradas ficam com `nivel = nao_classificado`; o campo `dificuldade` não é mais solicitado ao modelo (removido do schema e do prompt).
- Groq usa `response_format={"type":"json_object"}`; Ollama usa `format` com JSON schema + `think:false` + `num_predict 1500`.
- `qwen3:8b` permanece como fallback local padrão; `qwen3:4b` e `qwen3.5:4b`
  ficam disponíveis para testes pontuais.
- O gerador é para geração em lote, sem meta de tempo interativa.

## Decisões de fechamento (v0.1)

- A branch pública é `main`.
- O histórico publicado não inclui as branches de backup com microdados do INEP.
- O push publica apenas a `main`; branches antigas permanecem locais.

## Decisões da interface web (v0.1)

- Interface em Flask, local, escutando em `127.0.0.1` por padrão.
- Sessões de simulado em memória; histórico em `data/user/historico.jsonl`, no mesmo formato usado pelo terminal.
- Templates Jinja com CSP restritiva, proteção cross-site nos formulários e sanitização de texto das questões.
- “Não classificado” é tratado como ausência de classificação de dificuldade, não como quarto nível.
- Filtro de habilidade exige ou infere a área, porque o mesmo código H1–H30 se repete entre áreas.
- A interface não substitui o terminal: os dois compartilham o mesmo banco e o mesmo histórico.
- O blueprint `rotas` foi dividido em `src/web/rotas/` por área funcional (comum, simulados, painel e geração), mantendo os endpoints `rotas.*` usados pelos templates.

## Decisões da Fase 2 (integração simulado + relatório)

- Cada simulado tem seu próprio cookie `enem_sid`, com `Path=/simulado/<id>`. Isso permite manter dois simulados abertos no mesmo navegador sem que um invalide o outro.
- O cookie é `HttpOnly`, `SameSite=Lax` e usa `Secure` quando a requisição é HTTPS.
- A quantidade de questões é limitada a 50 no servidor e no cliente.
- O relatório histórico é reconstruído a partir de `data/user/historico.jsonl` e tolera registros antigos com `tempo_s` inválido.
- Questões com figura aparecem no enunciado e nas alternativas, com proxy de imagem restrito a `enem.dev`.
- O relatório histórico não exige cookie; ele fica acessível a quem já tem acesso à instância local.

## Decisões da Fase 3 (planejador)

- O planejador lê o relatório mais recente e ordena as habilidades pela menor taxa de acerto.
- São criadas até três tarefas por execução, com `origem: planejador`; o planejador não gera questões diretamente.
- Se não houver relatório ou dados por habilidade, o planejador usa três tópicos padrão (funções do 2º grau, fotossíntese e Revolução Industrial) para não travar o ciclo.
- A aprovação humana continua obrigatória: questões geradas só entram no simulado com status `aprovada_humana`.
- **Ciclo autônomo (T-015, decidido e implementado em 05/12/2026):** o ciclo usa o status separado `aprovada_auto` para questões validadas automaticamente. Esse status **não** entra no simulado; apenas `aprovada_humana` entra. A etapa de simulado interativo saiu do ciclo autônomo. A T-015 foi dividida em T-015a (fiação com planejador e travas), T-015b (teste de integração com modelo falso) e T-015c (smoke real opcional); T-015a/b estão implementados e T-015c é opcional.
- O ciclo chama o planejador ao final para enfileirar as próximas tarefas. Se não houver relatório de simulado, o planejador usa os tópicos padrão.
- `salvar_questao_gerada` faz upsert por `id_questao`: atualizar uma questão `aprovada_auto` para `aprovada_humana` não cria duplicata.
- O planejador considera apenas arquivos com `tipo: relatorio-simulado`; relatórios de geração são ignorados.

## Decisões da Fase 3 (travas globais)

- `max_rodadas` é o nome canônico da trava de rodadas; `max_rodadas_por_ciclo` continua aceito como nome legado em `config.json`.
- O orçamento diário (`orcamento_chamadas_dia`) conta uma unidade por tentativa lógica de geração, persistida em `data/estado.json` com a data; retries internos do provedor não são contados individualmente. O contador zera automaticamente quando o dia muda.
- `sem_progresso_limite` (padrão 3) bloqueia o ciclo após falhas consecutivas com a mesma assinatura — mesmo erro de geração ou mesmos problemas de validação. Uma aprovação ou um erro diferente reinicia a contagem.
- `parar_flag` é lido de `config.json`; caminhos relativos são resolvidos a partir da raiz do repositório. A flag é verificada antes de cada tentativa, entre geração e validação e entre rodadas de `gerar_varios_topicos`.
- `gerar_varios_topicos` respeita `max_rodadas` e para quando um ciclo retorna `bloqueado` ou `interrompido`.
- `Resultado` passou a expor `status`: `concluido`, `incompleto`, `bloqueado` ou `interrompido`.

## Decisões da revisão da Fase 3 (08/12/2026)

- `QuestaoGerada` deixou de ser um contrato apenas de teste: o gerador valida a
  questão montada com `QuestaoGerada.model_validate(...)` antes de devolvê-la.
  O dicionário persistido continua sendo o formato de armazenamento; o contrato
  é a barreira de entrada. O schema intermediário morto `_QuestaoSaida` foi
  removido.
- `Parecer` exigia coerência: aprovado não podia listar problemas, reprovado
  precisava listar ao menos um, e a justificativa não podia ser vazia. O
  contrato foi removido em 19/12/2026 junto com o validador por IA (T-038).
- `Resultado.sucesso` é `True` se e somente se `status == "concluido"`;
  `incompleto`, `bloqueado` e `interrompido` implicam `sucesso=False`.
- A fila tem um ciclo de vida próprio (`StatusFila`: `pendente`,
  `em_andamento`, `concluido`, `falhou`), separado do ciclo de planejamento de
  `Tarefa` (`todo`, `doing`, `review`, `done`, `blocked`). As constantes de
  `fila.py` são a fonte única do vocabulário da fila.
- A injeção de modelo no gerador usa `chamar_llm_texto_fn` e é realmente
  aplicada; o orquestrador passa `chamar_llm_texto` ou o fake recebido.
- `opencode.json` foi alinhado para `ollama/qwen3:8b`, o mesmo modelo padrão de
  `config.json` e `.env`; `qwen3-4b-16k` não existe nos manifests locais.
- Rotas Flask não usam `assert` após `abort(404)`: o mypy já reconhece `abort`
  como `NoReturn`, e o Bandit reprova `assert` em código de produção (B101).
- `pydantic` é dependência de runtime declarada no `requirements.txt`; o CI
  instala apenas os requirements e a ausência dela quebrava a coleta dos testes.
- O smoke do Ollama usa `qwen3:8b` por padrão. `qwen3:4b` responde em modo de
  raciocínio no caminho de texto (sem `format`) e não serve para o teste de
  resolução com poucos tokens; `OLLAMA_SMOKE_MODEL` permite trocar o modelo.
- A chave Groq local retornou HTTP 401 em 08/12/2026 e foi esvaziada no `.env`
  (não versionado); em `auto`, o cliente passa a usar OpenRouter e Ollama. Uma
  chave nova pode ser preenchida em `GROQ_API_KEY` quando estiver válida.

## Decisões da avaliação de acerto (08/12/2026)

- A métrica de qualidade dos modelos é **acerto de gabarito** em questões
  oficiais, não apenas JSON válido ou latência. O benchmark de geração continua
  útil para formato, mas não decide a promoção de um modelo.
- A amostra padrão usa as 778 questões oficiais sem imagem, com as cinco
  alternativas e gabarito, balanceada por área e determinística por seed. O
  relatório traz IC95 de Wilson, acerto por área/ano e os erros individuais.
- **`qwen3:8b` é o baseline local.** `qwen3.5:4b` é a alternativa de velocidade.
  Nenhum modelo novo entra como padrão sem superar o baseline por pelo menos
  5 p.p. na mesma amostra, com comparação pareada em pelo menos 100 questões e
  sem queda relevante em alguma área. Com 20 questões o resultado é piloto:
  o IC95 é largo demais para promover modelo.
- **Piloto inicial (08/12/2026, seed 42, n=20):** `qwen3:8b` acertou 13/20
  (65,0%, IC95 43,3–81,9), com 16,4 s por questão e nenhuma falha técnica.
  Por área: Linguagens 5/5, Humanas 4/5, Matemática 2/5, Natureza 2/5. No modo
  embaralhado, acertou 14/20 (70,0%, IC95 48,1–85,5); não houve queda, então
  esta amostra não mostra memorização do gabarito. Os relatórios ficam em
  `evals/acerto/`; o resultado é ponto de partida, não veredito.
- **Prompt de resolução verificável (08/12/2026, n=20):** testado como
  variante externa no mesmo `qwen3:8b` e mesma amostra; 14/20 (70,0%, IC95
  48,1–85,5) contra 13/20 do baseline. Três questões melhoraram e duas
  pioraram (McNemar exato p=1,0); o custo subiu de 16,4 s para 111,2 s por
  questão. Não há evidência de ganho: o prompt não é promovido e o baseline
  simples continua no runtime. O eval mantém `--system-prompt-arquivo` para
  novos testes.
- Neste hardware (i5-1135G7, 20 GB de RAM, Iris Xe integrada), 8B é o limite
  prático. `gemma4:12b`, `ministral-3:14b` e `phi3:14b` cabem na memória, mas
  não são recomendados para uso interativo. A tabela do Gemini é de modelos
  locais, não de provedores novos; Groq, OpenRouter e Ollama continuam sendo
  os provedores.
- Correções de nomes: o catálogo tem `ministral-3:8b` e `ministral-3:14b`
  (não `ministral` nem “Ministral 12B”); `gemma4:12b` e `qwen3.5:9b` existem.
- Para separar resolução de memorização, a mesma amostra deve ser rodada com
  `--embaralhar`; uma queda grande de acerto indica contaminação pelo gabarito
  público. A decisão final deve usar uma amostra não usada no ajuste do prompt.

## Decisões de arquitetura da IA (08/12/2026)

> **Atualização (08/12/2026):** as decisões desta seção sobre geração e piloto
> foram **adiadas**; ver “Decisões de produto” abaixo. O simulado continua
> corrigindo pelo `gabarito` do banco.

- O simulado de questões oficiais corrige pelo `gabarito` armazenado; não
  chama LLM. A correção é determinística e depende da qualidade do dado de
  origem, não da capacidade do modelo local.
- O eval de acerto mede a capacidade de **resolução** do modelo, não o fluxo
  de correção do aluno. Ele serve para decidir geração, explicação e validação.
- Questões geradas: o modelo cria enunciado, alternativas, gabarito e
  explicação; o validador por IA foi removido em 19/12/2026 (T-038) e a
  validação automática usa apenas regras de código. A aprovação humana continua
  obrigatória. O risco atual é um gabarito gerado errado passar pelas regras
  de formato.
- A proposta de banco com 1.000 questões geradas por um modelo mais forte é
  um complemento, não um substituto das questões oficiais. O pipeline deve ser
  offline, com validação por regras e revisão humana por amostragem; a IA
  local apenas consulta, explica e acompanha o aluno.
- O NotebookLM não é uma API de geração em lote. Qualquer API paga é uma
  exceção explícita ao princípio “local por padrão, grátis” e precisa de teto
  de custo e aprovação humana.
- O piloto começa com 30–50 questões validadas, não com 1.000; o card T-019
  passa a revisão antes de qualquer mudança de runtime.

## Decisões de produto (08/12/2026)

- **Geração de questões e aumento de acerto da IA ficam adiados.** O banco
  oficial tem 1.251 questões (778 utilizáveis sem figura), volume suficiente
  para o simulado atual. Não há justificativa para gerar mais questões nem
  para continuar otimizando o modelo local neste momento.
- O simulado oficial continua corrigindo pelo `gabarito` do banco, sem LLM.
  O eval de acerto permanece como ferramenta de medição, não como prioridade
  de produto.
- O escopo do tutor com fallback externo fica arquivado, sem implementação,
  para eventual retomada.
- O foco passa a ser **UI e experiência de estudo**: revisar as questões do
  simulado no relatório, navegar pelo banco, retomar simulado em andamento e
  acompanhar a evolução no histórico.

## Decisões de UI (08/12/2026)

- **Retomada com persistência local:** as sessões ativas são gravadas em
  `data/user/sessoes_ativas/` como JSON por sessão, com escrita atômica e TTL
  de 6 horas. `create_app` sem `ENEM_SESSOES_DIR` continua em memória, o que
  mantém testes e modo demo isolados; a execução normal passa o diretório.
- **Dois cookies com papéis distintos:** `enem_sid` continua restrito a
  `/simulado/<id>` e autoriza a sessão; `enem_ultima_sessao` usa `Path=/`,
  `HttpOnly` e `SameSite=Lax` apenas para a home oferecer “Continuar simulado”.
  Sessão finalizada, expirada ou inexistente limpa o cookie auxiliar.
- **Snapshots não sobrevivem à finalização:** ao finalizar ou encerrar, o
  arquivo da sessão é removido; o histórico JSONL continua sendo a única
  persistência de longo prazo.
- **Evolução read-only no histórico:** `montar_evolucao` agrega no máximo 10
  sessões em ordem cronológica, compara o último simulado com o anterior em
  p.p., calcula variação por área e sequência de notas ≥ 60%. O gráfico é
  HTML/CSS puro, sem JavaScript nem biblioteca.

## Decisões de qualidade (v0.1)

- `main` é a única branch pública e a release é marcada por tag anotada (`v0.2.0`).
- O CI roda Ruff, mypy, pytest com cobertura mínima de 70% e auditoria de segurança em Python 3.11, 3.12 e 3.13.
- A cobertura atual é de 78,38% (401 testes), com testes de CLI, web, demo, relatório e cliente de IA usando fixtures simuladas.
- `mypy` cobre `src/` e é executado antes dos testes; as rotas novas devem manter a tipagem limpa.
- Documentação pública em português (`README.md`, `docs/`) e visão geral em inglês (`README.en.md`).

## Decisões de infraestrutura (v0.1)

- Docker é **opcional**: a instalação com Python é o caminho principal e nenhuma funcionalidade depende do container.
- A imagem usa Python 3.12 slim, roda como usuário `app` (não-root) e valida o Compose no CI.
- O volume `enem-user` guarda o histórico local; `data/processed` é montado somente para leitura no modo completo.
- O container sobe em modo demonstração por padrão para permitir testar a interface sem baixar o banco oficial.

## Estratégia de IA — baixo custo / sem custo

- **Groq é o backend principal** para geração de questões; OpenRouter (nuvem) e Ollama (local) são os fallbacks.
- Provedores gratuitos avaliados (sem cartão ou com crédito gratuito inicial): Groq, OpenRouter, Google AI Studio, SambaNova Cloud, Cerebras, NVIDIA NIM, Cloudflare Workers AI, GitHub Models, Cohere, DeepSeek, xAI.
- **Regra de escolha**: selecionar o provedor/modelo com base em medição real (velocidade, taxa de JSON válido, custo zero ou quase zero). Documentar medições em `evals/`.
- **Fallback real (07/12/2026):** `chamar_llm_json` e `chamar_llm_texto` percorrem Groq → OpenRouter → Ollama; antes, o loop chamava apenas o provedor efetivo e não fazia fallback. O teste do OpenRouter com `nvidia/nemotron-3-ultra-550b-a55b:free` gerou uma questão completa em 18,6s, com gabarito coerente com a explicação.
- **Limite do modelo local:** o `qwen3:8b` sem raciocínio gerou uma questão em ~138s, mas marcou gabarito C enquanto a própria explicação chegava a 5 (alternativa A). Ele permanece como fallback offline e suas questões exigem revisão humana; não é usado como gerador principal.

## Correção de segurança (19/12/2026)

- **Injeção de HTML na imagem em markdown (T-037):** `renderizar_texto` agora escapa a URL com `html.escape(..., quote=True)` antes de montar o marcador `[IMAGEN:url|alt]`. O filtro `processar_imagens` desfaz o escape com `html.unescape` antes de `url_imagem_segura` validar o host e gerar a URL do proxy; hosts fora de `https://enem.dev` continuam descartados. Coberto por testes de regressão em `tests/test_web_formatacao.py` e `tests/test_web.py` (404 testes na suíte).

## Decisão de 19/12/2026 (T-038)

- O validador por IA de questões geradas (`avaliar_com_ia`) foi **removido**:
  era um stub que sempre aprovava, não resolvia a questão e só acrescentava
  custo. O contrato `Parecer`, usado só por ele, também saiu.
- `validar_questao(questao, estado)` agora executa apenas as regras em código e
  devolve `(aprovado, problemas)`. O orquestrador não precisa mais receber um
  cliente de LLM para validar, e a aprovação final continua humana.
- Discurso do projeto: **validação por regras + revisão humana**, sem prometer
  um validador por IA.
- Gate: `401 passed, 5 deselected` (78,31% de cobertura local), Ruff e mypy
  limpos.

## Registro de continuidade

- Pipeline de dados corrigido: deduplicação por `(numero, idioma)`, enunciado com `context` + `alternativesIntroduction`, `area_inep` e `comando_questao`.
- Dados processados regenerados: 1.251 questões oficiais no total. 2023 ficou com 178 questões e 98,9% de ligação aos itens do INEP nos dois dias.
- O simulado exclui questões sem todas as alternativas A-E; questões com imagem continuam fora por padrão. Com os filtros padrão, o banco oferece 778 questões para o simulado.
- Backend Groq implementado com fallback automático para OpenRouter e Ollama. Medição: 100% de JSON válido em 5 gerações com `openai/gpt-oss-120b` (1,66s médios).
