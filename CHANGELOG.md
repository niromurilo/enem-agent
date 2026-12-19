# Changelog

Todas as mudanças relevantes deste projeto são registradas aqui.
O formato segue [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e o
versionamento segue [SemVer](https://semver.org/lang/pt-BR/).

## [Não publicado]

### Corrigido

- **Injeção de HTML na renderização de imagens:** a URL em markdown
  `![alt](url)` é escapada antes de virar o marcador `[IMAGEN:...]` e
  desescapada antes da validação do host no filtro de imagens, impedindo que
  tags HTML entrem na página; URLs fora de `https://enem.dev` seguem
  descartadas.

### Alterado

- **Validação de questões geradas:** removido o validador por IA
  (`avaliar_com_ia`), um stub que sempre aprovava e não resolvia a questão, e o
  contrato `Parecer`. A validação automática agora usa apenas as regras de
  código; a aprovação final continua humana.

## [0.3.0] - 2026-12-17

### Adicionado

- **Exportar/importar histórico:** a página `/historico` (fora do modo demo)
  exporta em JSON (`formato: enem-agent/historico`, versão 1) e importa um
  arquivo com validação de campos, limite de 50.000 registros, mescla sem
  duplicar por `(sessao_id, id_questao, data)` e escrita atômica.
- **Atalhos de teclado:** A–E selecionam alternativas e Enter envia a resposta
  no simulado, sem sequestrar atalhos em campos de texto e controles.
- **Acessibilidade:** `aria-label` no progresso, `aria-live` nos campos
  dinâmicos e foco visível.
- **`python -m src.web` com argumentos:** o módulo aceita `--host`, `--port`,
  `--sem-navegador` e `--demo`, com os mesmos padrões do comando `web` da CLI.
  Testes cobrem o parser e o repasse para `executar()`.
- **Estudo de caso:** `docs/ESTUDO-DE-CASO.md` explica problema, arquitetura,
  a decisão de não usar IA na correção, trade-offs e o que seria feito diferente.
- **Galeria do README:** a tela do banco de questões entrou nas versões em
  português e inglês, com `alt` descritivo.
- **Ollama no Docker:** o Compose aceita `OLLAMA_BASE_URL` e `LLM_MODEL` e
  declara `host.docker.internal`; o README documenta o fluxo com o Ollama do
  host.
- **Testes de formatação web:** casos de URL de imagem, escape de HTML,
  negrito, marcador de imagem, datas e durações, incluindo entradas inválidas.

### Corrigido

- `formatar_duracao` não estoura mais `OverflowError` com valores como `inf`;
  entradas não finitas retornam `00:00`.

### Alterado

- Contagens de testes e cobertura atualizadas para 401 testes e 78,38% no
  README, README.en, CONTRIBUTING, docs/DECISOES e docs/ESTUDO-DE-CASO.
- CI atualizada para `actions/checkout@v5` e `actions/setup-python@v6`, que
  rodam em Node.js 24 e eliminam o aviso de depreciação do Node.js 20.

### Verificação

- 401 testes (5 de Ollama desselecionados), 78,38% de cobertura, Ruff e mypy
  limpos. O Docker não foi executado nesta máquina; a validação de Compose e
  build continua no CI.

## [0.2.1] - 2026-12-09

### Adicionado

- **Histórico de demonstração:** seed versionado em `data/exemplo_historico.jsonl`
  com três sessões (33% → 67% → 100%) carregadas no modo demo, sem ler nem gravar
  o histórico real do usuário. A página `/historico` explicita o modo demonstração.
- **Presets coerentes:** os atalhos de quantidade acima do total disponível são
  desabilitados no formulário de novo simulado, com título explicativo.

### Corrigido

- **Textos pt-BR:** pluralização de “questão/questões” e “ocorrência/ocorrências”
  no relatório; rótulos de área acentuados na revisão, no histórico e nas
  sugestões; “Com nível classificado” na CLI; rótulo “sem questão no último
  simulado” na variação por área.
- **Questões de exemplo:** acentos corrigidos em `data/exemplo.json` (“está”,
  “tênis”, “após”, “pôs”, “advérbio”, “negação”, “Física”, “retilíneo”, “Qual é”,
  “Distância = velocidade × tempo”).
- **Mobile:** eliminação do scroll horizontal da home em 375 px (brilho do hero
  escondido e elementos decorativos contidos).

### Verificação

- 335 testes, 77,78% de cobertura, Ruff e mypy limpos, validação no navegador em
  375 px.

## [0.2.0] - 2026-12-09

### Adicionado

- **Retomada de simulado:** sessões em andamento são salvas em
  `data/user/sessoes_ativas/` com escrita atômica e TTL de 6 horas. A home
  mostra “Continuar simulado” com progresso e filtros, o cookie auxiliar
  `enem_ultima_sessao` permite encontrar a sessão e o texto de `novo.html`
  passou a descrever o comportamento real.
- **Evolução no histórico:** a página `/historico` ganhou um gráfico em
  HTML/CSS puro com os últimos 10 simulados, comparação em p.p. com o
  anterior, variação por área e sequência de simulados com 60% ou mais.
- **Revisão no relatório:** o relatório ao vivo e o histórico agora listam as
  questões respondidas com enunciado, alternativas, sua resposta, gabarito,
  explicação e tipo de erro. Questões que saíram do banco local mostram um
  aviso em vez de quebrar a página.
- **Banco navegável:** a página `/banco` ganhou busca textual sem acentos,
  filtros de ano/área/nível, lista paginada e detalhe da questão com gabarito
  e explicação sob demanda, sem alterar a correção do simulado.
- **System prompt externo no eval:** `evals/avaliar_acerto.py` aceita
  `--system-prompt-arquivo`, `--formato-livre` e `--rotulo` para comparar
  prompts de resolução completa sem perder o parser de letra.
- **Arquitetura da IA documentada:** `docs/ARQUITETURA-IA.md` explica por que
  o simulado oficial não usa IA para corrigir, o que o eval mede e como seria
  um banco de questões geradas com validação independente.
- **Avaliação de acerto de gabarito:** `evals/avaliar_acerto.py` mede quantas
  questões oficiais o modelo acerta de fato (não apenas se o JSON é válido),
  com amostra balanceada por área, intervalo de confiança de 95%, latência,
  recortes por área/ano e teste de memorização com alternativas embaralhadas.
- **Catálogo de modelos locais:** `docs/MODELOS.md` verifica nomes e tamanhos
  no catálogo do Ollama e registra o que faz sentido neste hardware (8B é o
  limite prático; 12B–14B não são recomendados).
- **Fase 2 — simulado + relatório:** simulado web com correção imediata,
  classificação de erro e relatório por área, nível, habilidade e tipo de erro.
- **Relatório histórico:** os cards do histórico e os “Últimos simulados” reabrem
  o relatório reconstruído a partir de `data/user/historico.jsonl`.
- **Questões com figura:** enunciado e alternativas renderizam imagens via proxy
  restrito a `enem.dev`, sem duplicar a figura.
- **Fila e ciclo:** fila de tarefas com trava anti-duplicação, comando `aprovar`
  e ciclo autônomo `gerar → validar → aprovada_auto → planejar` (o simulado
  interativo saiu do ciclo na T-015).
- **Planejador (T-013):** lê o relatório mais recente, escolhe as três
  habilidades com menor taxa de acerto e cria tarefas de geração na fila; sem
  relatório, usa três tópicos padrão.
- **Travas globais (T-014):** `max_rodadas`, orçamento diário de chamadas
  persistido em `data/estado.json`, bloqueio por falhas repetidas
  (`sem_progresso_limite`) e `parar.flag` com caminho lido de `config.json`.
  `gerar_varios_topicos` passa a respeitar o limite de rodadas e a parar em
  ciclos bloqueados/interrompidos.
- **Ciclo autônomo (T-015a/b):** o comando `ciclo` gera, valida, marca as
  questões como `aprovada_auto` (sem liberar para o simulado) e chama o
  planejador para enfileirar as próximas tarefas. O simulado interativo saiu do
  ciclo.
- **Documentação de estudo e de agentes:** `GUIA_ESTUDO.md` e
  `src/loop_agent/CONVERSA_AGENTES.md`.
- Dockerfile e `docker-compose.yml` com modo demonstração por padrão e volume
  persistente para o histórico local.
- Templates de issue e pull request, `ROADMAP.md` e issues `good first issue`.
- README em inglês (`README.en.md`) e documento de arquitetura com diagramas
  Mermaid (`docs/ARQUITETURA.md`).

- **Teste do prompt de resolução verificável:** na mesma amostra de 20
  questões, o prompt externo fez 14/20 (70,0%) contra 13/20 (65,0%) do
  baseline, com 3 ganhos e 2 perdas (McNemar p=1,0) e 111,2 s por questão
  contra 16,4 s. Não foi promovido; detalhes em `docs/MODELOS.md`.

### Alterado

- Blueprint `rotas` dividido em `src/web/rotas/` (`comum`, `simulados`, `painel`
  e `geracao`), mantendo os endpoints usados pelos templates.
- Quantidade de questões limitada a 50 no servidor e no cliente, com aviso
  quando o pedido excede o disponível.
- Contagens de filtro passam a usar os mesmos critérios do simulado
  (alternativas completas e figura opcional).
- O contrato `QuestaoGerada` passou a validar a saída real do gerador; o schema
  intermediário morto `_QuestaoSaida` foi removido.
- A fila explicita seu próprio vocabulário de status (`StatusFila`) e o separa
  do ciclo de planejamento de `Tarefa`.
- A injeção do gerador usa `chamar_llm_texto_fn` de verdade; o parâmetro antigo
  `chamar_llm_json_fn` era ignorado.
- `opencode.json` alinhado para `ollama/qwen3:8b`, o mesmo modelo de
  `config.json` e `.env`.
- **Prioridade revista (08/12/2026):** geração de questões e otimização do
  acerto da IA foram adiadas; o banco oficial é suficiente. O foco passa a ser
  UI e experiência de estudo. O escopo do tutor com fallback externo fica
  arquivado, sem implementação.

### Corrigido

- Tipagem das rotas web (`comum.py` e `simulados.py`) ajustada com `cast`
  após `abort(404)`, restaurando o `mypy` verde; gate com 268 testes e 76,39%.

- O comando `ciclo` não marca mais `aprovada_humana` automaticamente nem abre
  simulado interativo; a liberação para o simulado continua humana.
- `salvar_questao_gerada` atualiza a questão pelo `id_questao` em vez de
  duplicá-la, permitindo a transição `aprovada_auto` → `aprovada_humana`.
- Contagens de habilidade e de área alinhadas ao que o simulado entrega.
- Figura duplicada no quiz removida: o enunciado é a única fonte da imagem.
- Histórico não perde mais o relatório quando a sessão em memória expira.
- Cookie `enem_sid` é gravado por simulado (`Path=/simulado/<id>`), `HttpOnly`,
  `SameSite=Lax` e `Secure` em HTTPS; valores não-ASCII são saneados.
- Relatório e histórico toleram registros antigos com `tempo_s` inválido.
- Ordenação de níveis com valor ausente (`None`) não quebra mais as sugestões
  de revisão.
- Caminho do cofre unificado em `ENEM_VAULT`; planejador e relatório deixam de
  apontar para `Documents/Segundo Cérebro`.
- Planejador ignora relatórios de geração e usa apenas relatórios de simulado
  (`tipo: relatorio-simulado`), evitando esconder o último desempenho real.
- `Parecer` rejeita estados incoerentes (aprovado com problemas ou reprovado
  sem problemas); `Resultado.sucesso` exige `status == "concluido"`.
- Rotas Flask dispensam `assert` após `abort(404)`: o mypy já reconhece
  `abort` como `NoReturn`, e o Bandit não sinaliza mais B101.
- `pydantic` foi declarado no `requirements.txt`; a ausência da dependência
  quebrava a coleta dos testes no CI antes mesmo de o pytest executar.
- O smoke do Ollama usa `qwen3:8b` por padrão (`OLLAMA_SMOKE_MODEL` permite
  trocar); `qwen3:4b` entra em modo de raciocínio no caminho de texto e estoura
  o limite de tokens antes de responder a letra.

### Qualidade

- 239 testes automatizados.
- Cobertura de 76,38%, acima do gate mínimo de 70%.
- `ruff check .` e `mypy src` verdes.

## [0.1.0] - 2026-12-01

### Adicionado

- Simulado no terminal com filtros por ano, área, nível e habilidade.
- Interface web local em Flask: montagem de simulado, correção imediata,
  classificação de erro, relatório, histórico, banco de questões e revisão de
  questões geradas por IA.
- Modo demonstração com três questões de exemplo (`python main.py web --demo`),
  sem depender do download do banco oficial. As sessões de exemplo não entram no
  histórico local.
- Identidade visual do modo demo: faixa global, rótulos “Exemplo”, contraste
  corrigido no hero e estado vazio orientando a baixar o banco oficial.
- Capturas reais da interface, GIF de 15 segundos, vídeo MP4 e preview social
  1280×640 em `docs/assets/`.
- Pipeline de download e conversão de 1.251 questões oficiais do ENEM (2017–2023).
- Vínculo com os microdados do INEP para nível e habilidade das questões de 2023.
- Gerador de questões com Groq como backend principal e Ollama como fallback offline.
- Relatório de desempenho por área, nível, habilidade e tipo de erro.
- Histórico compartilhado entre terminal e interface web em `data/user/historico.jsonl`.

### Qualidade

- 97 testes automatizados, com CI em Python 3.11, 3.12 e 3.13.
- Lint com Ruff, análise estática com Bandit e auditoria de dependências com pip-audit.
- Testes de segurança para redação de segredos, sanitização e proteção da interface web.

### Segurança e privacidade

- `.env`, dados locais, relatórios internos e artefatos de avaliação fora do Git.
- Interface web escutando em `127.0.0.1` por padrão, com CSP e proteção cross-site.
- Política de referrer `same-origin`: mantém a privacidade e evita que o navegador
  envie `Origin: null` nos formulários, o que bloqueava a própria interface.
- Sessões de simulado mantidas em memória; nenhuma telemetria.
