# Benchmark de Modelos - Etapa 4

> **Histórico:** medição anterior à remoção do campo `dificuldade`. Os números
> atuais (Groq + Ollama, 100% de JSON válido) estão em `evals/resultados.md`.

| Modelo | Think | Format | Tempo (s) | JSON válido | Erro |
|--------|-------|--------|-----------|-------------|------|
| qwen3.5:4b | False | True | 49.29 | False | Validação falhou: campos obrigatórios ausentes |
| qwen3:4b | False | True | 39.88 | False | Validação falhou: campos obrigatórios ausentes |

## Melhor configuração (JSON válido)

Nenhuma configuração retornou JSON válido nesta rodada histórica.

## Observações

- Ambos os modelos (qwen3.5:4b e qwen3:4b) levam 39-49s por chamada.
- O parâmetro `format` (JSON schema) não resultou em JSON válido nesta rodada anterior à remoção do campo `dificuldade`.
- Após remover o campo `dificuldade`, ambos os modelos passaram a gerar JSON válido em 100% das chamadas (veja `evals/resultados.md`).

## Resultado atual

| Provedor | Modelo | Válidas | Tempo médio |
|----------|--------|---------|-------------|
| Groq | `openai/gpt-oss-120b` | 5/5 (100%) | 1,66s |
| Groq | `openai/gpt-oss-20b` | 5/5 (100%) | 0,92s |
| Ollama | `qwen3:4b` | 5/5 (100%) | 74,6s |
| Ollama | `qwen3.5:4b` | 5/5 (100%) | 65,5s |
