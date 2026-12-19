# enem-agent

**Português:** README.md · **English:** [README.en.md](README.en.md)

[![CI](https://github.com/niromurilo/enem-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/niromurilo/enem-agent/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-059669.svg)](LICENSE)

Agente de estudo para o ENEM com interface web local, simulado no terminal, gerador de questões com IA (Groq e OpenRouter na nuvem, Ollama como fallback offline) e relatório de desempenho.

![Interface web do enem-agent com o modo demonstração](docs/assets/home.png)

## Sobre o projeto

O enem-agent é um projeto de estudo para o ENEM 2027 que combina:

- Banco de questões oficiais do ENEM (2017-2023) obtidas via API pública (api.enem.dev)
- Interface web local para montar simulados, responder, revisar e acompanhar a evolução
- Simulado interativo no terminal com registro de tipos de erro
- Gerador de questões usando IA (Groq e OpenRouter na nuvem, Ollama local)
- Relatório de desempenho com sugestões de revisão
- Histórico de simulados e gerações em arquivos JSONL locais

## Demonstração rápida

Quer conhecer a interface sem baixar o banco oficial? O repositório inclui três
questões de exemplo:

```bash
git clone https://github.com/niromurilo/enem-agent.git
cd enem-agent
python -m pip install -r requirements.txt
python main.py web --demo
```

O navegador abre em `http://127.0.0.1:5000` com um aviso de demonstração. Também
é possível fazer o simulado de exemplo no terminal:

```bash
python main.py simulado --demo
```

![Demonstração: da montagem do simulado ao relatório](docs/assets/demo.gif)

*Demonstração de 15 segundos com o fluxo completo.*

Para usar as 1.251 questões oficiais, siga a instalação normal e baixe os dados
no passo [Baixando questões do ENEM](#baixando-questões-do-enem).

## Estrutura do repositório

```
enem-agent/
  README.md
  README.en.md
  CHANGELOG.md
  ROADMAP.md
  LICENSE
  CONTRIBUTING.md
  SECURITY.md
  PRIVACY.md
  Dockerfile
  docker-compose.yml
  requirements.txt
  requirements-dev.txt
  pyproject.toml
  .env.example
  .gitignore
  main.py
  src/
    schema.py          # Schema e validação de questões
    llm_client.py      # Cliente de IA (Groq, OpenRouter e Ollama)
    data_enem.py       # Download e conversão de questões da API enem.dev
    inep_microdados.py # Leitura dos microdados oficiais do INEP
    quiz.py            # Simulado no terminal
    report.py          # Relatório de desempenho
    rotulos.py         # Rótulos em português para níveis, áreas e erros
    cli.py             # Interface de linha de comando
    config.py          # Caminhos compartilhados
    console.py         # Configuração de saída UTF-8
    texto.py           # Normalização, sanitização e redação de segredos
    web/               # Interface web local (Flask)
      rotas/           # Blueprint dividido: simulados, painel, geração e comum
      templates/       # Páginas HTML (Jinja)
      static/          # CSS, JavaScript e favicon
  data/
    __init__.py
    exemplo.json       (questões escritas à mão, versionado)
    processed/         (questões processadas por ano, NÃO versionado)
    user/              (dados do usuário, NÃO versionado)
  tests/               (testes unitários com fixtures simuladas)
  evals/               (avaliações e benchmarks do gerador)
  docs/                (documentação pública)
  scripts/             (scripts auxiliares de pipeline)
  .github/workflows/   (integração contínua)
```

## Instalação

### 1. Clone o repositório

```bash
git clone https://github.com/niromurilo/enem-agent.git
cd enem-agent
```

### 2. Instale as dependências

```bash
python -m pip install -r requirements.txt
```

### 3. Configure a IA (Groq, OpenRouter e Ollama)

Copie o exemplo e preencha a chave gratuita do Groq (https://console.groq.com/keys):

```bash
copy .env.example .env
```

```env
LLM_PROVIDER=auto
GROQ_API_KEY=sua_chave_aqui
GROQ_MODEL=openai/gpt-oss-120b
```

Com `LLM_PROVIDER=auto`, o Groq é tentado primeiro quando há chave; se ele falhar, o cliente tenta o OpenRouter (quando configurado) e depois o Ollama local.

O fallback offline requer o Ollama instalado (https://ollama.com):

```bash
ollama pull qwen3:8b
```

O modelo local padrão é `qwen3:8b` e pode ser trocado via `LLM_MODEL`.

### 4. Execute da raiz do repositório

> A interface abre mesmo sem o banco oficial, mas o simulado só terá questões
> depois do passo [Baixando questões do ENEM](#baixando-questões-do-enem). Para
> testar o fluxo agora, use `python main.py web --demo`.

```bash
# Interface web (abre o navegador automaticamente)
python main.py web

# Interface web com as 3 questões de exemplo
python main.py web --demo

# Menu interativo no terminal
python main.py
```

Também é possível usar `python -m src.cli` no lugar de `python main.py`.

## Docker

> **Docker é opcional.** O caminho principal do projeto continua sendo a instalação com Python. Use Docker apenas se quiser testar o container ou já tiver Docker no seu fluxo; nada do enem-agent exige Docker para funcionar.

O container sobe em modo demonstração por padrão, sem baixar o banco oficial:

```bash
docker compose up --build
```

Abra `http://localhost:5000`. O histórico fica em um volume nomeado
(`enem-user`) e o servidor escuta em `0.0.0.0` apenas dentro do container.

Para usar o banco completo, baixe os dados no host e rode sem o modo demo:

```bash
python -m src.data_enem 2017 2018 2019 2020 2021 2022 2023
ENEM_DEMO=0 docker compose up --build
```

No PowerShell, use `$env:ENEM_DEMO=0; docker compose up --build`. Para Groq,
preencha `GROQ_API_KEY` no `.env`; o Compose lê esse arquivo automaticamente.
O fallback Ollama não roda dentro do container por padrão; use o Ollama no host
ou a execução local sem Docker.

### Usando o Ollama do host com Docker

O container não inclui o Ollama. Se você já usa o Ollama no host, baixe o
modelo e aponte o container para o serviço do host:

```bash
ollama pull qwen3:8b
```

No PowerShell:

```powershell
$env:LLM_PROVIDER="ollama"
$env:OLLAMA_BASE_URL="http://host.docker.internal:11434"
docker compose up --build
```

No Linux ou macOS:

```bash
LLM_PROVIDER=ollama OLLAMA_BASE_URL=http://host.docker.internal:11434 docker compose up --build
```

O Compose declara `host.docker.internal` em `extra_hosts`, então o nome também
funciona no Linux. Se a conexão for recusada, configure o Ollama para escutar
fora do loopback (`OLLAMA_HOST=0.0.0.0:11434`) e reinicie o serviço; faça isso
apenas em uma rede confiável. O modelo precisa estar baixado no host. `qwen3:8b`
é o padrão; `qwen3:4b` é uma alternativa para máquinas com menos RAM.

## Interface web

A interface web é a forma mais confortável de usar o projeto. Ela roda apenas no seu computador, em `http://127.0.0.1:5000`, e não exige cadastro.

```bash
python main.py web

# Escolher outra porta e não abrir o navegador
python main.py web --port 5050 --sem-navegador

# Abrir com as 3 questões de exemplo, sem baixar o banco oficial
python main.py web --demo
```

O que dá para fazer na interface:

- Montar simulados com filtros de ano, área, nível e habilidade do INEP
- Responder com correção imediata e classificar o motivo de cada erro
- Ver o relatório por área, nível, habilidade e tipo de erro, com a revisão de cada questão respondida
- Consultar o histórico de simulados feitos na web e no terminal
- Retomar um simulado em andamento por até 6 horas, mesmo depois de reiniciar o servidor
- Acompanhar a evolução no histórico, com gráfico dos últimos simulados, comparação por área e sequência de estudos
- Buscar questões por texto, filtrar por ano, área e nível, e consultar gabarito, explicação e a cobertura dos microdados do INEP
- Gerar questões com IA e aprovar ou descartar antes de usá-las

### Capturas de tela

| Montar simulado | Correção imediata | Relatório |
|:---:|:---:|:---:|
| <img src="docs/assets/novo-simulado.png" width="280" alt="Formulário de montagem do simulado"> | <img src="docs/assets/feedback.png" width="280" alt="Correção imediata com explicação"> | <img src="docs/assets/relatorio.png" width="280" alt="Relatório de desempenho por área, nível e habilidade"> |

| Banco de questões |
|:---:|
| <img src="docs/assets/banco.png" width="560" alt="Tela do banco de questões com busca, filtros de ano, área e nível e cobertura de habilidades do INEP"> |

As capturas usam o modo demonstração; o relatório completo também mostra
habilidades do INEP quando o ano tem classificação.

As sessões de simulado em andamento ficam em `data/user/sessoes_ativas/` por até 6 horas e podem ser retomadas pela home, mesmo depois de reiniciar o servidor. O histórico é gravado em `data/user/historico.jsonl`, junto com os demais dados locais. O servidor escuta em `127.0.0.1` por padrão; não exponha a interface na rede sem necessidade.

## Baixando questões do ENEM

As questões oficiais são baixadas da API pública `api.enem.dev` usando o script `src/data_enem.py`. Os dados são salvos em `data/processed/` e NÃO são versionados no Git.

```bash
python -m src.data_enem 2017 2018 2019 2020 2021 2022 2023
```

Para vincular questões aos microdados oficiais do INEP (parâmetro B e nível de dificuldade), use o script `scripts/etapa2_completo.py` com o arquivo `ITENS_PROVA_XXXX.csv` dos microdados do INEP:

```bash
python scripts/etapa2_completo.py 2023 data/raw/inep_itens/ITENS_PROVA_2023.csv
```

Os arquivos CSV dos microdados do INEP podem ser obtidos no site oficial do INEP (gov.br/inep).

## Rodando o simulado

### Menu interativo

```bash
python -m src.cli
```

### Simulado direto com flags

```bash
# Simulado por ano
python -m src.cli simulado --ano 2023 --quantidade 10

# Simulado por área
python -m src.cli simulado --area Matematica

# Simulado por ano e área
python -m src.cli simulado --ano 2023 --area Matematica --quantidade 20

# Incluir questões com figura
python -m src.cli simulado --area Natureza --com-figuras
```

## Gerando questões com IA

### Gerar uma questão a partir de um texto

```bash
python -m src.cli gerar --area Matematica --assunto "Geometria" --texto "Se x + 2 = 5, qual é x?"
```

### Gerar a partir de um arquivo

```bash
python -m src.cli gerar --area Matematica --assunto "Geometria" --arquivo meu_texto.txt --quantidade 5
```

### Escolher o provedor de IA

```bash
# Groq (padrão quando GROQ_API_KEY está no .env)
python -m src.cli gerar --area Matematica --assunto "Geometria" --texto "..." --provider groq

# OpenRouter (nuvem gratuita)
python -m src.cli gerar --area Matematica --assunto "Geometria" --texto "..." --provider openrouter

# Ollama local (offline, sem chave)
python -m src.cli gerar --area Matematica --assunto "Geometria" --texto "..." --provider ollama
```

Com `--provider auto` (padrão), o Groq é tentado primeiro; se falhar, o cliente tenta o OpenRouter e depois o Ollama local. Um `--provider ollama` explícito mantém o texto apenas no computador.

### Verificar uma questão gerada

Uma questão gerada só entra no simulado após ser marcada como verificada.

```bash
python -m src.cli verificar gerada-abc123
```

### Listar questões geradas

```bash
# Todas as questões locais
python -m src.cli geradas

# Somente as que ainda precisam de revisão
python -m src.cli geradas --pendentes
```

As questões são guardadas localmente em `data/user/questoes_geradas.json`. Elas permanecem fora do simulado enquanto `verificada` for `nao`; o comando `verificar` muda o status para `sim` e as libera para os simulados seguintes.

## Como a IA é usada

O simulado de questões oficiais **não usa IA para corrigir**: o gabarito já
está no banco e a correção é uma comparação de letras. A IA local entra na
geração de questões novas e nas explicações/recomendações; a validação
automática usa regras de código e a aprovação final é humana. O eval de acerto
mede a capacidade do modelo de resolver; ele não é o fluxo de correção do
aluno.

A explicação completa e a proposta de um banco de questões geradas por um
modelo mais forte estão em
[docs/ARQUITETURA-IA.md](docs/ARQUITETURA-IA.md).

## Avaliação do gerador

O script `evals/benchmark_geracao.py` executa benchmark de geração com Groq e Ollama:

```bash
# Groq (requer GROQ_API_KEY no .env)
python evals/benchmark_geracao.py --provider groq --quantidade 5

# Ollama (requer o serviço rodando)
python evals/benchmark_geracao.py --provider ollama --quantidade 5
```

Os resultados brutos ficam em `evals/benchmark_<provider>_<modelo>.json` e o resumo consolidado em `evals/resultados.md`.

## Avaliação de acerto de gabarito

O benchmark acima mede JSON válido e latência, não se o modelo acerta a
questão. Para medir qualidade de verdade, use as questões oficiais sem imagem
do banco local:

```bash
# 20 questões, 5 por área, mesma amostra para comparar modelos
python evals/avaliar_acerto.py --provider ollama --modelo qwen3:8b --quantidade 20 --seed 42

# Mesma amostra com as alternativas embaralhadas (teste de memorização)
python evals/avaliar_acerto.py --provider ollama --modelo qwen3:8b --quantidade 20 --seed 42 --embaralhar
```

O relatório em `evals/acerto/` traz acertos, intervalo de confiança de 95%,
desempenho por área/ano, latência e a lista de erros. A análise dos modelos
locais que fazem sentido neste hardware está em
[docs/MODELOS.md](docs/MODELOS.md).

## Testes

```bash
python -m pytest -q
```

Os testes cobrem schema, conversão de API, dados do ENEM, microdados do INEP, simulado no terminal, gerador de questões e interface web (com fixtures simuladas, sem depender de Ollama ou de chave do Groq).

Atualmente são 401 testes, 78,38% de cobertura, `mypy` e Ruff no CI, além de Bandit e `pip-audit`.

Testes de desenvolvimento adicionais usam `requirements-dev.txt`:

```bash
python -m pip install -r requirements-dev.txt
ruff check .
mypy src
pytest -q --cov=src --cov-report=term-missing
```

## Limitações

- Níveis de dificuldade (fácil/médio/difícil) estão disponíveis apenas para o ano 2023 (único ano com ligação INEP aprovada acima de 98%). Nos demais anos o nível fica sem classificação. “Não classificado” não é um quarto nível: é a ausência do vínculo com os microdados do INEP.
- O filtro de habilidade usa os códigos H1–H30 da matriz do ENEM e também está disponível principalmente para 2023. Como o mesmo código se repete em áreas diferentes, o filtro considera a área escolhida.
- Questões com imagem são excluídas do simulado por padrão. Use `--com-figuras` no terminal ou o interruptor “Incluir questões com figura” na interface web.
- O modelo de IA (Groq, OpenRouter ou Ollama) pode errar, especialmente em questões de Matemática. Sempre verifique as questões geradas antes de usá-las.
- Os dados de questões oficiais não são versionados no repositório. Baixe-os usando os scripts em `src/` e `scripts/`.
- `data/raw/`, `data/processed/` e `data/user/` são locais e protegidos pelo `.gitignore`; não use esses arquivos como parte de um commit.

## Privacidade e dados

- `data/raw/`, `data/processed/` e `data/user/` são locais e ignorados pelo Git.
- A interface web escuta em `127.0.0.1` e guarda as sessões de simulado em andamento apenas em `data/user/sessoes_ativas/`, com expiração de 6 horas.
- Groq e OpenRouter recebem o texto-base enviado na nuvem para geração de questões.
- O Ollama mantém tudo localmente, sem enviar dados para terceiros.
- Não colar dados pessoais ou sensíveis no texto-base enviado ao gerador.
- Não há telemetria nem coleta automática de dados.

## Aviso legal

- Não é afiliado ao INEP/MEC.
- Questões oficiais do ENEM não são distribuídas neste repositório; são baixadas via API pública do usuário.
- Questões geradas por IA podem conter erros e exigem revisão humana.
- O usuário é responsável pelo uso do projeto.

## Documentação

- [Arquitetura e fluxo de dados](docs/ARQUITETURA.md)
- [Como o agente usa IA](docs/ARQUITETURA-IA.md)
- [Roadmap](ROADMAP.md)
- [Decisões de projeto](docs/DECISOES.md)
- [Como rodar a avaliação do gerador](evals/COMO_RODAR.md)
- [Modelos locais e hardware](docs/MODELOS.md)
- [Resultados dos benchmarks](evals/resultados.md)
- [Estudo de caso: decisões e trade-offs](docs/ESTUDO-DE-CASO.md)
- [Guia de demonstração](docs/demo.md)
- [Guia de estudo do projeto](GUIA_ESTUDO.md)
- [Histórico de versões](CHANGELOG.md)
- [English README](README.en.md)

## Autor

Projeto desenvolvido por **Murilo Santos (Niro)**.

## Licença

MIT License.
