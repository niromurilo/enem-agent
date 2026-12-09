# Segurança

## Reportar vulnerabilidades

Prefira usar as [GitHub Security Advisories](https://docs.github.com/en/code-security/security-advisories) ou abra uma issue privada no repositório.

## O que não incluir em uma issue pública

Não inclua:
- Chaves de API, tokens ou senhas (incluindo `GROQ_API_KEY`)
- Conteúdo do arquivo `.env`
- Dados pessoais ou sensíveis
- Caminhos absolutos de usuário (`C:\Users\...`)

## Versões suportadas

A branch `main` é considerada estável. Releases são identificadas por tag `vX.Y.Z`.

## Interface web local

- A interface escuta em `127.0.0.1` por padrão. Só use `--host` para expor na rede se souber o que está fazendo.
- Não há autenticação: qualquer pessoa com acesso ao computador pode abrir a página.
- Formulários exigem a origem local (proteção contra requisições cross-site).
- As sessões de simulado em andamento ficam em `data/user/sessoes_ativas/` por até 6 horas; ao finalizar, o snapshot é removido.
- Relate qualquer suspeita de XSS, CSRF ou vazamento de chave pelas vias acima.

## Prazo de resposta

Esperamos responder a relatos de segurança em até 7 dias úteis.
