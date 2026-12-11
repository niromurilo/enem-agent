# Roadmap

Este roadmap é uma direção, não uma promessa de prazo. Ideias e correções
podem entrar antes do previsto; issues bem descritas ajudam a priorizar.

## v0.1 — base pública ✅

- Banco de 1.251 questões oficiais (2017–2023).
- Simulado no terminal e interface web local.
- Relatório por área, nível, habilidade e tipo de erro.
- Modo demonstração sem banco oficial.
- Geração com Groq, OpenRouter e fallback Ollama, com revisão humana.
- CI com testes em Python 3.11–3.13, cobertura mínima, Ruff, mypy e auditoria.
- Release `v0.1.0` com vídeo e capturas.

## Fase 2 — integração simulado + relatório ✅

- [x] Simulado web com correção imediata, classificação de erro e relatório por área, nível e habilidade.
- [x] Relatório histórico reaberto a partir de `data/user/historico.jsonl`.
- [x] Suporte a questões com figura no enunciado e nas alternativas.
- [x] Cookie por simulado e limite de quantidade no cliente e no servidor.
- [x] Fila de tarefas, comando `aprovar` e ciclo `gerar → validar → aprovar → simular → relatar`.

## Fase 3 — orquestração completa

- [x] T-013 — planejador que lê o relatório mais recente e cria tarefas para as
  três habilidades com menor taxa de acerto.
- [x] T-014 — travas globais: `max_rodadas`, orçamento diário, detecção de
  “sem progresso” e `parar.flag`.
- [x] T-015 — ciclo completo sem intervenção manual, com teste de integração
  usando modelo falso. O ciclo marca `aprovada_auto` (não entra no simulado) e
  chama o planejador; T-015a/b concluídos.
- [ ] T-015c (opcional) — smoke real do ciclo com Ollama, fora do CI padrão.
- [ ] T-016 a T-018 (opcionais) — despachador entre agentes, avaliação de
  LangGraph e agendamento noturno.

## v0.2 — experiência de estudo

- [x] Revisão das questões no relatório: enunciado, sua resposta, gabarito,
      explicação e tipo de erro.
- [x] Banco navegável com busca textual e filtros, sem expor o gabarito antes
      de responder.
- [x] Retomar simulado em andamento: snapshots JSON com TTL de 6 horas, card
      “Continuar simulado” na home e texto de salvamento corrigido.
- [x] Evolução no histórico: gráfico dos últimos 10 simulados, comparação em
      p.p. com o anterior, variação por área e sequência de estudos.
- [ ] Atalhos de teclado A–E para responder e Enter para avançar.
- [ ] Revisão espaçada simples a partir dos erros registrados.
- [ ] Exportar e importar histórico em JSON.
- [ ] Filtros combinados por habilidade e dificuldade na mesma tela.
- [ ] Melhorar acessibilidade (foco visível, rótulos e contraste).
- [x] Cobrir formatação web e casos de borda (URLs de imagem, HTML, datas e
      durações).
- [ ] Ampliar a cobertura de testes das rotas e templates web.

## v0.3 — dados e cobertura

- [ ] Ligar automaticamente os microdados do INEP para 2017–2022 quando disponíveis.
- [ ] Exibir nível e habilidade com cobertura explícita por ano.
- [ ] Suportar questões com imagem no fluxo web sem depender de host externo.
- [ ] Documentar o pipeline de dados com um exemplo pequeno e reproduzível.

## v1.0 — produto instalável

- [ ] Empacotar a interface web em um executável para Windows.
- [ ] Assistente de primeira execução (baixar dados, escolher provider).
- [ ] Modo offline completo com Ollama.
- [ ] Backup e restauração dos dados locais.
- [ ] Guia de contribuição para quem nunca mexeu no projeto.

## Fora do escopo

- Contas de usuário, nuvem ou sincronização entre dispositivos.
- Telemetria, anúncios ou coleta automática de dados.
- Distribuir provas oficiais do INEP dentro do repositório.
- Substituir a revisão humana das questões geradas por IA.

## Como ajudar

- Issues com `good first issue` são um bom ponto de entrada.
- Leia [CONTRIBUTING.md](CONTRIBUTING.md) antes de abrir um PR.
- Sugestões de roadmap podem ser discutidas em uma issue de funcionalidade.
