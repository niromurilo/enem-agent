# Resultados da Avaliação do Gerador (Etapa 4)

Atualizado em 01/12/2026 com medição real de Groq e Ollama.

## Configuração avaliada

- Prompt sem o campo `dificuldade`; validação exige area, assunto,
  comando_questao, enunciado, 5 alternativas, gabarito A-E e explicação.
- Groq: API compatível com OpenAI, `response_format={"type": "json_object"}`,
  `temperature=0.2`, `max_tokens=900`.
- Ollama: API nativa `/api/chat`, `format` com JSON schema, `think:false`,
  `temperature=0.2`, `num_predict=900`, `keep_alive=30m`.
- Cada modelo gerou 5 questões com temas variados (Matemática, Natureza,
  Humanas, Linguagens e Probabilidade), uma tentativa por questão.
- Validação igual para todos: JSON parseável + campos obrigatórios preenchidos
  + gabarito A-E + área normalizada (aceita "Matemática" com acento).

## Resultado da geração — Groq (nuvem)

| Modelo | Válidas / Total | Percentual | Tempo médio | Tempo min | Tempo max |
|--------|-----------------|------------|-------------|-----------|-----------|
| `openai/gpt-oss-120b` | 5 / 5 | 100% | 1,66s | 1,5s | 1,9s |
| `openai/gpt-oss-20b` | 5 / 5 | 100% | 0,92s | 0,8s | 1,2s |
| `qwen/qwen3.8-27b` | 2 / 5 | 40% | 0,63s | 0,1s | 1,6s |

Observações do Groq:

- `openai/gpt-oss-120b` e `openai/gpt-oss-20b` foram 100% válidos e muito
  rápidos. O `gpt-oss-120b` foi escolhido como padrão por qualidade; o
  `gpt-oss-20b` fica como alternativa mais rápida.
- Os modelos `gpt-oss` são de raciocínio: parte dos tokens vai para o campo
  `reasoning`, mas o `content` veio com o JSON completo dentro de `max_tokens=900`.
- `qwen/qwen3.8-27b` falhou 3 de 5 por HTTP 429 (limite de 1.000 tokens de
  saída por minuto). Não é adequado para geração em lote no free tier.

## Resultado da geração — Ollama (local, fallback)

| Modelo | Válidas / Total | Percentual | Tempo médio | Tempo min | Tempo max |
|--------|-----------------|------------|-------------|-----------|-----------|
| `qwen3:4b` | 5 / 5 | 100% | 74,6s | 50,8s | 107,7s |
| `qwen3.5:4b` | 5 / 5 | 100% | 65,5s | 44,8s | 97,8s |

Observações do Ollama:

- Os dois modelos acertaram 100% das 5 gerações, mas o tempo varia muito
  (44,8s a 107,7s) conforme a carga da máquina. A diferença entre eles neste
  lote não é estatisticamente confiável.
- Em medições individuais anteriores, `qwen3:4b` chegou a 40,9s; em lote,
  ambos ficaram na faixa de 65-75s.
- `qwen3:4b` permanece como fallback padrão por já estar configurado; o
  `qwen3.5:4b` pode ser usado trocando `LLM_MODEL`.

## Decisão

- **Backend principal: Groq `openai/gpt-oss-120b`** — 100% de JSON válido e
  ~1,7s por questão.
- **Fallback offline: Ollama `qwen3:4b`** — 100% de JSON válido, ~75s por
  questão, sem custo e sem internet.
- Meta da Etapa 4 (≥80% de JSON válido e <45s) **atingida com folga no Groq**
  e **atingida em validade, mas não em tempo, no Ollama local**.

## Resultado da resolução (questões oficiais 2023)

Não executado nesta rodada. O foco foi a geração de questões; a resolução
automática segue desabilitada até nova decisão.

## Como reproduzir

```bash
# Groq (requer GROQ_API_KEY no .env)
python evals/benchmark_geracao.py --provider groq \
  --modelo openai/gpt-oss-120b --modelo openai/gpt-oss-20b --quantidade 5

# Ollama (requer o serviço rodando)
python evals/benchmark_geracao.py --provider ollama \
  --modelo qwen3:4b --modelo qwen3.5:4b --quantidade 5
```

Os resultados brutos ficam em `evals/benchmark_<provider>_<modelo>.json`.
