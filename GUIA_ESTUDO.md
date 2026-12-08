# GUIA DE ESTUDO — enem-agent

**Projeto:** enem-agent — Sistema de estudo para o ENEM com geração, validação e uso de questões via IA  
**Versão:** 0.1.0  
**Linguagem:** Python 3.14  
**Autor:** Senhor Niro  
**Propósito:** Este documento serve como material de estudo para entender o projeto do zero, os conceitos de programação envolvidos e as tecnologias que o fazem funcionar.

---

## 1. O QUE É O ENEM-AGENT?

O **enem-agent** é um sistema local e gratuito que ajuda a estudar para o ENEM (Exame Nacional do Ensino Médio). Ele não é apenas um banco de questões: é um **sistema multiagente** onde diferentes "funcionários" de código trabalham juntos para:

1. **Gerar** novas questões com IA (baseado em textos que você fornece)
2. **Validar** se as questões estão corretas (5 alternativas, gabarito A-E, sem repetições)
3. **Aprovar** questões (apenas você, o humano, pode liberar uma questão para o simulado)
4. **Aplicar simulados** com questões oficiais do INEP (2017–2023) e questões aprovadas por você
5. **Gerar relatórios** com estatísticas de desempenho e recomendações de estudo
6. **Planejar** automaticamente o que estudar baseado nos seus pontos fracos

Tudo isso roda no **seu computador**, sem depender de servidores externos (exceto opcionalmente a IA via Groq/OpenRouter). Tudo é gratuito.

---

## 2. PILHA DE TECNOLOGIA (STACK)

Abaixo estão todas as tecnologias usadas, com explicação do que cada uma faz e por que foi escolhida.

### 2.1 Python 3.14

É a linguagem de programação do projeto. Python é uma linguagem de alto nível, interpretada, de propósito geral, conhecida por ser fácil de ler e escrever.

**Por que Python?**
- Sintaxe próxima do inglês (fácil para iniciantes)
- Ecossistema enorme de bibliotecas (IA, web, dados, automação)
- Ótimo para scripts de automação e integração com APIs

**Conceitos de Python usados neste projeto:**
- `from __future__ import annotations` — permite usar type hints modernos em versões antigas
- `typing` (list, dict, str, int, Any, Optional) — tipagem estática opcional
- Pydantic — validação de dados com classes
- `pathlib.Path` — manipulação de caminhos de arquivo de forma segura
- `json` — leitura e gravação de arquivos JSON
- `argparse` — interface de linha de comando (CLI)
- `contextlib.suppress` — ignora erros esperados (ex: arquivo não existe)

---

### 2.2 Pydantic v2

Pydantic é uma biblioteca de validação de dados. Ela permite definir **esquemas** (modelos) e garante que os dados entrando no sistema estejam no formato correto.

**Exemplo do projeto:**
```python
class QuestaoGerada(BaseModel):
    id_questao: str
    area: str  # deve ser "Matematica", "Linguagens", "Natureza" ou "Humanas"
    gabarito: Literal["A", "B", "C", "D", "E"]  # só aceita essas letras
    verificada: Literal["nao", "sim"] = "nao"
    status: Literal[
        "rascunho", "validada_auto", "aprovada_auto",
        "aprovada_humana", "rejeitada",
    ] = "rascunho"
```

Se você tentar criar uma `QuestaoGerada` com `gabarito: "Z"`, o Pydantic lança um erro imediatamente. Isso evita bugs difíceis de encontrar depois.

**Por que usar?**
- Deteta erros cedo
- Documentação viva (o código diz quais campos são obrigatórios)
- Serialização automática para JSON

---

### 2.3 Ollama

Ollama é um programa que roda **modelos de IA locais** no seu computador. Você não precisa enviar dados para a nuvem; tudo processa localmente.

**Modelos usados:**
- `qwen3:8b` — modelo local padrão, de 8 bilhões de parâmetros; gera texto estruturado, mas ainda pode errar o gabarito
- `qwen3:4b` — modelo menor (4B), usado anteriormente, mas não gerava JSON confiável

**Como o projeto usa o Ollama:**
- Via HTTP na porta `11434`
- Endpoint `/api/chat` para enviar mensagens e receber respostas
- Parâmetros: `temperature` (criatividade), `num_predict` (tamanho da resposta), `think` (raciocínio visível)

**Vantagem:** Privacidade total. Suas questões e dados nunca saem do seu PC.

---

### 2.4 Groq e OpenRouter (provedores de nuvem gratuitos)

Quando o provedor principal não consegue gerar uma resposta, o sistema tenta os seguintes na ordem:

- **Groq:** API rápida, compatível com OpenAI. Modelo: `openai/gpt-oss-120b`
- **OpenRouter:** Gateway que acessa vários modelos gratuitos. Modelo: `nvidia/nemotron-3-ultra-550b-a55b:free`

**Ordem de tentativa (fallback):**
1. Groq (nuvem, rápido; só entra se `GROQ_API_KEY` estiver preenchida)
2. OpenRouter (nuvem, gratuito)
3. Ollama (local, quando o serviço está rodando em `localhost:11434`)

Se um falhar (erro de chave, rate limit, sem internet), o sistema pula automaticamente para o próximo. Isso é chamado de **fallback** ou **degraça sob falha**.

---

### 2.5 Flask

Flask é um microframework web para Python. Ele permite criar uma interface acessível pelo navegador (`http://127.0.0.1:5000`).

**O que o Flask faz no projeto:**
- Exibe o simulado no navegador (questões com alternativas A–E)
- Recebe a resposta do usuário
- Calcula acertos e erros
- Gera relatório visual
- Serve imagens via proxy (para evitar problemas de CORS)

**Por que Flask?** É leve, simples de configurar e roda localmente sem instalação complexa.

---

### 2.6 pytest

pytest é a biblioteca de testes automatizados do Python. Ela permite escrever testes que verificam se o código funciona corretamente.

**No projeto:** 214 testes passando. Isso inclui:
- Testes de validação de esquema (Pydantic)
- Testes do validador de regras (código puro)
- Testes do planejador (T-013)
- Testes da fila de tarefas
- Testes de segurança (nenhum segredo exposto)

**Por que testar?** Garante que mudanças no código não quebrem o que já funcionava.

---

### 2.7 JSON e JSONL

O projeto armazena dados em arquivos de texto, não em banco de dados SQL.

- **JSON:** Formato de dados texto, fácil de ler por humanos e máquinas. Usado para questões, estado do sistema, configuração.
- **JSONL (JSON Lines):** Cada linha é um JSON completo. Usado para logs de eventos e histórico de respostas (não precisa ler o arquivo inteiro para adicionar uma linha).

---

## 3. ARQUITETURA DO PROJETO

O enem-agent segue o padrão **Orchestrator-Workers** (da pesquisa da Anthropic "Building Effective Agents").

### 3.1 As Duas Camadas

| Camada | O que faz | Quem roda |
|--------|-----------|-----------|
| **Camada A (Produto)** | Agentes Python que geram, validam e simulam questões | Você, ao estudar |
| **Camada B (Desenvolvimento)** | Hermes e OpenCode, que constroem e melhoram o produto | Você, ao programar |

Nunca misture as duas camadas no mesmo código.

### 3.2 Agentes da Camada A

| Agente | Tipo | O que faz |
|--------|------|-----------|
| Orquestrador | Código Python | Decide a ordem, aplica limites, registra eventos |
| Gerador | IA (Groq/OpenRouter/Ollama) | Cria 1 questão por chamada em texto estruturado |
| Validador | Regras + IA | Regras em código (5 alternativas, gabarito, duplicata) + IA resolve sem ver o gabarito |
| Simulado | Código | Sorteia questões, controla tempo, corrige, grava respostas |
| Relatório | Código + IA | Calcula estatísticas, IA escreve recomendação de estudo |
| Planejador | Código + IA | Lê relatório, escolhe 3 habilidades mais fracas, cria tarefas para o Gerador |

### 3.3 Regra de Ouro

**Questão feita por IA nunca entra no simulado sem sua aprovação.** O status segue:
- `rascunho` → criada pela IA
- `validada_auto` → passou nas regras de código
- `aprovada_humana` → você aprovou manualmente
- `rejeitada` → foi descartada

---

## 4. MÓDULO POR MÓDULO

### 4.1 `src/config.py`

Define caminhos absolutos do projeto. Usa `pathlib.Path` para funcionar em qualquer computador.

```python
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
USER_DIR = DATA_DIR / "user"
```

### 4.2 `src/texto.py`

Funções utilitárias de texto:
- `normalizar_texto()` — remove acentos e deixa minúsculo (para comparação justa de "Matemática" vs "matematica")
- `sanitizar_para_terminal()` — remove caracteres de controle e escapes ANSI (evita bagunça no terminal)
- `redigir_segredos()` — mascara chaves de API e tokens nos logs

### 4.3 `src/llm_client.py`

O coração da comunicação com IA. Suporta três provedores com fallback automático.

**Classes principais:**
- `ProvedorIA` — representa um provedor (nome, tipo, chave, URL, modelo, ativo)
- `LLMClient` — gerencia a ordem de tentativa e chama o provedor

**Método principal:** `gerar_questao(texto_entrada, area, assunto)`
1. Monta prompt para a IA
2. Tenta Groq → OpenRouter → Ollama
3. Se algum falhar, pula para o próximo
4. Limpa a resposta (remove tags `think`, blocos de código)
5. Valida com Pydantic (`QuestaoGerada`)
6. Retorna a questão ou erro

### 4.4 `src/generator.py`

Interface de alto nível para gerar questões. Usa `LLMClient` internamente. Funções:
- `gerar_questao_de_texto(texto, area, assunto)`
- `gerar_questao_de_arquivo(caminho, area, assunto)`
- `salvar_questao_gerada(questao)` — salva em `data/user/questoes_geradas.json`
- `verificar_questao_gerada(id_questao)` — marca como revisada

### 4.5 `src/quiz.py`

Módulo do simulado terminal. Classes e funções:
- `Quiz` — gerencia o estado do simulado (questões, respostas, índice atual)
- `aplicar_simulado(questoes)` — executa o simulado interativo no terminal
- `carregar_questoes(...)` — filtra questões do banco oficial e geradas
- `estatisticas_banco()` — resumo do banco de dados
- `ler_resposta()` — lê A–E do usuário
- `escolher_tipo_erro()` — menu de 6 tipos de erro (conhecimento, interpretação, cálculo, estratégia, desatenção, tempo)

### 4.6 `src/report.py`

Classe `Report` que calcula estatísticas do simulado:
- `total_acertos()` / `total_questoes()`
- `percentual_acertos()`
- `acertos_por_area()` — dicionário área → {acertos, total}
- `acertos_por_nivel()` — fácil, medio, dificil
- `tipos_erro_frequentes()` — qual tipo de erro ocorre mais
- `sugerir_revisao()` — lista de sugestões de estudo baseadas nos pontos fracos
- `gerar_relatorio_texto()` — monta texto formatado para exibição

### 4.7 `src/cli.py`

Interface de linha de comando. Subcomandos:
- `simulado` — roda um simulado com filtros (ano, área, nível, habilidade)
- `gerar` — gera questões com IA
- `verificar` — marca questão como verificada
- `aprovar` — marca questão como `aprovada_humana` (libera para simulado)
- `ciclo` — roda o fluxo autônomo: gerar → validar → `aprovada_auto` → planejar (sem simulado interativo)
- `geradas` — lista questões geradas
- `web` — abre interface Flask

### 4.8 `src/loop_agent/`

Módulo do loop de agentes (Fase 1 e 2).

#### `contratos.py`
Modelos Pydantic:
- `QuestaoGerada` — estrutura de uma questão
- `Parecer` — avaliação do validador (aprovado, problemas, justificativa)
- `Resultado` — resultado de execução (sucesso, status, mensagem, artifacts)
- `Tarefa` — unidade de trabalho no loop

#### `estado.py`
Estado compartilhado entre agentes:
- `ler_estado()` / `salvar_estado()` — leitura/escrita atômica em `data/estado.json`
- `registrar_evento()` — log de eventos em `data/eventos.jsonl`
- `hash_questao()` — hash SHA-1 para detectar duplicatas
- `criar_trava()` / `remover_trava()` — trava de 30 minutos para evitar corrupção

#### `llm.py`
Interface simplificada para o loop:
- `chamar_llm_json(sistema, usuario, modelo_classe, ...)` — chama IA com schema Pydantic
- `chamar_llm_texto(sistema, usuario, ...)` — chama IA com texto livre
- `testar_modelo_disponivel(modelo)` — testa se o modelo responde JSON válido

#### `gerador.py`
Gera questões via loop:
- `gerar_questao_loop(topico, area, assunto, chamar_llm_texto_fn, estado)` — gera, valida pelo contrato `QuestaoGerada` e retorna sucesso/falha

#### `validador.py`
Validador em duas camadas:
- `validar_regras(questao, estado)` — código puro: 5 alternativas, gabarito A–E, tamanho do enunciado, área válida, não-duplicata
- `avaliar_com_ia(...)` — IA resolve sem ver o gabarito; hoje está desabilitada por decisão, então a validação usa apenas regras de código
- `validar_questao(...)` — executa os dois em sequência

#### `orquestrador.py`
Loop principal:
- `orquestrar(topico, area, assunto, meta_aprovadas, max_tentativas)` — gera até atingir a meta ou estourar o limite
- Registra eventos em `data/eventos.jsonl`
- Escreve relatório no cofre do Obsidian
- Respeita `max_rodadas`, orçamento diário, `sem_progresso_limite` e `parar.flag`
- `Resultado.status`: `concluido`, `incompleto`, `bloqueado` ou `interrompido`
- `gerar_varios_topicos(...)` executa vários tópicos respeitando `max_rodadas`

#### `fila.py` (Fase 2)
Fila de tarefas com pastas:
- `pendente/` — esperando para ser feita
- `em_andamento/` — alguém está fazendo (trava)
- `concluido/` — terminou
- `falhou/` — deu erro

Funções: `criar_tarefa()`, `pegar_tarefa()`, `concluir_tarefa()`, `falhar_tarefa()`, `contar_por_status()`

#### `simulado.py` (Fase 2)
Simulado integrado ao loop:
- `carregar_questoes_simulado(area, quantidade)` — mistura questões oficiais do INEP + aprovadas_humana
- `aplicar_simulado(questoes, sessao_id)` — executa interativo, grava `respostas.jsonl`

#### `relatorio.py` (Fase 2)
Relatório com IA:
- `gerar_relatorio_simulado(respostas, questoes_por_id, sessao_id)` — estatísticas + recomendação da IA, grava no cofre

#### `planejador.py` (Fase 3 — T-013)
Planejador automático:
- `executar_planejador()` — lê relatório mais recente, identifica 3 habilidades mais fracas, cria tarefas na fila
- Se não houver relatório, usa tópicos padrão

---

## 5. CONCEITOS DE PROGRAMAÇÃO EXPLICADOS

### 5.1 SRP — Single Responsibility Principle

**O que é:** Cada classe ou função deve ter um único motivo para mudar.

**Exemplo no projeto:**
- `validador.py` só valida (não gera, não salva)
- `gerador.py` só gera (não valida, não simula)
- `relatorio.py` só gera relatório (não aplica simulado)

**Por que importa:** Se você quiser mudar como a validação funciona, mexe apenas no `validador.py`. O resto do projeto não quebra.

### 5.2 DRY — Don't Repeat Yourself

**O que é:** Não repita código. Se você precisa fazer a mesma coisa em dois lugares, crie uma função.

**Exemplo:** `_salvar_json()` em `estado.py` é usada por `salvar_estado()`, `criar_trava()`, `salvar_questao_gerada()`, etc. Todas usam a mesma escrita atômica.

### 5.3 Fallback / Degraça Sob Falha

**O que é:** Se um componente falha, o sistema tenta outro em vez de parar completamente.

**Exemplo:** Groq → OpenRouter → Ollama. Se o Groq não responder (chave inválida, sem internet), o sistema tenta o OpenRouter. Se esse também falhar, usa o Ollama local.

### 5.4 Idempotência

**O que é:** Executar a mesma operação várias vezes produz o mesmo resultado, sem duplicar dados.

**Exemplo:** `hash_questao()` cria um hash baseado no enunciado + alternativas. Antes de salvar uma questão, o sistema verifica se esse hash já existe. Se existir, não salva novamente.

### 5.5 Escrita Atômica

**O que é:** Escrever em um arquivo temporário e, só então, substituir o arquivo original. Isso evita corrupção se o programa travar no meio da escrita.

**Exemplo:** `_salvar_json()` escreve em `.tmp` e faz `os.replace(tmp, caminho)`.

### 5.6 Travas (Locks)

**O que é:** Impedir que dois processos modifiquem o mesmo dado ao mesmo tempo.

**Exemplo:** `criar_trava()` cria um arquivo `loop.lock`. Se outro processo tentar criar, vê que já existe e não executa. Após 30 minutos, a trava expira.

### 5.7 Human-in-the-Loop (HITL)

**O que é:** Um ser humano deve aprovar decisões importantes da IA.

**Exemplo:** Uma questão gerada pela IA só entra no simulado se você rodar `aprovar <id>`. A IA pode errar o gabarito; você é o filtro final.

### 5.8 Context Manager (`with`)

**O que é:** Garantir que recursos (arquivos, conexões) sejam liberados mesmo se houver erro.

**Exemplo:** `with open(caminho, "w", encoding="utf-8") as arquivo:` — o arquivo é fechado automaticamente ao sair do bloco.

---

## 6. FLUXO DO CICLO COMPLETO (FASE 3)

```
1. GERAR
   └─ Orquestrador chama Gerador (IA)
   └─ Gerador cria questão em JSON
   └─ Validador 1 (regras) verifica formato
   └─ Validador 2 (IA sem gabarito) verifica se gabarito está correto
   └─ Se aprovada: status = validada_auto

2. APROVAR
   └─ Você roda: python -m src.cli aprovar <id_questao>
   └─ Status muda para: aprovada_humana
   └─ Questão agora pode entrar no simulado

3. SIMULAR
   └─ python -m src.cli simulado --area Matematica --quantidade 10
   └─ Sistema sorteia questões oficiais + aprovadas_humana
   └─ Você responde A–E, mede tempo, classifica tipo de erro
   └─ Respostas gravadas em data/user/respostas.jsonl

4. RELATAR
   └─ Código calcula acertos por área, nível, tipo de erro
   └─ IA escreve 5–8 linhas de recomendação
   └─ Relatório gravado em cofre/relatorios/AAAA-MM-DD_HHMM_simulado_xxx.md

5. PLANEJAR (T-013)
   └─ Planejador lê relatório mais recente
   └─ Identifica 3 habilidades com menor acerto
   └─ Cria tarefas na fila para o Gerador criar questões desses tópicos
   └─ Volta ao passo 1
```

---

## 7. INTERFACE WEB (FLASK)

O projeto tem uma interface web acessível em `http://127.0.0.1:5000`.

### Rotas principais
| Rota | Método | O que faz |
|------|--------|-----------|
| `/` | GET | Página inicial com estatísticas do banco |
| `/simulado/novo` | GET/POST | Criar um novo simulado com filtros |
| `/simulado/<id>` | GET | Exibir uma questão do simulado |
| `/simulado/<id>/responder` | POST | Enviar resposta de uma questão |
| `/simulado/<id>/relatorio` | GET | Ver relatório do simulado concluído |
| `/gerar` | GET/POST | Gerar questões com IA |
| `/geradas` | GET | Listar questões geradas |
| `/geradas/verificar` | POST | Aprovar uma questão gerada |
| `/imagem-proxy?url=...` | GET | Proxy para imagens do enem.dev (evita CORS) |

### Proxy de Imagem

O navegador não consegue carregar imagens diretamente do `enem.dev` por restrições de CORS. O Flask faz um proxy:

1. Navegador pede: `/imagem-proxy?url=https://enem.dev/...`
2. Flask baixa a imagem do `enem.dev` (servidor para servidor, sem CORS)
3. Flask serve a imagem para o navegador com `Content-Type: image/png`

---

## 8. DADOS E ARMAZENAMENTO

### 8.1 Onde ficam os dados

| Pasta | O que armazena | No Git? |
|-------|---------------|---------|
| `data/raw/` | Dados brutos da API enem.dev | Não (.gitignore) |
| `data/processed/` | Questões processadas (2017–2023) | Não (.gitignore) |
| `data/user/` | Suas questões geradas, respostas, histórico | Não (.gitignore) |
| `data/estado.json` | Estado do sistema (total geradas, aprovadas) | Não (.gitignore) |
| `data/eventos.jsonl` | Log de eventos dos agentes | Não (.gitignore) |
| `data/fila/` | Tarefas pendentes/em andamento/concluído | Não (.gitignore) |

### 8.2 Por que não versionar dados?

Questões do ENEM são material oficial do INEP. Versioná-las no GitHub público poderia causar problemas legais. Além disso, bancos de dados grandes deixam o repositório pesado.

---

## 9. TESTES AUTOMATIZADOS

O projeto usa `pytest` com 214 testes.

### Como rodar
```bash
"C:\Users\MATEUS\Documents\enem-agent\.venv\Scripts\python.exe" -m pytest tests/ -q -m "not ollama"
```

### O que o `-m "not ollama"` faz
Pula testes que precisam do Ollama rodando localmente (marcados com `@pytest.mark.ollama`). Isso permite rodar testes sem ter o Ollama instalado.

### Teste com modelo falso
Muitos testes usam `unittest.mock.patch` para simular a resposta da IA. Isso permite testar a validação sem depender de conexão de internet.

### Exemplo de teste
```python
def test_geracao_valida_primeira_tentativa():
    gerador = LLMClient(modelo="qwen3:8b", provider="ollama")
    fake_json = {"message": {"content": JSON_VALIDO}}
    with patch.object(gerador.__class__, "_fazer_chamada", return_value=fake_json):
        resultado = gerador.gerar_questao("texto", "Matematica", "Geometria", tentativa_maxima=1)
    assert resultado["questao"] is not None
    assert resultado["questao"]["gabarito"] == "A"
```

---

## 10. GIT E CONTROLE DE VERSÃO

### Fluxo de trabalho (Hermes ↔ OpenCode)

1. OpenCode cria a branch `agente/T-XXX-nome`
2. OpenCode implementa e escreve testes
3. OpenCode passa o card para `review` (responsável: Hermes)
4. Hermes roda `pytest`, `ruff`, busca segredos
5. Se passou: Hermes faz `git commit` na branch
6. Senhor Niro revisa e faz `git merge` na `main`
7. Senhor Niro faz `git push` (apenas com aprovação explícita)

### Regras importantes
- Nunca commitar `.env` (chaves de API)
- Nunca commitar `data/raw/`, `data/processed/`, `data/user/`
- Nunca fazer `git push --all` ou `--tags`
- Commits pequenos, uma tarefa por vez
- Branch dedicada por feature

---

## 11. EXERCÍCIOS PRÁTICOS

### Nível 1 — Iniciante
1. Rode o simulado de demonstração: `python main.py simulado --demo`
2. Gere uma questão: `python -m src.cli gerar --area Matematica --assunto "Equações" --texto "Se x + 2 = 5, qual é x?" --quantidade 1`
3. Liste questões geradas: `python -m src.cli geradas --pendentes`
4. Aprove uma questão: `python -m src.cli aprovar <id_questao>`

### Nível 2 — Intermediário
1. Rode o simulado com filtro: `python -m src.cli simulado --area Matematica --quantidade 5`
2. Abra a interface web: `python -m src.cli web`
3. Modifique o `config.json` para mudar `meta_aprovadas` de 2 para 5
4. Crie seu próprio texto-base e gere 3 questões sobre ele

### Nível 3 — Avançado
1. Leia o código de `src/loop_agent/planejador.py` e entenda como ele extrai habilidades do relatório
2. Adicione um novo tipo de erro no `TIPOS_ERRO` em `src/quiz.py`
3. Crie um novo validador de regras (ex: rejeitar questões com menos de 100 caracteres no enunciado)
4. Modifique o `config.json` para mudar o orçamento diário de chamadas

### Nível 4 — Especialista
1. Rode o T-015c (smoke real do ciclo com Ollama) e registre tempo e falhas
2. Implemente o T-016 (despachador entre Hermes e OpenCode)
3. Crie um dashboard web que mostre evolução de acertos ao longo do tempo
4. Importe questões de 2024 e 2025 do site do INEP

---

## 12. GLOSSÁRIO

| Termo | Significado |
|-------|-------------|
| API | Interface de programação de aplicações — permite que dois programas se comuniquem |
| CLI | Interface de linha de comando — você digita comandos no terminal |
| ENEM | Exame Nacional do Ensino Médio — prova para entrar na universidade no Brasil |
| Fallback | Plano B — se A falhar, tenta B |
| Frontmatter | Bloco YAML no início de arquivos Markdown (entre `---`) |
| Git | Sistema de controle de versão — registra mudanças no código |
| HITL | Human-in-the-Loop — humano deve aprovar decisões importantes da IA |
| JSON | Formato de dados texto (`{"chave": "valor"}`) |
| JSONL | JSON Lines — uma linha JSON por linha de arquivo |
| ORM | Mapeamento objeto-relacional (não usado aqui; usamos JSON puro) |
| Pydantic | Biblioteca Python para validação de dados |
| SRP | Single Responsibility Principle — cada função faz uma coisa só |
| Template | Arquivo HTML com placeholders que são preenchidos pelo Python |

---

## 13. PRÓXIMOS PASSOS

Se você quiser continuar evoluindo o projeto:

1. **Revise e mergeie a T-015** (ciclo autônomo) na `main`
2. **Rode o T-015c** (smoke real com Ollama), se quiser validar o ciclo completo
3. **Implemente o T-016** (despachador entre Hermes e OpenCode)
4. **Importe questões de 2024/2025** do site do INEP
5. **Crie um dashboard** que mostre evolução de acertos por área ao longo do tempo
6. **Publique no GitHub** (apenas com sua aprovação explícita)

---

## 14. COMO RODAR TUDO (RESUMO RÁPIDO)

```bash
# Ativar ambiente virtual
"C:\Users\MATEUS\Documents\enem-agent\.venv\Scripts\activate"

# Rodar testes
python -m pytest tests/ -q -m "not ollama"

# Gerar uma questão
python -m src.cli gerar --area Matematica --assunto "Equações" --texto "Se x + 2 = 5, qual é x?" --quantidade 1

# Aprovar uma questão
python -m src.cli aprovar <id_questao>

# Rodar simulado
python -m src.cli simulado --area Matematica --quantidade 5

# Rodar ciclo autônomo (gera, valida, marca aprovada_auto e planeja)
python -m src.cli ciclo "funções do 2º grau" --area Matematica --meta 1

# Abrir interface web
python -m src.cli web
```

---

*Este guia foi escrito para ser lido do começo ao fim. Cada seção se baseia na anterior. Se algo não ficar claro, leia o código-fonte correspondente mencionado na seção.*
