# Changelog

Todas as mudanças relevantes deste projeto são registradas aqui.
O formato segue [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e o
versionamento segue [SemVer](https://semver.org/lang/pt-BR/).

## [Não lançado]

### Adicionado

- Dockerfile e `docker-compose.yml` com modo demonstração por padrão e volume
  persistente para o histórico local.
- Templates de issue e pull request, `ROADMAP.md` e issues `good first issue`.
- README em inglês (`README.en.md`) e documento de arquitetura com diagramas
  Mermaid (`docs/ARQUITETURA.md`).

### Alterado

- Blueprint `rotas` dividido em `src/web/rotas/` (`comum`, `simulados`, `painel`
  e `geracao`), mantendo os endpoints usados pelos templates.

### Qualidade

- Cobertura de testes elevada de 61% para 76%, com testes da CLI e gate mínimo
  de 70% no CI.
- `mypy` adicionado ao CI e correções de tipagem em `src/`.
- 130 testes automatizados.

## [0.1.0] - 2026-12-01

### Adicionado

- Simulado no terminal com filtros por ano, área, nível e habilidade.
- Interface web local em Flask: montagem de simulado, correção imediata,
  classificação de erro, relatório, histórico, banco de questões e revisão de
  questões geradas por IA.
- Modo demonstração com três questões de exemplo (`python main.py web --demo`),
  sem depender do download do banco oficial. As sessões de exemplo não entram no
  histórico local.
- Identidade visual do modo demo: faixa global, rótulos “Exemplo”, contraste
  corrigido no hero e estado vazio orientando a baixar o banco oficial.
- Capturas reais da interface, GIF de 15 segundos, vídeo MP4 e preview social
  1280×640 em `docs/assets/`.
- Pipeline de download e conversão de 1.251 questões oficiais do ENEM (2017–2023).
- Vínculo com os microdados do INEP para nível e habilidade das questões de 2023.
- Gerador de questões com Groq como backend principal e Ollama como fallback offline.
- Relatório de desempenho por área, nível, habilidade e tipo de erro.
- Histórico compartilhado entre terminal e interface web em `data/user/historico.jsonl`.

### Qualidade

- 97 testes automatizados, com CI em Python 3.11, 3.12 e 3.13.
- Lint com Ruff, análise estática com Bandit e auditoria de dependências com pip-audit.
- Testes de segurança para redação de segredos, sanitização e proteção da interface web.

### Segurança e privacidade

- `.env`, dados locais, relatórios internos e artefatos de avaliação fora do Git.
- Interface web escutando em `127.0.0.1` por padrão, com CSP e proteção cross-site.
- Política de referrer `same-origin`: mantém a privacidade e evita que o navegador
  envie `Origin: null` nos formulários, o que bloqueava a própria interface.
- Sessões de simulado mantidas em memória; nenhuma telemetria.
