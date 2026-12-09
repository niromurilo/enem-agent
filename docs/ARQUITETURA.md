# Arquitetura do enem-agent

Documento curto para quem quer entender o fluxo antes de mexer no código.

## Visão geral

```mermaid
flowchart LR
    U[Usuário] --> W[Interface web<br>Flask local]
    U --> C[CLI<br>src/cli.py]

    W --> Q[src.quiz<br>filtros, banco, estatísticas]
    C --> Q
    W --> S[Sessões ativas<br>memória ou JSON local]
    W --> H[Histórico local<br>data/user/historico.jsonl]
    C --> H

    Q --> P[Dados processados<br>data/processed/]
    Q --> E[Demo<br>data/exemplo.json]
    Q --> R[src.report<br>relatório e sugestões]
    W --> R

    W --> L[src.llm_client]
    C --> L
    L --> G[Groq]
    L --> O[Ollama]
```

## Camadas

| Camada | Módulos | Responsabilidade |
|---|---|---|
| Entrada | `main.py`, `src/cli.py`, `src/web/` | Menu, argumentos, rotas Flask e templates |
| Domínio | `src/quiz.py`, `src/report.py` | Carregar e filtrar questões, conduzir simulado, calcular desempenho |
| Dados | `src/schema.py`, `src/data_enem.py`, `src/inep_microdados.py` | Validar questões, baixar da API e ligar microdados do INEP |
| IA | `src/llm_client.py` | Gerar questões via Groq/OpenRouter/Ollama, histórico e fila de revisão |
| Apoio | `src/config.py`, `src/texto.py`, `src/rotulos.py`, `src/console.py` | Caminhos, sanitização, rótulos e saída UTF-8 |

## Rotas web

O blueprint `rotas` é dividido por área funcional em `src/web/rotas/`:

| Módulo | Rotas |
|---|---|
| `comum.py` | Blueprint, constantes, filtros de formulário, helpers e template filters |
| `simulados.py` | Início, montagem, resposta, classificação de erro, relatório e relatório histórico |
| `painel.py` | Histórico e banco de questões |
| `geracao.py` | Geração com IA e fila de revisão |

Todos os endpoints continuam com o prefixo `rotas.` para não quebrar os templates.

## Fluxo de um simulado web

```mermaid
sequenceDiagram
    participant N as Navegador
    participant F as Flask
    participant S as SessaoStore
    participant Q as quiz.py
    participant D as data/processed

    N->>F: POST /simulado/novo (filtros)
    F->>Q: carregar_questoes(filtros)
    Q->>D: lê questões do ano
    D-->>Q: lista de questões
    Q-->>F: questões filtradas
    F->>S: criar(selecionadas)
    S-->>F: sessão ativa (memória ou JSON local)
    F-->>N: redirect + cookie HttpOnly (Path=/simulado/<id>)
    N->>F: POST /simulado/<id>/responder
    F->>S: responder(sessão, alternativa)
    S-->>F: feedback imediato
    F-->>N: tela de correção
    N->>F: POST /simulado/<id>/encerrar
    F->>S: encerrar(sessão)
    F->>Q: histórico e relatório
    F-->>N: relatório por área, nível e habilidade
```

## Decisões que explicam o código

- **Sessões ativas**: em memória nos testes e no modo demo; na execução normal, snapshots JSON por sessão em `data/user/sessoes_ativas/`, com escrita atômica e TTL de 6 horas. O snapshot é removido ao finalizar e não contém dados pessoais além das respostas do próprio simulado.
- **Histórico compartilhado**: web e terminal leem e gravam o mesmo `historico.jsonl`; o relatório histórico reabre esses registros sem exigir cookie.
- **Cookie por simulado**: o `Path` do cookie inclui o id da sessão, então dois simulados abertos no mesmo navegador não se sobrescrevem.
- **Modo demo isolado**: `data/exemplo.json` é normalizado em memória e o demo não grava histórico.
- **IA com revisão humana**: questões geradas ficam pendentes até `verificar`; isso reduz o risco de conteúdo ruim no simulado.
- **Interface local**: o servidor escuta `127.0.0.1`, usa cookie `HttpOnly` com `Path` por simulado e um cookie auxiliar `enem_ultima_sessao` com `Path=/` apenas para a home, valida `Origin` e aplica CSP.

## Onde contribuir

- Novas rotas ou telas: `src/web/rotas/` e `src/web/templates/`.
- Regras de simulado e filtros: `src/quiz.py`.
- Relatório e sugestões: `src/report.py`.
- IA e prompts: `src/llm_client.py`.
- Testes: `tests/` (fixtures simuladas, sem depender de Groq, OpenRouter ou Ollama).
