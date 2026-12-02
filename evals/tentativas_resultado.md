# Resultado das Tentativas de Velocidade (Etapa 4)

> **Histórico:** medições anteriores à remoção do campo `dificuldade`.
> Após a remoção, a taxa subiu para 100% (veja `evals/resultados.md`).

- (a): think=false, format=True, num_predict=900 | tempo=41,03s | json_valido=True | done_reason=stop | eval_count=259
- (b): /no_think no prompt, format=True, num_predict=900 | tempo=36,45s | json_valido=True | done_reason=stop | eval_count=234
- (c): think=false, format=True, num_predict=1500 | tempo=40,35s | json_valido=False | done_reason=stop | eval_count=232
- (d): modelo qwen3-nothink:test (SYSTEM /no_think), format=True, num_predict=900 | tempo=50,42s | json_valido=True | done_reason=stop | eval_count=268

Este arquivo é histórico. Após a remoção do campo `dificuldade`, ambos os modelos passaram a gerar JSON válido em 100% das chamadas (veja `evals/resultados.md`).
