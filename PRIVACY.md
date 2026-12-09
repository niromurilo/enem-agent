# Privacidade

## Dados gravados localmente

O projeto grava os seguintes arquivos localmente (sob `data/user/`):

- `historico.jsonl` — histórico de simulados realizados pelo usuário
- `sessoes_ativas/` — snapshots temporários dos simulados em andamento (expiração de 6 horas)
- `geracoes.jsonl` — histórico técnico de chamadas ao gerador de questões
- `questoes_geradas.json` — questões geradas por IA, pendentes ou verificadas

Esses arquivos não são versionados no Git e permanecem no computador do usuário.

## Interface web

A interface web roda localmente, em `127.0.0.1:5000` por padrão. As sessões de simulado em andamento ficam em `data/user/sessoes_ativas/` por até 6 horas, para permitir retomada, e são descartadas ao finalizar. Nenhum dado da interface é enviado para fora do computador, exceto o texto que o usuário decidir enviar ao gerador de IA.

## Telemetria

Não há telemetria. O projeto não envia dados de uso para nenhum servidor externo.

## Uso de IA externa

- O backend **Groq** recebe o texto-base enviado pelo usuário para gerar questões na nuvem.
- O backend **OpenRouter** também pode receber o texto-base quando `OPENROUTER_API_KEY` está configurada e o Groq falha ou não está disponível.
- O backend **Ollama** roda localmente (`qwen3:8b` por padrão) e não envia dados para fora do computador.
- Com `LLM_PROVIDER=auto` e uma chave de Groq ou OpenRouter, o texto enviado para geração de questões pode ser processado pelos servidores desses provedores. Use `LLM_PROVIDER=ollama` para manter tudo local.

## Apagar dados locais

Para remover todos os dados do usuário, exclua a pasta `data/user/`.

## Contato

Use as issues do GitHub para entrar em contato. Não há e-mail pessoal publicado neste repositório.

## Dados de terceiros

O projeto não coleta, armazena nem distribui dados de terceiros. Questões oficiais do ENEM são baixadas pelo próprio usuário via API pública (`api.enem.dev`).
