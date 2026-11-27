# ADR-0013 — Stack e ferramentas de desenvolvimento

Status: **Aceita** — Gate A, 2026-11-26 (D-01) · Criada: 2026-11-25 (SP00)

## Contexto
A fundação deve ser tipada, testável e compatível com o ecossistema Python do Hermes, sem instalações globais.
Python 3.12 e 3.14 foram qualificados; a faixa declarada inclui 3.11, ainda sem qualificação.

## Alternativas
1. **Python** com pydantic v2, pytest, ruff, mypy, em venv do projeto.
2. **TypeScript/Node** para o broker e o plugin MCP: bom ecossistema MCP, mas plugin Hermes é Python, e o reaproveitamento
   de referência se perde.
3. **Go ou Rust** para o broker (binário estático, isolamento simples) com plugin Python: duas linguagens e duas
   cadeias de suprimentos desde a SP01.

## Decisão (proposta)
Opção 1.
- Python ≥ 3.11; testes em 3.12 e 3.14 no host e 3.11 em contêiner quando disponível.
- pydantic v2 para modelos e JSON Schema; canonicalização e hash próprios com `hashlib` (ADR-0005).
- pytest, hypothesis, pytest-cov; ruff; mypy `--strict` no pacote.
- bandit, pip-audit, pip-licenses e gitleaks (binário fixado por versão e hash), instalados no venv do projeto ou
  executados em contêiner, nunca globalmente.
- Layout `src/`, empacotamento com hatchling; lockfile com hashes por pip-tools (uv é aceitável se instalado no venv
  do projeto).
- Dependências entram só na sprint que as usa (cryptography e pyotp na SP02, playwright na SP03, jinja2 na SP05).

## Consequências
- Uma linguagem, alinhada ao Hermes e ao piloto; os testes de contrato com o Hermes rodam no mesmo interpretador.
- O isolamento do broker vem do sistema operacional (ADR-0003), não da linguagem.
- Revisitar se o broker precisar ser distribuído como binário único (avaliar no Gate F).
