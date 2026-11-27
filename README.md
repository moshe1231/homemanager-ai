# HomeManager AI

Integração comunitária independente para profissionais de automação residencial utilizarem IA na engenharia, programação, auditoria e documentação técnica de seus projetos Home Manager. Gratuita, sem SaaS, sem afiliação, patrocínio, certificação ou aprovação do fabricante. Objetivo: código aberto após decisão de licença e autorização de distribuição. Hoje: repositório privado, pré-release, somente a fundação sintética qualificada.

English: An independent community AI integration for Home Manager professionals, designed for project engineering, programming, auditing and technical documentation across multiple AI agents. Intended for open-source distribution after licensing and authorization; not an official manufacturer product.

Um núcleo, instalação local e agentes à escolha do integrador. A V0 privada de consulta e planejamento em simulador foi autorizada no CP22. Autorização não é homologação. Veja a [decisão local-first](docs/adr/0015-nucleo-compartilhado-local-first.md).

## Experimentar a V0 privada

[Primeira tarefa (pt-BR)](docs/QUICK-START.md) · [Quick Start (English)](docs/QUICK-START.en.md) · [Instalação, agentes e recuperação](docs/INSTALL-PREVIEW.md) · [Compatibilidade efetivamente ensaiada](docs/COMPATIBILIDADE-V0.md).

A CLI `homemanager-ai` abre `system-a`, lista ambientes e equipamentos, compara personalização e ligações de HomePads e apresenta um plano validado. Ela não aprova nem executa o plano. A [skill única](skills/homemanager-ai/SKILL.md) usa os mesmos comandos disponíveis ao integrador; ver [decisões de reuso](docs/REUSO-CP22.md). A instalação do núcleo não requer agente nem inferência.

## Estado qualificado da fundação (SP01)

SP01 encerrada; Gate B aprovado pelo mantenedor após revisão independente.
Python 3.12 e 3.14 qualificados: 520 testes por runtime, incluindo 96 do scanner,
mais 23 contratos Hermes (543 casos distintos). Python 3.11 ainda não qualificado.
Núcleo com 100% de linhas e 315/316 ramos; política 64/64 ramos.
Baseline de produção PARTIAL aceita, sem ampliar inspeção de Vault ou outros projetos.
SP02 não autorizada. Esta árvore tem histórico novo; evidências originais ficam privadas.

Implementado: domínio tipado, schemas, canonicalização restrita, política determinística,
auditoria encadeada, contratos, lease em memória e simulador sintético.
Não implementado: broker isolado, credenciais/sessões reais, fator humano, aprovação
persistente, executor real, adaptador web ou plugin de produto. O harness não é o plugin.

## Segurança

Somente leitura por padrão, operação desconhecida negada, catálogo sem acionamento físico.
CHAT sempre negado; WEB não qualificado. A CLI futura do broker exigirá fator humano
independente; UID, terminal ou TTY/PTY isoladamente não provam aprovação.
Não fornecer códigos secretos ao chat ou a modelos.

## Desenvolvimento

Ver [DEVELOPMENT](docs/DEVELOPMENT.md), [ARCHITECTURE](docs/ARCHITECTURE.md),
[SECURITY](docs/SECURITY.md), [TESTING](docs/TESTING.md), [ADRs](docs/adr/README.md),
[ROADMAP](docs/ROADMAP.md), [BACKLOG](docs/BACKLOG.md) e [PROJECT_STATUS](PROJECT_STATUS.md).
Especificações planejadas preservadas em [PRODUCT](docs/PRODUCT.md),
[PROGRAMMING-ENGINE](docs/PROGRAMMING-ENGINE.md), [DOCUMENTATION-ENGINE](docs/DOCUMENTATION-ENGINE.md),
[GATEWAYS](docs/GATEWAYS.md) e [HERMES-COMPATIBILITY](docs/HERMES-COMPATIBILITY.md).

## Licença e distribuição

Nenhuma licença foi concedida nesta preparação. Apache-2.0 é candidata, não aprovada.
BL-112 e LEGAL-01 permanecem abertas; LAB-01 exige laboratório expressamente autorizado.
Não distribuir componentes de terceiros nem detalhes internos do fabricante sem autorização.
O primeiro push privado do candidato e a renomeação do mesmo repositório foram verificados. O CP22 permite branches sanitizadas e PRs privados, não push direto em main, release pública ou uso real.
