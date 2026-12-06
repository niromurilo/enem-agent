# Relatório de Teste de Alto Nível — Loop de Agentes (enem-agent)

> **Documento histórico.** Este relatório registra os testes de 02/12/2026,
> antes da integração da Fase 2 e da troca para `qwen3:8b`. Os resultados abaixo
> não representam o estado atual. Para o estado vigente, consulte `README.md`,
> `ROADMAP.md` e `PLANEJAMENTO_HOJE.md`.

**Data:** 02/12/2026  
**Modelo testado:** qwen3:4b (Ollama local, 4B parâmetros)  
**Arquitetura:** Orchestrator-Workers + Evaluator-Optimizer + Human-in-the-Loop (baseado na Anthropic)

---

## 1. Resultado dos Testes Automatizados

| Teste | Status |
|-------|--------|
| Contratos Pydantic (QuestaoGerada, Parecer, Resultado, Tarefa) | ✅ Passando |
| Estado compartilhado (ler/salvar, escrita atômica, hashes, eventos) | ✅ Passando |
| Validador de regras (código puro) | ✅ Passando |
| Orquestrador com modelo falso (loop para com lixo) | ✅ Passando |
| Orquestrador com modelo falso (loop para com falha) | ✅ Passando |
| **Total** | **15/15 passando** |

Suíte completa do projeto: **145 testes passando, 5 deselected (ollama)**.

---

## 2. Teste Real com Modelo Local (qwen3:4b)

### Resultado: ❌ NÃO FUNCIONA

O modelo qwen3:4b **não consegue gerar texto estruturado de forma confiável**. Problemas encontrados:

| Problema | Frequência | Descrição |
|----------|------------|-----------|
| Texto vazio | ~30% | O modelo retorna string vazia |
| Texto com LaTeX/markdown | ~50% | O modelo gera texto com formatação `\( \)`, `**negrito**`, etc. |
| JSON não estruturado | ~20% | O modelo não segue o schema Pydantic |
| Taxa de sucesso na geração | **0%** | Nenhuma questão aprovada em 6 tentativas |

### Causa raiz

O qwen3:4b é um modelo de apenas 4 bilhões de parâmetros. Ele **não consegue seguir instruções de formatação complexas** de forma consistente. Quando pedido para gerar texto em um formato específico (JSON, texto estruturado com campos nomeados), ele:
- Às vezes não gera nada
- Às vezes gera texto com formatação LaTeX/markdown misturada
- Às vezes gera JSON quebrado

### Testes realizados com qwen3:4b

| Configuração | Resultado |
|--------------|-----------|
| think=True, num_predict=900 | Falha (texto não estruturado) |
| think=True, num_predict=1500 | Falha (texto não estruturado) |
| temperatura=0.1, num_predict=900 | Falha |
| temperatura=0.1, num_predict=1500 | Falha |
| think=False | Falha |
| qwen3-nothink:test | Retorna texto vazio |

---

## 3. O que FUNCIONA (arquitetura está correta)

A arquitetura do loop de agentes está **implementada corretamente** seguindo os padrões da Anthropic:

| Componente | Status | Descrição |
|------------|--------|-----------|
| Orquestrador (código Python) | ✅ Funciona | Decide a ordem, aplica limites, registra eventos |
| Gerador (interface) | ✅ Implementado | Chama o modelo, extrai texto por regex |
| Validador 1 (regras em código) | ✅ Funciona | Valida formato, campos, duplicatas |
| Validador 2 (IA) | ⚠️ Desabilitado | Desabilitado porque o modelo não consegue gerar texto confiável |
| Estado compartilhado (JSON atômico) | ✅ Funciona | Leitura/escrita atômica, hashes para dedup |
| Loop com limites | ✅ Funciona | max_tentativas, parar.flag, trava de 30min |
| Testes automatizados | ✅ 15/15 passando | Inclui teste com modelo falso |
| Critérios de parada | ✅ Implementados | max_tentativas, parar.flag |

---

## 4. O que PODE MELHORAR

### Alternativa 1: Usar um modelo maior (recomendado)

O qwen3:4b é muito pequeno para geração de texto estruturado. Modelos que provavelmente funcionarão melhor:

| Modelo | Tamanho | Probabilidade de funcionar |
|--------|---------|---------------------------|
| qwen3:8b | 8B | Alta |
| qwen3:14b | 14B | Muito alta |
| llama3.1:8b | 8B | Alta |
| gemma2:9b | 9B | Alta |

Para instalar um modelo maior:
```bash
ollama pull qwen3:8b
# ou
ollama pull llama3.1:8b
```

### Alternativa 2: Usar provedor gratuito na nuvem

Se o modelo local não for suficiente, use um provedor gratuito:

| Provedor | Modelo gratuito | Custo |
|----------|-----------------|-------|
| OpenRouter | qwen/qwen3-coder:free | Grátis (limite diário) |
| Groq | openai/gpt-oss-120b | Grátis (1.000 req/dia) |
| Google AI Studio | gemini-2.5-flash | Grátis (250K TPM) |

### Alternativa 3: Simplificar o prompt

Tentar com um prompt mais curto e direto, pedindo apenas a letra da alternativa correta (não a questão completa).

---

## 5. Veredito Final

**Arquitetura: 8/10** — Segue fielmente os padrões da Anthropic (Orchestrator-Workers, Evaluator-Optimizer, Human-in-the-Loop, workflow via código).

**Gerador com modelo local: 2/10** — O qwen3:4b não consegue gerar texto estruturado confiável.

**Testes: 9/10** — 15/15 passando com modelo falso, provando que o loop para corretamente.

**Critério de conclusão (Definition of Done):**
- [x] `pytest` passa (145 testes no total)
- [ ] Gerador produz JSON/texto válido consistentemente com Ollama local
- [ ] `python -m enem_agent gerar "tópico"` funciona com modelo local
- [ ] O Senhor Niro pode usar o simulado diariamente

---

## 6. O que Você (Senhor Niro) Pode Fazer Agora

### Opção A: Tentar um modelo maior (recomendado)

```bash
# Instalar um modelo maior
ollama pull qwen3:8b
# ou
ollama pull llama3.1:8b

# Testar se funciona
"C:\Users\MATEUS\Documents\enem-agent\.venv\Scripts\python.exe" exemplos\loop_minimo.py "funções do 2º grau"
```

### Opção B: Usar provedor gratuito na nuvem

1. Criar conta no OpenRouter (console.groq.com ou openrouter.ai)
2. Obter API key gratuita
3. Configurar no `.env`:
   ```
   GROQ_API_KEY=sua_chave_aqui
   LLM_PROVIDER=groq
   ```
4. Testar novamente

### Opção C: Usar apenas para testes com modelo falso

O sistema de testes com modelo falso já funciona perfeitamente. Você pode desenvolver e testar a lógica do loop sem precisar do modelo real. Quando tiver um modelo melhor, é só conectar.

---

## 7. Próximos Passos Sugeridos

1. **Imediato:** Tentar `ollama pull qwen3:8b` e testar novamente
2. **Curto prazo:** Se o modelo maior não funcionar, configurar um provedor gratuito (OpenRouter/Groq)
3. **Médio prazo:** Quando o gerador estiver funcionando, implementar as tarefas T-008 a T-012 (simulado, relatório, aprovar, fila, painel)
4. **Longo prazo:** Implementar o planejador (T-013) e o ciclo completo (T-015)

---

## 8. Arquivos Criados/Modificados nesta Sessão

| Arquivo | Status |
|---------|--------|
| `src/loop_agent/llm.py` | ✅ Atualizado (think:true, num_predict:900→1500, temperatura:0.2→0.1, few-shot, fallback para modelo alternativo, função testar_modelo_disponivel) |
| `src/loop_agent/gerador.py` | ✅ Reescrito (usa texto estruturado em vez de JSON, parse por regex mais robusto) |
| `src/loop_agent/validador.py` | ✅ Atualizado (usa chamar_llm_texto em vez de chamar_llm_json, validador de IA desabilitado pois modelo não suporta) |
| `src/loop_agent/orquestrador.py` | ✅ Corrigido (usa _gerador_mod para acesso ao gerador) |
| `tests/test_loop.py` | ✅ Atualizado (15 testes passando) |
| `docs/PLANO-MULTIAGENTE.md` | ✅ Criado (cópia do prompt do Claude) |
| `C:\Segundo Cérebro\enem-agent\PLANO-MULTIAGENTE.md` | ✅ Criado (cópia no cofre) |
| `C:\Segundo Cérebro\enem-agent\tarefas/T-001 a T-007` | ✅ Criados (7 cards de tarefa) |
| `C:\Segundo Cérebro\enem-agent\00-painel.md` | ✅ Criado (painel de status) |
| `docs/PLANO-MULTIAGENTE.md` | ✅ Criado (no repositório) |
| `.gitignore` | ✅ Atualizado (adicionados data/estado.json, data/eventos.jsonl, etc.) |
| Commit `b8c3cb1` | ✅ Feito |

---

**Conclusão:** O loop de agentes está **arquiteturalmente correto** e os **testes passam**, mas o **modelo local qwen3:4b não consegue gerar texto estruturado** de forma confiável. Para usar o sistema na prática, você precisará de um modelo maior (qwen3:8b+) ou de um provedor gratuito na nuvem (OpenRouter/Groq).