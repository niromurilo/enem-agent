"""enem-agent - Agente local de simulados para o ENEM.

Modulos:
- schema.py: formato e validacao da questao.
- llm_client.py: geracao com Groq/OpenRouter (nuvem) e fallback Ollama (local).
- data_enem.py: download e conversao das questoes da API publica.
- inep_microdados.py: ligacao com os microdados oficiais do INEP.
- quiz.py: aplica o simulado e registra as respostas.
- report.py: estatisticas e o que revisar.
- cli.py: interface de linha de comando.
- config.py: caminhos compartilhados.
- console.py: configuracao de saida do terminal.
- texto.py: normalizacao e sanitizacao de texto.
"""
