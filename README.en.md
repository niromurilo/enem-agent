# enem-agent

[![CI](https://github.com/niromurilo/enem-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/niromurilo/enem-agent/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-059669.svg)](LICENSE)

**Português:** [README.md](README.md) · **English:** README.en.md

A study agent for Brazil's ENEM exam with a local web interface, a terminal quiz, AI-generated questions (Groq and OpenRouter in the cloud, Ollama as an offline fallback) and a performance report.

![enem-agent web interface in demo mode](docs/assets/home.png)

## What it does

- **1,251 official ENEM questions** (2017–2023) downloaded from the public `api.enem.dev` API.
- **Local web interface** to build practice exams, answer with instant feedback, classify each mistake and review a report by area, difficulty, skill and error type.
- **Demo mode** with three hand-written questions: `python main.py web --demo`, no official database required.
- **Terminal quiz** with filters for year, area, difficulty and INEP skill.
- **Performance report** with review suggestions and a history shared between the web UI and the CLI.
- **AI question generator** with Groq, OpenRouter and local Ollama fallback. Generated questions stay in a review queue until a human approves them.
- **Quality gates**: 401 tests, 78.38% coverage, Ruff, mypy, Bandit and `pip-audit` on Python 3.11, 3.12 and 3.13.

## Try it in 30 seconds

```bash
git clone https://github.com/niromurilo/enem-agent.git
cd enem-agent
python -m pip install -r requirements.txt
python main.py web --demo
```

The browser opens at `http://127.0.0.1:5000` with a demo banner. You can also run the demo in the terminal:

```bash
python main.py simulado --demo
```

![Demo: from building the exam to the report](docs/assets/demo.gif)

To use the full database:

```bash
python -m src.data_enem 2017 2018 2019 2020 2021 2022 2023
python main.py web
```

## Web interface

The web UI runs only on your machine and needs no account.

- Build exams with filters for year, area, difficulty and INEP skill.
- Get instant feedback and tag the reason for each mistake.
- Review results by area, difficulty, skill and error type.
- Resume an exam in progress for up to 6 hours, even after restarting the server.
- Track your progress in the history with a chart, area comparison and study streak.
- Browse the question bank and the coverage of INEP metadata.
- Generate questions with AI and approve or discard them before use.

| Build an exam | Instant feedback | Report |
|:---:|:---:|:---:|
| <img src="docs/assets/novo-simulado.png" width="280" alt="Exam builder form"> | <img src="docs/assets/feedback.png" width="280" alt="Instant feedback with explanation"> | <img src="docs/assets/relatorio.png" width="280" alt="Performance report by area, difficulty and skill"> |

| Question bank |
|:---:|
| <img src="docs/assets/banco.png" width="560" alt="Question bank screen with search, year, area and difficulty filters, and INEP skill coverage"> |

Active exam sessions are stored in `data/user/sessoes_ativas/` for up to 6 hours and can be resumed from the home page, even after a server restart. History is written to `data/user/historico.jsonl` and is never committed.

## AI generation

Configure Groq (free key at <https://console.groq.com/keys>), OpenRouter (free key at <https://openrouter.ai/keys>) and optionally Ollama for offline use:

```bash
copy .env.example .env
ollama pull qwen3:8b
```

```bash
# Generate from a text
python -m src.cli gerar --area Matematica --assunto "Geometria" --texto "Se x + 2 = 5, qual é x?"

# Review the queue
python -m src.cli geradas --pendentes
python -m src.cli verificar gerada-abc123
```

With `LLM_PROVIDER=auto`, the client tries Groq first, then OpenRouter when configured, and finally local Ollama. An explicit `LLM_PROVIDER=ollama` keeps everything on your machine. Generated questions only enter practice exams after `verificar` marks them as reviewed.

## Development

```bash
python -m pip install -r requirements-dev.txt
ruff check .
mypy src
pytest -q --cov=src --cov-report=term-missing
```

Docker is optional; the Python setup above is the main path. If you want to try the container:

```bash
docker compose up --build
```

To use the Ollama running on the host from inside the container:

```bash
ollama pull qwen3:8b
LLM_PROVIDER=ollama OLLAMA_BASE_URL=http://host.docker.internal:11434 docker compose up --build
```

The Compose file declares `host.docker.internal` in `extra_hosts`, so the name also works on Linux. If the connection is refused, configure Ollama to listen outside loopback (`OLLAMA_HOST=0.0.0.0:11434`) and restart it; do this only on a trusted network. On PowerShell, set the variables with `$env:LLM_PROVIDER="ollama"` and `$env:OLLAMA_BASE_URL="http://host.docker.internal:11434"` before `docker compose up --build`.

Architecture and request flow: [docs/ARQUITETURA.md](docs/ARQUITETURA.md). Case study: [docs/ESTUDO-DE-CASO.md](docs/ESTUDO-DE-CASO.md). Roadmap: [ROADMAP.md](ROADMAP.md). Portuguese documentation: [README.md](README.md).

## Limitations

- Difficulty and INEP skill metadata are available mainly for 2023.
- Questions with figures are excluded by default; use `--com-figuras` in the terminal or the “Include figure questions” toggle in the web UI.
- AI-generated questions can be wrong and require human review.
- Official question data is not distributed in this repository; download it with the provided scripts.

## Author

Built by **Murilo Santos (Niro)**.

## Privacy and license

The web server listens on `127.0.0.1`, keeps in-progress sessions as snapshots in `data/user/sessoes_ativas/` for 6 hours so they can be resumed after a restart, and has no telemetry. Groq and OpenRouter receive the source text sent for generation; Ollama keeps everything local. Do not paste personal or sensitive data into the generator.

Independent project, not affiliated with INEP/MEC. MIT License.
