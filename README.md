# hermes-homemanager

Fundação de uma integração independente entre Hermes Agent e sistemas Home Manager.
Não afiliado ao fabricante nem à Nous Research. Pré-release, sem uso em produção.

## Estado qualificado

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
Nenhum remoto, push, release ou publicação pública está autorizado por esta árvore.
