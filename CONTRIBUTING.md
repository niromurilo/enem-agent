# Contribuindo com o enem-agent

## Preparar o ambiente

1. Clone o repositório:
   ```bash
   git clone https://github.com/niromurilo/enem-agent.git
   cd enem-agent
   ```

2. Instale as dependências:
   ```bash
   python -m pip install -r requirements.txt
   ```

3. Para testes de desenvolvimento, instale também:
   ```bash
   python -m pip install -r requirements-dev.txt
   ```

4. Configure a IA (opcional para testes):
   ```bash
   copy .env.example .env
   # Preencha GROQ_API_KEY no .env se quiser usar o Groq
   ```

## Rodar os testes

```bash
python -m pytest -q
```

Os testes com Ollama (`@pytest.mark.ollama`) são pulados por padrão. Para rodá-los:
```bash
python -m pytest -m ollama
```

## Estilo de código

- Use nomes de variáveis completos (não abreviar `col`, `df`, `resp`, etc.).
- Prefira funções pequenas e código legível.
- Rode `ruff check .` antes de abrir um PR.
- Documente decisões em `docs/DECISOES.md`.

## Abrir issue ou PR

- Abra issues para bugs, melhorias ou novas funcionalidades.
- PRs devem passar pela CI (`ruff` e `pytest`) e por revisão antes do merge.

## O que não commitar

- Arquivos de dados: `data/raw/`, `data/processed/`, `data/user/`
- Chaves e segredos: `.env` (use apenas `.env.example`)
- Logs e progresso local de avaliação: `evals/*.log`, `evals/progresso.json`
- Questões oficiais, imagens, cache ou histórico pessoal
- Microdados do INEP (arquivos grandes, fora do escopo do repositório)

## Release

- A branch estável é `main`.
- Cada release é marcada por uma tag `vX.Y.Z`.
- A CI precisa estar verde antes de criar a tag.
