# Modelos locais: o que faz sentido neste hardware

> Verificação feita em 08/12/2026 no catálogo público do Ollama
> (`ollama.com/library`). A tabela que originou esta análise é uma lista de
> **modelos locais**, não de provedores de API novos.

## Resumo executivo

- O gargalo não é o tamanho do catálogo: é o hardware. Este notebook tem
  **20 GB de RAM** (16 + 4), **i5-1135G7 (4 núcleos/8 threads)** e **Intel Iris
  Xe integrada**, sem GPU dedicada. Modelos de 8B são o limite prático;
  12B–14B cabem na memória, mas ficam lentos e podem disputar RAM com o Windows.
- **`qwen3:8b` continua sendo o baseline local** (5,2 GB, já instalado). O
  `qwen3.5:4b` (3,3 GB, já instalado) é a alternativa de velocidade.
- Antes de baixar qualquer modelo novo, meça **acerto de gabarito** com
  `evals/avaliar_acerto.py`. JSON válido não é qualidade: um modelo pode
  devolver JSON perfeito e errar a questão.
- A lista do Gemini tem três nomes que precisam de correção:
  - “Ministral 8B” é `ministral-3:8b` (6,0 GB); não existe `ministral` no
    catálogo.
  - “Ministral 12B” não existe: a versão maior é `ministral-3:14b` (9,1 GB).
  - “Gemma 4 12B” existe (`gemma4:12b`, 7,7–8,0 GB), mas não é recomendado
    para este notebook.

## Hardware medido

| Item | Valor |
|---|---|
| Modelo | Acer Aspire A514-54 |
| CPU | Intel Core i5-1135G7, 4 núcleos / 8 threads, 2,4 GHz |
| RAM | 20 GB (16 GB + 4 GB, 3200 MHz) |
| GPU | Intel Iris Xe (memória compartilhada, sem VRAM dedicada) |
| Sistema | Windows, Ollama em `127.0.0.1:11434` |

Consequência prática: a geração roda na CPU. Um 8B em Q4 fica na casa de
dezenas de segundos por questão; 12B–14B tendem a dobrar ou triplicar o tempo.

## Catálogo verificado

Tamanhos do catálogo do Ollama (Q4 padrão, quando disponível):

| Modelo (tag Ollama) | Tamanho | Situação | Veredito |
|---|---:|---|---|
| `qwen3:8b` | 5,2 GB | instalado | **Baseline.** Medir primeiro. |
| `qwen3.5:4b` | 3,3 GB | instalado | **Alternativa de velocidade.** Medir na mesma amostra. |
| `qwen3:4b` | 2,5 GB | instalado | Não usar para acerto: em modo texto ele vaza raciocínio e estoura tokens. |
| `llama3.2:1b` | 1,3 GB | disponível | Fraco para ENEM; só roteamento/classificação. |
| `deepseek-r1:8b` | 5,2 GB | disponível | Testar só com `--think`; pode ajudar em Matemática, mas é lento. |
| `qwen2.5-coder:7b` | 4,7 GB | disponível | Foco em código; irrelevante para o ENEM. |
| `ministral-3:8b` | 6,0 GB | disponível | Candidato a teste; nome correto é `ministral-3`. |
| `qwen3.5:9b` | 6,6–7,6 GB | disponível | Testar só se o 8B não bastar; deve ser mais lento. |
| `gemma4:12b` | 7,7–8,0 GB | disponível | **Não recomendado** neste notebook (RAM apertada). |
| `ministral-3:14b` | 9,1 GB | disponível | **Não recomendado** (a tabela chamava de “12B”). |
| `phi3:14b` | 7,9 GB | disponível | Modelo antigo e pesado; não recomendado. |

> “Limite” na tabela original significava “cabe na RAM”, não “roda bem”.
> Em CPU, caber é diferente de ter latência aceitável.

## Como medir acerto de gabarito

O script usa as questões oficiais sem imagem do banco local (778 questões com
as cinco alternativas e gabarito). A amostra é determinística e balanceada por
área; com 20 questões, ficam 5 por área.

```powershell
# Baseline local
python evals/avaliar_acerto.py --provider ollama --modelo qwen3:8b --quantidade 20 --seed 42

# Alternativa de velocidade, mesma amostra
python evals/avaliar_acerto.py --provider ollama --modelo qwen3.5:4b --quantidade 20 --seed 42

# Teste de memorização: alternativas embaralhadas
python evals/avaliar_acerto.py --provider ollama --modelo qwen3:8b --quantidade 20 --seed 42 --embaralhar
```

O relatório em `evals/acerto/` traz:

- acertos / total, com intervalo de confiança de 95% (Wilson);
- acerto entre as questões que o modelo realmente respondeu;
- falhas técnicas e respostas sem letra;
- tempo médio, p50 e p95;
- acerto por área e por ano;
- lista de erros com gabarito, resposta e tempo.

O JSONL é gravado a cada questão. Se a execução cair, rode o mesmo comando de
novo: ele retoma pelo `id_questao`. Use `--refazer` para ignorar o progresso.

### Regra de promoção

Não troque o modelo padrão por impressão. Promova um candidato apenas se:

1. ele superar o `qwen3:8b` em **pelo menos 5 pontos percentuais** de acerto
   estrito na mesma amostra e seed;
2. a diferença sobreviver a uma comparação pareada (as mesmas questões para os
   dois modelos); ICs independentes não são o critério;
3. nenhuma área cair mais de 10 p.p.;
4. a latência continuar aceitável para o uso (lote ou interativo).

Com 20 questões o intervalo é largo (a margem passa de ±15 p.p.); trate o
resultado como piloto. Para decidir, use pelo menos 100 questões, comparação
pareada e uma amostra que **não** tenha sido usada para ajustar o prompt. Mesmo
com 100 questões, 5 p.p. pode não ser distinguível; nesse caso, exija um efeito
maior ou amplie a amostra.

## Baseline medido (08/12/2026)

Primeira medição do baseline local na amostra padrão de 20 questões (5 por
área, seed 42, modo original):

| Métrica | Valor |
|---|---:|
| Acertos | 13/20 (65,0%) |
| IC95 (Wilson) | 43,3%–81,9% |
| Respondidas | 20/20 |
| Falhas técnicas | 0 |
| Tempo médio | 16,4 s |
| p50 / p95 | 17,2 s / 27,6 s |

Por área: Linguagens 5/5, Humanas 4/5, Matemática 2/5, Natureza 2/5. Os sete
erros estão no relatório; dois foram respondidos em menos de 3 segundos, o que
sugere resposta por padrão em vez de resolução — hipótese a testar com um
prompt que peça justificativa curta antes da letra.

Na mesma amostra com as alternativas embaralhadas, o resultado foi 14/20
(70,0%, IC95 48,1%–85,5%), sem queda. Três questões mudaram de resultado
(duas passaram e uma piorou), o que sugere instabilidade à ordem das
alternativas, não memorização do gabarito. A diferença de 13 para 14 acertos
está dentro do ruído de uma amostra de 20. O tempo menor no modo embaralhado
(9,2 s) não deve ser lido como ganho do método: provavelmente reflete o modelo
já aquecido e o cache de prefixo do Ollama.

Com 20 questões o IC é largo: 65% é um ponto de partida, não uma nota final.
O próximo passo é repetir com 50–100 questões, rodar `--embaralhar` e comparar
`qwen3.5:4b` na mesma amostra. Não ajuste o prompt e o conjunto de teste ao
mesmo tempo.

## Contaminação: o risco de “acertar” por memória

As provas do ENEM são públicas e podem estar no treinamento dos modelos. Um
acerto alto pode ser memorização, não resolução. Para separar as duas coisas:

- rode a mesma amostra com `--embaralhar`; se o acerto despencar, desconfie;
- reserve um ano (por exemplo, 2023) para teste e não o use no
  desenvolvimento do prompt;
- para a decisão final, prefira questões novas/privadas, com gabarito
  conferido por humano;
- peça a explicação da resposta e verifique se ela sustenta a letra escolhida.

## Teste de prompt externo (08/12/2026)

O eval aceita um system prompt externo com `--system-prompt-arquivo`. Testei
o prompt de resolução verificável sugerido por um contato na mesma amostra de
20 questões (seed 42, original), mesmo `qwen3:8b`, com `--formato-livre` e
`--num-predict 200`.

| Métrica | Baseline | Prompt externo |
|---|---:|---:|
| Acertos | 13/20 (65,0%) | 14/20 (70,0%) |
| IC95 (Wilson) | 43,3–81,9% | 48,1–85,5% |
| Tempo médio | 16,4 s | 111,2 s |
| Sem letra | 0 | 0 |
| Falhas técnicas | 0 | 0 |

Comparação pareada: 3 questões que o baseline errava passaram; 2 que ele
acertava pioraram. A diferença de +1 acerto é ruído com n=20 (McNemar exato
p=1,0) e o IC é largo. O custo foi cerca de 6,8× maior.

O orçamento de 200 tokens corta a explicação, mas a letra aparece no início
da resposta; as 20 tiveram letra. O teste mede a escolha, não a qualidade da
explicação completa. Para testar o formato inteiro, usar `--num-predict 1500`
(uma questão levou 166 s).

O modelo também coloca "Alternativa escolhida" antes da resolução, seguindo a
ordem do formato pedido; então o teste não comprova que ele resolve antes de
escolher.

Conclusão: **não promover** o prompt externo como padrão de resposta. O
baseline simples continua no runtime; o prompt fica como variante documentada
e pode ser útil como modo de explicação, que precisa de outra avaliação
(qualidade da justificativa, não só a letra).

## Provedores de API

Esta análise **não** adiciona provedores. A lista do Gemini é de modelos locais;
Groq, OpenRouter e Ollama continuam sendo os provedores do projeto. Se fizer
sentido testar uma API nova (Gemini, Mistral etc.), a decisão precisa de:

- chave e limite gratuito/custo conferidos;
- o mesmo eval de acerto, com a mesma amostra;
- política de privacidade compatível com o uso local do projeto.

## Nota sobre configuração

Hoje o `LLMClient` lê o modelo e o provedor de `.env`
(`LLM_MODEL`, `LLM_PROVIDER`) ou dos argumentos `--modelo`/`--provider`. As
chaves `modelo` e `provedores` do `config.json` ainda não são lidas pelo
cliente; elas permanecem no arquivo por compatibilidade com o orquestrador.
Alinhar as duas fontes é uma decisão pendente, não um efeito desta avaliação.
