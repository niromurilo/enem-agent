# Como o agente usa IA (e por que o simulado não “chuta” o gabarito)

Atualizado em 08/12/2026.

## Resposta curta

O simulado de questões **oficiais** não pede para a IA descobrir a resposta. O
gabarito já está no banco e a correção é uma comparação de letras. A IA local
entra em outros três lugares:

1. gerar questões novas (com gabarito e explicação);
2. escrever a recomendação de estudo no relatório;
3. no futuro, validar questões geradas — hoje esse validador está desligado.

O eval de acerto de gabarito mede a capacidade do modelo de **resolver** uma
questão. Isso não é o fluxo de correção do aluno: é um teste da qualidade do
modelo que gera questões e explicações. Se ele acerta 65% das questões
oficiais, ainda pode gerar gabaritos errados; por isso a aprovação humana
continua obrigatória.

## Quem decide a resposta em cada fluxo

| Fluxo | Fonte da resposta | Usa IA para corrigir? |
|---|---|---|
| Simulado oficial (terminal ou web) | campo `gabarito` do banco | **Não** |
| Questão gerada | modelo gerador + regras + revisão humana | Sim, na geração |
| Explicação/recomendação | banco ou IA com contexto | Sim, sem alterar o gabarito |
| Eval de acerto | o modelo resolve a questão | Sim, é o teste |

### Simulado oficial

- `src/data_enem.py` importa as questões da API pública e grava o `gabarito`.
- `src/inep_microdados.py` cruza a questão com o gabarito oficial do INEP.
- `src/quiz.py` (`aplicar_simulado`) lê `questao["gabarito"]` e compara com a
  resposta do aluno.
- `src/web/sessoes.py` (`SessaoStore.responder`) faz a mesma comparação.
- Nenhum desses caminhos chama LLM.

A correção é determinística, mas depende da qualidade do gabarito armazenado.
Se o dado de origem estiver errado, a correção estará errada — por isso a
importação e a validação dos dados oficiais importam.

### Questões geradas

- `src/loop_agent/gerador.py` pede ao modelo enunciado, cinco alternativas,
  gabarito, explicação e assunto em uma única chamada.
- `src/loop_agent/validador.py` valida formato, alternativas, área, tamanho e
  duplicata. O validador por IA está desabilitado: `avaliar_com_ia` devolve
  aprovado sem resolver a questão.
- A questão recebe `validada_auto` e só entra no simulado depois da aprovação
  humana (`verificada: sim` / `aprovada_humana`).

Ou seja: hoje o gabarito gerado é confiado após as regras de formato. Não há
uma segunda resolução independente. É justamente esse o risco que o eval de
acerto ajuda a medir.

### Relatório

`src/loop_agent/relatorio.py` calcula os números em código e usa a IA apenas
para escrever a recomendação textual. A IA não altera acertos nem gabaritos.

### Eval de acerto

`evals/avaliar_acerto.py` monta um prompt com enunciado, alternativas e pede
a letra. Ele não consulta o gabarito durante a resposta: o gabarito é usado
depois, para conferir. Se o eval consultasse o gabarito, mediria o banco, não
o modelo.

O eval responde a duas perguntas:

- “Se este modelo gerar uma questão, qual a chance de ele sustentar o
  gabarito?”
- “Vale trocar o modelo ou o prompt?”

Ele não responde “qual é o gabarito da questão 2023-84?” — para isso, o
simulado já consulta o banco.

## “A IA não deveria consultar o banco?”

No simulado oficial, quem consulta é o código, não a IA. `carregar_questoes`
lê os JSONs de `data/processed/` e `data/user/questoes_geradas.json` (apenas
`verificada == "sim"`); `aplicar_simulado` e `SessaoStore.responder` comparam
a letra com o campo `gabarito`. Nenhum desses caminhos chama LLM.

Para um tutor conversacional, o desenho certo é **retrieval**:

1. o aluno pergunta sobre uma questão ou assunto;
2. o app busca no banco por id, ano, área ou assunto;
3. o app passa enunciado, alternativas, gabarito e explicação para o modelo;
4. o modelo explica, dá dicas e acompanha, mas não altera o gabarito;
5. se não encontrar, diz que não encontrou em vez de inventar.

Não é preciso dar SQL livre ao modelo. Uma função read-only de busca resolve;
SQL gerado por LLM adiciona risco de injection, consulta errada e vazamento.
JSON resolve o volume atual; SQLite entra se o banco crescer ou se a busca
por assunto/histórico ficar pesada.

Questões geradas seguem o mesmo desenho, com uma diferença: o gabarito foi
criado pela IA, então precisa de validação e revisão humana antes de ser
tratado como verdade no banco.

## A proposta de um banco de 1.000 questões geradas

> **Status: adiada em 08/12/2026.** O banco oficial (1.251 questões, 778
> utilizáveis sem figura) foi considerado suficiente. A geração de questões e
> a otimização do acerto do modelo local saíram do foco; a prioridade passou a
> ser UI e experiência de estudo. O texto abaixo fica como referência para uma
> eventual retomada.

A ideia de separar **fonte da verdade** (banco) de **interface** (IA) é boa.
É o que o projeto já faz com as questões oficiais. O caminho seria:

1. gerar questões com um modelo forte, offline, em lotes pequenos;
2. validar regras + um segundo modelo independente + amostra humana;
3. guardar gabarito, explicação e provenance;
4. deixar a IA local consultar, explicar, dar dicas e acompanhar o aluno;
5. nunca deixar a IA local mudar a letra do gabarito.

### O que faz sentido

- Questões oficiais continuam sendo a referência para simulados e avaliação.
- Questões geradas entram como volume extra de prática, depois de validadas.
- A IA local deixa de ser “dona” da resposta e passa a ser tutora: recupera a
  questão, o gabarito, a explicação e o histórico do aluno.
- O banco pode ter questões de vários níveis e assuntos, com curadoria.

### O que não faz sentido

- “Gerar 1.000 e salvar” sem validação. Modelo forte também erra, e o erro
  fica congelado no banco.
- Usar o NotebookLM como API de geração em lote. Ele é um caderno de pesquisa
  e redação; não oferece uma API pública para gerar 1.000 questões com saída
  estruturada. Dá para usar para estudar e redigir, não para automatizar o
  pipeline.
- Usar o mesmo modelo para gerar e validar. Os erros se correlacionam; é
  melhor um segundo modelo de família diferente, ou revisão humana.
- Introduzir API paga sem decisão explícita. O `AGENTS.md` diz “local por
  padrão, grátis; nada de API paga”. Uma exceção é possível, mas precisa ser
  registrada, com teto de custo e sem quebrar o runtime local.
- Substituir as questões oficiais por sintéticas. O ENEM real é a melhor
  referência de estilo e dificuldade; use as oficiais para avaliar e as
  geradas para praticar.

### Pipeline recomendado (piloto)

1. Gerar **30–50** questões, não 1.000, com um modelo forte via API com JSON
   schema (ou manualmente, se não houver API).
2. Validar regras: cinco alternativas, gabarito A–E, tamanho, área, duplicata.
3. Validar com um segundo modelo, sem ver o gabarito; comparar a letra e a
   explicação.
4. Revisar uma amostra humana (por exemplo, 20%) e corrigir ou descartar.
5. Guardar provenance e status; só entra no simulado o que for aprovado.
6. Medir: concordância do validador, erros encontrados na revisão, tempo e
   custo por questão.
7. Se a qualidade se mantiver, escalar para 100–200 e depois 1.000.

### Ficha da questão gerada (proposta)

- `id_questao`, `origem` (`oficial`, `ia-externa`, `ia-local`)
- `gerador` (provider, modelo, versão, prompt)
- `enunciado`, alternativas, `gabarito`, `explicacao`
- `area`, `assunto`, `habilidade`, `nivel`
- `status` (`rascunho`, `validada_auto`, `aprovada_humana`, `descartada`)
- `validacao` (regras, modelo revisor, concordou, revisão humana)
- `hash`, `criado_em`, `atualizado_em`

## Ollama ou vLLM?

O projeto usa **Ollama** (backend llama.cpp), que roda em CPU e já está
integrado ao cliente. **vLLM** é uma opção de serving em GPU, focada em
throughput e concorrência; exigiria GPU dedicada e outra pilha de execução.
Neste notebook (Iris Xe, sem VRAM dedicada), vLLM não é uma opção prática.

## De onde vem o system prompt?

Há duas coisas diferentes:

- **Geração automática de questões:** sim. O `LoopAgent` chama o modelo, que
  devolve enunciado, alternativas, gabarito e explicação em uma única
  resposta. O pipeline é automático.
- **Geração automática do system prompt:** não. O `SISTEMA_GERADOR`
  (`src/loop_agent/gerador.py`) e o prompt padrão do eval (`SISTEMA` em
  `evals/avaliar_acerto.py`) são textos fixos, escritos à mão. Isso é
  deliberado: um prompt fixo torna a comparação entre modelos e execuções
  reproduzível; o eval registra o hash do prompt usado.

O eval aceita um arquivo externo (`--system-prompt-arquivo`) para testar
variantes, como o prompt de resolução verificável do contato. As respostas
continuam sendo geradas automaticamente; só o texto que instrui o modelo é
fornecido por arquivo. `--formato-livre` desliga a instrução "apenas a letra"
e deixa o modelo seguir o formato pedido nesse arquivo.

## Decisão

- O banco oficial continua sendo a fonte da verdade para simulados.
- **Em 08/12/2026, a geração de questões e a otimização do acerto da IA foram
  adiadas.** O banco oficial é suficiente para o curto prazo; o foco passa a
  ser UI e experiência de estudo.
- A IA local não é fonte de gabarito; ela consulta o banco e explica.
- O eval de acerto continua disponível como métrica do modelo gerador, mas não
  é prioridade de produto.
- Geração em lote com API externa é um pipeline **offline, opcional e
  documentado**; o runtime do aluno continua local.
- Uma eventual retomada só acontece depois de um piloto de 30–50 questões com
  validação independente e revisão humana, e de uma decisão explícita.

## Próximos passos

- [x] Arquivar a proposta de geração e o escopo do tutor/fallback (08/12/2026).
- [ ] Priorizar UI e experiência de estudo (ver `PLANO-UI-2026-12-08` no cofre).
- [ ] Revisar as questões no relatório do simulado.
- [ ] Tornar o banco navegável por busca e filtros.
- [ ] Retomar a geração apenas se aparecer uma lacuna real de conteúdo.
