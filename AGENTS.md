# Regras de Desenvolvimento — enem-agent (Loop de Agentes)

> Este é o protocolo de desenvolvimento do projeto. As decisões de produto,
> arquitetura e revisão final são humanas; os agentes executam tarefas de
> implementação e QA sob revisão.

## Missão
Transformar o enem-agent em um sistema multiagente simples e seguro, que
gera, valida e usa questoes do ENEM 2027, com execucao local por padrao e
provedores gratuitos opcionais na nuvem.

## Onde pode escrever
- Só no repositório e no cofre do projeto. Nunca altere outras notas do cofre.

## Sem segredos
- Nenhuma chave, token ou senha no codigo, nos logs, nas notas ou no git.
- Configuracao sensivel so em .env, que fica no .gitignore.

## Local por padrao, gratis
- O padrao e usar o Ollama em http://localhost:11434.
- Groq e OpenRouter sao opcionais e gratuitos; so use se a chave estiver
  no .env e o usuario tiver configurado. Nada de API paga.

## Python 3.11+ no Windows (ambiente atual: 3.14)
- Use pathlib e encoding="utf-8" em todo open, read_text e write_text.
- Caminhos com espaco e acento (Segundo Cerebro) sempre entre aspas.

## Passos pequenos
- Uma tarefa por vez, uma branch por tarefa (agente/T-xxx-nome).
- Commits pequenos e testes antes de pedir revisao.

## Nada de loop infinito
- Toda repeticao tem limite (tentativas, tempo, oracao), lido de config.json.

## Um dono por arquivo
- Cada arquivo tem um agente que escreve nele; os outros so leem.

## Na duvida, pare
- Marque o card como blocked e explique em 3 linhas.

## So com aprovacao humana
- `git push`, apagar arquivos e qualquer comando destrutivo só com aprovação
  explícita.

## Padroes de agente (inspirado na Anthropic)
- Orchestrator-Workers: codigo Python decide a ordem, delega para workers
  (gerador, validador).
- Evaluator-Optimizer: gerador cria, validador avalia sem ver o gabarito,
  devolve feedback, repete ate aprovar ou estourar o limite.
- Human-in-the-Loop: questoes geradas so entram no simulado apos aprovacao
  humana (status aprovada_humana).
