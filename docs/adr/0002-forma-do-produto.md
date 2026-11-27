# ADR-0002 — Forma do produto: biblioteca + broker + plugin Hermes; MCP e CLI como superfícies

Status: **Aceita** — Gate A, 2026-11-26 (D-01) · Criada: 2026-11-25 (SP00)

## Contexto
A integração requer interfaces reutilizáveis sem confiar em instruções textuais como fronteira de segurança.
Plugins rodam no processo do agente; biblioteca e serviço isolado permitem separar política e credenciais.

## Alternativas
1. **Só skill**: zero código; segurança textual; inaceitável para escrita.
2. **Skill + scripts**: scripts executados pelo terminal do agente; o agente pode chamar qualquer coisa; sem política.
3. **Plugin Hermes no processo**: ferramentas tipadas e comandos; mas plugins rodam com privilégio do agente, sem
   separação de segredos.
4. **Servidor MCP próprio**: reutilizável por outros agentes; não tem comandos fora do LLM nem guarda de outros
   toolsets.
5. **Biblioteca núcleo + broker local + clientes finos** (plugin Hermes como superfície primária, MCP e CLI como
   secundárias).

## Decisão
Opção 5. Toda regra de negócio e de segurança fica na biblioteca executada **dentro do broker**. O plugin Hermes é o
canal de distribuição principal (ferramentas, comandos de aprovação, hook de guarda, skill embutida). O servidor MCP
e a CLI usam o mesmo broker. A skill só orienta o modelo e referencia ferramentas.

## Consequências
- Mais um processo para instalar e supervisionar; compensado pela separação de segredos (ADR-0003, ADR-0004).
- O modo `dev` roda o broker embutido no mesmo usuário para facilitar desenvolvimento, restrito ao simulador e à
  leitura (ARCHITECTURE §7).
- A superfície MCP pode ser entregue depois do MVP sem retrabalho.
