## Resumo

<!-- O que muda e por quê? -->

## Tipo de mudança

- [ ] Correção de bug
- [ ] Nova funcionalidade
- [ ] Refatoração
- [ ] Documentação
- [ ] Infraestrutura / CI
- [ ] Dados ou pipeline do ENEM/INEP

## Como testar

<!-- Passos para reproduzir a mudança, incluindo comandos e filtros usados. -->

```bash
ruff check .
mypy src
pytest -q --cov=src
```

## Checklist

- [ ] O comportamento público está documentado (README, docstring ou docs/).
- [ ] Adicionei ou atualizei testes para a mudança.
- [ ] Não incluí `.env`, dados de `data/raw/`, `data/processed/` ou `data/user/`.
- [ ] A interface continua local por padrão e sem telemetria.
- [ ] Atualizei `CHANGELOG.md` quando a mudança é visível para o usuário.

## Issues relacionadas

<!-- Ex.: Closes #123 -->
