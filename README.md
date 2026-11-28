# HomeManager AI

Veja como ficaria a programação de um HomePad **sem tocar em uma residência**. Esta prévia privada consulta um projeto fictício, compara as teclas e mostra um relatório. Não existe uma central para configurar nesta versão: não informe URL, usuário, senha ou token. Integração comunitária independente, sem SaaS e sem afiliação ou aprovação do fabricante.

English: An independent community AI integration for Home Manager professionals, designed for project engineering, programming, auditing and technical documentation across multiple AI agents. Intended for open-source distribution after licensing and authorization; not an official manufacturer product.

Um núcleo, instalação local e agentes à escolha do integrador. A V0 privada de consulta e planejamento em simulador foi autorizada no CP22. Autorização não é homologação. Veja a [decisão local-first](docs/adr/0015-nucleo-compartilhado-local-first.md).

## Começar pelo assistente local

1. **Obtenha a pasta completa** desta entrega com o mantenedor. Se receber um link privado do GitHub, confira se ele indica a revisão exata combinada (não `main`); no navegador, use **Code → Download ZIP**, extraia tudo e abra um terminal na pasta que contém o arquivo `homemanager`. Não é preciso usar Git. O commit anterior `6876f9afa338a7aa4388fa1c23c3187097745fb1` é a referência do instalador, **não contém este assistente**. Não há release pública.
2. **Execute `./homemanager`**. Se o ZIP perdeu a permissão de execução, use `bash ./homemanager`. Escolha **1 Instalar** e pressione Enter para continuar sem agente. O assistente mostra o destino e o que vai instalar. Digite `sim` para confirmar; Enter cancela. Espere **SIMULADOR | Diagnóstico** e **Efeitos físicos: 0**.
3. **Execute `./homemanager demo`** na mesma pasta para ver ambientes, pendências, plano e relatório. Para voltar outro dia, reabra essa pasta e use o mesmo comando. Não é preciso ativar ambiente virtual nem alterar o shell.

Use sua conta normal, sem `sudo`, com Bash e CPython **3.12 ou 3.14** com `venv` e `ensurepip`. O instalador obtém dependências verificadas do PyPI, ou usa uma pasta offline fornecida pelo suporte. Sem conta de IA, Hermes, VPS ou daemon. Linux é o caminho ensaiado do assistente; o [ensaio anterior no M5](PROJECT_STATUS.md) não qualifica o launcher novo.

**Quer usar um agente que já possui?** No menu, escolha Codex CLI, Claude Code ou Hermes durante a instalação (ou **4 Atualizar**). Depois use **3 Usar com meu agente** para ver onde abrir o cliente. O assistente não abre o agente nem faz login. A CLI e os agentes selecionados compartilham um só núcleo; nenhum exige os outros. Autenticação residencial futura teria de acontecer fora do agente, sob autorização separada; não há etapa de login da residência nesta prévia.

[Primeira tarefa (pt-BR)](docs/QUICK-START.md) · [Quick Start (English)](docs/QUICK-START.en.md) · [Instalação, agentes e recuperação](docs/INSTALL-PREVIEW.md) · [Compatibilidade efetivamente ensaiada](docs/COMPATIBILIDADE-V0.md).

A CLI instalada se chama `homemanager-ai`; o assistente usa o [instalador existente](scripts/install_preview.py) e essa CLI, sem instalar serviços. A [skill única](skills/homemanager-ai/SKILL.md) ensina os mesmos comandos. Instalar o software não aprova um plano. Testes de isolamento de clientes, inferência e homologação são trabalho separado de QA, não passos da instalação comum.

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
