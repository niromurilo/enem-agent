# Como rodar a avaliação do gerador (Etapa 4)

Este documento reúne os comandos para reproduzir a avaliação do gerador.

## Pré-requisitos

1. Ollama rodando em http://localhost:11434 (fallback; necessário só se for medir Ollama)
   ```bash
   ollama serve
   ```
2. Modelo instalado (o mesmo que será avaliado):
   ```bash
   ollama pull qwen3:8b    # baseline local
   ollama pull qwen3.5:4b  # alternativa de velocidade
   ```
3. Ambiente virtual ativado (ou use o Python do sistema com as dependências instaladas)
4. Para medir o Groq, preencha `GROQ_API_KEY` e `GROQ_MODEL` no `.env`.

## Benchmark rápido (5 gerações por modelo)

```bash
# Groq
python evals/benchmark_geracao.py --provider groq --quantidade 5

# Ollama
python evals/benchmark_geracao.py --provider ollama --quantidade 5
```

Os resultados brutos ficam em `evals/benchmark_<provider>_<modelo>.json` e o
resumo consolidado em `evals/resultados.md`.

## Acerto de gabarito (qualidade)

O benchmark acima mede JSON válido e latência. Para medir se o modelo acerta a
questão, use `avaliar_acerto.py`:

```bash
# 20 questões oficiais sem imagem, balanceadas por área
python evals/avaliar_acerto.py --provider ollama --modelo qwen3:8b --quantidade 20 --seed 42

# Mesma amostra, alternativas embaralhadas (teste de memorização)
python evals/avaliar_acerto.py --provider ollama --modelo qwen3:8b --quantidade 20 --seed 42 --embaralhar
```

O relatório fica em `evals/acerto/` e mostra acertos com IC95, acerto por
área/ano, latência e erros. O JSONL é gravado a cada questão; o mesmo comando
retoma de onde parou. Use `--refazer` para começar de novo. A análise dos
modelos locais está em `docs/MODELOS.md`.

### Testar um system prompt externo

```bash
python evals/avaliar_acerto.py --provider ollama --modelo qwen3:8b \
  --quantidade 20 --seed 42 \
  --system-prompt-arquivo evals/prompts/resolucao-verificavel.txt \
  --formato-livre --rotulo resolucao-verificavel --num-predict 1500
```

`--formato-livre` remove a instrução “responda apenas com a letra” e deixa o
modelo seguir o formato pedido no system prompt. O parser continua extraindo
a letra de respostas como “Alternativa escolhida: C”. Use `--rotulo` para não
sobrescrever o baseline e para identificar o prompt no relatório.

## Comando da avaliação

```bash
python evals/avaliar_gerador.py
```

O script:
1. Faz uma rodada curta (5 gerações + 5 resoluções) para estimar o tempo total
2. Se o tempo estimado for menor que 60 minutos, roda completo (50 gerações + 30 resoluções)
3. Se for maior que 60 minutos, roda reduzido (20 gerações + 20 resoluções)
4. Salva o progresso em `evals/progresso.json` (retomável)
5. Salva o log em `evals/avaliador.log`
6. Salva o resultado final em `evals/resultados.md`

## Variáveis de ambiente opcionais

| Variável | Padrão | Descrição |
|----------|--------|-----------|
| `LLM_MODEL` | `qwen3:4b` | Modelo Ollama a usar |
| `LLM_PROVIDER` | `auto` | `auto` tenta Groq, OpenRouter e Ollama; um valor explicito restringe a tentativa |
| `LLM_THINK` | `false` | Desativar raciocínio (recomendado) |
| `LLM_STREAM` | `false` | Desativar streaming |
| `LLM_KEEP_ALIVE` | `30m` | Tempo que o modelo fica carregado no Ollama |
| `LLM_TEMPERATURE` | `0.2` | Temperatura para geração |
| `LLM_NUM_PREDICT` | `900` | Máximo de tokens por chamada |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | URL do Ollama |

## Configuração recomendada (com base nos testes de velocidade)

```
set LLM_MODEL=qwen3:4b
set LLM_THINK=false
set LLM_TEMPERATURE=0.2
set LLM_NUM_PREDICT=900
```

O parâmetro `/no_think` no prompt do usuário também ajuda a reduzir o raciocínio.

## Arquivos gerados

- `evals/resultados.md` — resultado final da avaliação
- `evals/progresso.json` — progresso salvo (para retomada)
- `evals/avaliador.log` — log detalhado do andamento
- `evals/benchmark.md` — resultado do benchmark de modelos

## Smoke test (testes com o Ollama real)

```bash
python -m pytest tests/test_smoke_ollama.py -v -m ollama
```

Pulado automaticamente se o Ollama não estiver rodando.

## Testes com fixtures (sem Ollama)

```bash
python -m pytest tests/test_generator.py -v
```

Rodam sem depender do Ollama.

## Suíte verde completa

```bash
python -m pytest -q
```

Executa a suíte completa em poucos segundos. Os testes que exigem Ollama são pulados por padrão.
