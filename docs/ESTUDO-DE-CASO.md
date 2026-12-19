# Estudo de caso — enem-agent

Este documento explica o problema, as decisões e os trade-offs do enem-agent
para quem quer avaliar o projeto em uma entrevista ou revisão técnica. O código
e os números atualizados ficam no [repositório](https://github.com/niromurilo/enem-agent).

## Problema

Estudar para o ENEM com questões oficiais costuma espalhar o conteúdo entre
PDFs, planilhas e sites que não deixam claro qual é o gabarito. O objetivo do
enem-agent é reunir o ciclo em um só lugar: importar questões oficiais, montar
um simulado filtrável, corrigir na hora, registrar o tipo de erro e mostrar o
que revisar.

O projeto é **local-first**: os dados ficam na máquina do usuário, a interface
roda em `127.0.0.1` e não há cadastro, telemetria ou banco remoto.

## Arquitetura em uma frase

O gabarito é a fonte da verdade; a IA é interface e assistência. A correção é
determinística e auditável, enquanto a IA ajuda a gerar questões novas e a
escrever recomendações — sempre com validação e aprovação humana.

```mermaid
flowchart LR
    A[API pública enem.dev] --> B[Importação e schema]
    B --> C[data/processed/*.json]
    C --> D[Quiz: filtros e sessão]
    D --> E[Correção pelo gabarito]
    E --> F[Histórico JSONL]
    F --> G[Relatório por área, nível e habilidade]
    D --> H[Interface web Flask]
    D --> I[CLI]
    G --> H
    G --> I
    H --> J[Geração com IA]
    J --> K[Revisão humana]
    K --> C
```

## Fluxo de uma questão

1. **Importação:** `src/data_enem.py` baixa as questões da API pública e grava o
   gabarito. `src/inep_microdados.py` cruza os itens com os microdados oficiais
   do INEP quando o arquivo está disponível.
2. **Validação:** `src/schema.py` confere campos obrigatórios, alternativas e
   tipos antes de a questão entrar no banco processado.
3. **Armazenamento:** as questões oficiais ficam em `data/processed/` e não são
   versionadas. Questões geradas por IA ficam em `data/user/` e só entram no
   simulado depois de `verificada == "sim"`.
4. **Carga e filtro:** `src/quiz.py` aplica ano, área, nível e habilidade, exige
   as cinco alternativas e exclui questões com figura por padrão. A contagem do
   formulário usa as mesmas regras do simulado.
5. **Sessão:** `SessaoStore` cria um id opaco, mantém a sessão em memória e,
   opcionalmente, grava um JSON por sessão com escrita atômica e TTL de 6 horas.
   O cookie é `HttpOnly`, `SameSite=Lax` e tem `Path` por simulado.
6. **Correção:** a resposta do aluno é comparada ao gabarito armazenado, sem
   chamada de LLM. Se ele errar, classifica o motivo: conhecimento,
   interpretação, cálculo, estratégia, desatenção ou tempo.
7. **Histórico:** cada resposta vira uma linha em `data/user/historico.jsonl`,
   formato append-only que tolera interrupção sem reescrever o arquivo inteiro.
8. **Relatório:** `src/report.py` calcula acertos por área, nível e habilidade,
   tipos de erro e sugestões. A IA, quando usada, só escreve a recomendação
   textual; não altera acertos nem gabaritos.

## A decisão central: IA não corrige o simulado

A pergunta “por que não deixar a IA corrigir?” tem uma resposta curta: **a
resposta já está no gabarito**. Corrigir é um *lookup*, não uma tarefa de
geração. Usar um modelo probabilístico ali adicionaria variância, custo e risco
de nota injusta; o aluno não teria como contestar uma correção sem fonte
verificável.

A IA entra em dois lugares hoje:

- **geração de questões não oficiais**, com validação de formato e fila de
  revisão humana;
- **recomendação textual** no relatório, a partir de números calculados em
  código.

O validador por IA foi removido em 19/12/2026; a validação automática é feita
por regras e a aprovação é humana. O tutor via retrieval é roadmap — não é
apresentado como pronto. Essa separação é o que permite dizer que a nota é
reproduzível e que a IA é uma camada de assistência, não a fonte da verdade.

## Trade-offs

### JSON em vez de banco relacional

O volume atual é pequeno, o banco oficial é somente leitura e o projeto precisa
funcionar sem servidor. Carregar JSON é simples, fácil de versionar em testes e
de fazer backup. O custo é que tudo vai para a memória e os filtros são
varreduras; SQLite entra quando o volume ou as consultas por assunto exigirem.
Não é dogma, é uma escolha para o tamanho atual.

### Local-first em vez de nuvem

Local-first elimina cadastro, autenticação e custo de infraestrutura, e mantém
o histórico sob controle do usuário. Em troca, não há sincronização entre
dispositivos, e o usuário precisa baixar o banco e instalar o Python. Para um
produto de estudo pessoal, o trade-off faz sentido; para uso em escola, não.

### IA local com fallback na nuvem

O cliente tenta Groq, depois OpenRouter e, por fim, Ollama. Isso dá uma opção
offline e sem chave, mas cria três caminhos de configuração e um risco maior de
variação de qualidade. O modo `ollama` explícito mantém o texto na máquina; os
provedores de nuvem recebem apenas o texto-base enviado para geração.

### Persistência simples, com limites explícitos

Sessões em memória são rápidas e não deixam lixo; o snapshot em JSON permite
retomar um simulado após reiniciar o servidor. O TTL de 6 horas e a escrita
atômica evitam arquivos órfãos e corrupção. O limite é claro: não é um sistema
multi-usuário nem um banco de produção.

## Qualidade e segurança

- **401 testes** e **78,38% de cobertura** com `pytest`, incluindo CLI, web,
  demo, relatório e cliente de IA com fixtures simuladas.
- **CI** em Python 3.11, 3.12 e 3.13 com Ruff, mypy, cobertura mínima de 70%,
  Bandit e `pip-audit`; a imagem Docker também é construída no CI.
- **Interface local** em `127.0.0.1`, cookies `HttpOnly`, validação de `Origin`,
  CSP, `X-Content-Type-Options`, `X-Frame-Options` e limite de corpo de 1 MB.
- **Dados fora do Git:** `data/raw/`, `data/processed/` e `data/user/` são
  ignorados; não há chave nem histórico pessoal no repositório.
- **Revisão humana:** questão gerada só entra no simulado após aprovação
  explícita.

## O que eu aprendi

1. **Separar fonte da verdade de interface** é mais importante do que escolher
   o modelo “mais forte”. A arquitetura precisa deixar claro quem decide o quê.
2. **Testar a importação** vale mais do que testar só a tela: dado errado gera
   correção errada, mesmo que o código esteja correto.
3. **Documentar o trade-off** evita que uma escolha contextual pareça uma
   limitação escondida. “JSON resolve o volume atual; SQLite entra quando
   crescer” é melhor do que “JSON é melhor”.
4. **Segurança básica não é opcional** nem em projeto local: cookie, CSP,
   validação de origem e escrita atômica são baratos e evitam problemas reais.

## O que eu faria diferente

- Teria começado o eval de acerto antes de investir tanto na geração de
  questões; medir qualidade cedo teria mudado prioridades.
- Teria separado a fonte da verdade da IA desde o primeiro desenho, em vez de
  deixar a distinção implícita no código.
- Teria criado um exemplo pequeno e reproduzível do pipeline de dados antes de
  processar todos os anos, para facilitar revisão e contribuição.

## Links

- [README do projeto](../README.md)
- [Arquitetura](ARQUITETURA.md)
- [Como a IA é usada](ARQUITETURA-IA.md)
- [Decisões](DECISOES.md)
- [Roadmap](../ROADMAP.md)
