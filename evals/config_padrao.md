# 5 Repetições da Geração - Configuração Padrão (b)

> **Histórico:** medição anterior à remoção do campo `dificuldade`.
> Após a remoção, a taxa subiu para 100% (veja `evals/resultados.md`).

Modelo: qwen3:4b
Configuração: /no_think + format JSON schema + num_predict=900

JSON válido: 3/5 (60.0%)
Tempo mínimo: 62,28s
Tempo médio: 68,95s
Tempo máximo: 78,39s

## Detalhe por repetição

| Rep | Tempo (s) | Válido | JSON bruto | done_reason | Eval count | Erro |
|-----|-----------|--------|------------|-------------|------------|------|
| 1 | 67,87 | S | S | stop | 259 | - |
| 2 | 78,39 | N | S | stop | 240 | - |
| 3 | 68,16 | S | S | stop | 233 | - |
| 4 | 68,05 | S | S | stop | 235 | - |
| 5 | 62,28 | N | S | stop | 235 | - |

## Falhas

- Rep 2: validação falhou (campo `dificuldade` com valor "basica")
- Rep 5: validação falhou (campo `dificuldade` com valor "basica")

Este arquivo é histórico. Após a remoção do campo `dificuldade` do schema, a taxa de JSON válido subiu para 100% em 7 chamadas (veja `evals/resultados.md`).
