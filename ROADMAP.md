# Roadmap

Este roadmap é uma direção, não uma promessa de prazo. Ideias e correções
podem entrar antes do previsto; issues bem descritas ajudam a priorizar.

## v0.1 — base pública ✅

- Banco de 1.251 questões oficiais (2017–2023).
- Simulado no terminal e interface web local.
- Relatório por área, nível, habilidade e tipo de erro.
- Modo demonstração sem banco oficial.
- Geração com Groq e fallback Ollama, com revisão humana.
- CI com testes em Python 3.11–3.13, cobertura mínima, Ruff, mypy e auditoria.
- Release `v0.1.0` com vídeo e capturas.

## v0.2 — experiência de estudo

- [ ] Atalhos de teclado A–E para responder e Enter para avançar.
- [ ] Revisão espaçada simples a partir dos erros registrados.
- [ ] Exportar e importar histórico em JSON.
- [ ] Filtros combinados por habilidade e dificuldade na mesma tela.
- [ ] Melhorar acessibilidade (foco visível, rótulos e contraste).
- [ ] Ampliar a cobertura de testes da camada web e da formatação.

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
