# PRODUCT — Visão, requisitos e MVP

> SP01 encerrada/Gate B aprovado; SP02 não autorizada. Apenas núcleo/simulador/CI/harness implementados.
> Broker, sistemas reais, executor e superfícies de produto continuam planejados. LEGAL-01/LAB-01/BL-112 abertas.

O texto abaixo registra a visão e os critérios do roteiro anterior, não uma exigência de instalar Hermes no HomeManager AI. A [ADR-0015 aceita](adr/0015-nucleo-compartilhado-local-first.md) antecipa uma prévia local independente de agente. Ela não reclassifica o MVP-P nem autoriza distribuição.

## 1. Visão

Permitir que integradores e técnicos de automação façam engenharia, programação, administração, manutenção e
documentação de sistemas Home Manager conversando com o Hermes Agent por CLI ou pelos gateways de mensagens, com a
mesma segurança de um procedimento de engenharia bem conduzido: identificação inequívoca do sistema, plano revisável,
aprovação explícita de quem responde pela obra, execução verificada, reversão possível e documentação rastreável.

## 2. Usuários

| Persona | Necessidade |
| --- | --- |
| Técnico programador | Consultar sistemas, montar matrizes e planos, executar programações aprovadas |
| Responsável técnico | Revisar e aprovar planos; decidir pendências; acompanhar evidências |
| Administrador da instalação | Instalar, cadastrar operadores, conceder sistemas e níveis, revogar, auditar |
| Equipe de campo | Usar o caderno de comissionamento; registrar resultados |
| Desenvolvedor de outro agente | Usar as mesmas operações por MCP |

## 3. Requisitos funcionais

| ID | Requisito | Fase |
| --- | --- | --- |
| FR-01 | Instalação por terceiros sem dependência de infraestrutura, dados ou serviços da mantenedor | MVP |
| FR-02 | Cadastro e validação de credenciais individuais do operador, sem exposição ao modelo | MVP |
| FR-03 | Profile dedicado de referência | MVP |
| FR-04 | Listar sistemas concedidos ao operador e descrevê-los | MVP |
| FR-05 | Inventário de ambientes, módulos, entradas, saídas e dispositivos | MVP |
| FR-06 | Snapshot completo e diff de eventos de tecla | MVP |
| FR-07 | Importar topologia e personalização; construir matrizes física e lógica; detectar paralelos e conflitos | MVP |
| FR-08 | Gerar plano de programação de HomePads e pulsadores com hash canônico | MVP |
| FR-09 | Aprovar plano por comando fora do LLM com fator do operador | MVP |
| FR-10 | Executar plano aprovado com precondição, releitura, parada em divergência e retomada | MVP |
| FR-11 | Detectar alterações fora do escopo; gerar plano de reversão | MVP |
| FR-12 | Gerar relatório técnico a partir dos dados estruturados | MVP |
| FR-13 | Operar pela CLI e por pelo menos um gateway qualificado | MVP |
| FR-14 | Consultar pedidos e personalizações no ADM | Leitura no conector na SP03 (BL-305), usada pelo planejamento do MVP; ferramenta dedicada de consulta comercial pós-MVP (SP06) |
| FR-15 | Cadastros L3: ambientes, funções de saída, dispositivos, dispositivos IR | Pós-MVP (SP06, BL-601) |
| FR-16 | Logs, relatório do sistema, status de comunicação dos módulos | Leitura no conector na SP03 (BL-303), usada pelo executor; ferramentas de diagnóstico para o operador pós-MVP (SP06) |
| FR-17 | Caderno de comissionamento, manual e As Built | Pós-MVP (SP07) |
| FR-18 | Servidor MCP | Pós-MVP (SP06) |
| FR-19 | Gateways adicionais (WhatsApp, Slack) | Pós-MVP (SP06) |
| FR-20 | Integração opcional com Heditor | Pós-MVP (SP07) |
| FR-21 | Controle físico (L4) | Fora de escopo; exige arquitetura própria |

## 4. Requisitos não funcionais

| ID | Requisito |
| --- | --- |
| NFR-01 | Somente leitura por padrão; escrita exige concessão, plano e aprovação (SECURITY §5–6) |
| NFR-02 | Políticas efetivas com YOLO ligado e com o modelo comprometido (ADR-0003) |
| NFR-03 | Credenciais nunca em prompts, respostas, logs, relatórios ou repositório |
| NFR-04 | Independente de provedor de IA: nenhuma lógica depende de recurso de um modelo específico |
| NFR-05 | Uma lógica de negócio para todos os canais |
| NFR-06 | Auditoria append-only, sanitizada, verificável |
| NFR-07 | Testes automatizados sem sistema real; cobertura de casos de segurança obrigatória |
| NFR-08 | Versionamento SemVer; faixa de versões do Hermes declarada e testada |
| NFR-09 | Documentação suficiente para que qualquer agente ou pessoa retome o trabalho |
| NFR-10 | Desempenho: inventário de um sistema de até 8 módulos em menos de 2 min; execução de 50 operações em menos de 10 min, com releitura |
| NFR-11 | Recuperação: queda no meio de um lote não deixa operação gravada sem registro; retomada pelo ledger |
| NFR-12 | Linux como plataforma de referência do broker; macOS no modo `single-user`; Windows fora do MVP |
| NFR-13 | Python 3.11 a 3.14 (alinhado ao Hermes) |

## 5. Escopo

**Dentro:** consulta, auditoria, engenharia, planejamento, programação de ações de teclas, reversão, documentação; depois,
cadastros L3 e consultas administrativas.
**Fora:** acionamento de equipamentos, testes físicos, cenas executadas, restauração e reset, atualização de software,
rede e senhas, pedidos e compras, licenças, qualquer contorno de autenticação ou controle da plataforma.

## 6. MVP

### 6.1 Composição do MVP

Instalação independente, credenciais no broker, profile endurecido, consultas, inventário,
matrizes, planos, aprovação fora do LLM, execução/releitura/reversão, relatório HTML e CLI/gateway.
A maturidade do produto é dada pelos gates abaixo, não por procedimentos operacionais privados.

### 6.2 Três níveis de MVP

| Nível | O que significa | Exige | Gate |
| --- | --- | --- | --- |
| **MVP-S — funcional com simulador** | Todo o fluxo funciona contra o simulador e fixtures sintéticas, por CLI e por um gateway de teste; casos de segurança passando | SP01–SP05 | Gate F (parcial) |
| **MVP-I — integrado a plataforma real** | MVP-S + leitura e programação qualificadas num sistema Home Manager real autorizado, com reversão executada | MVP-S + LEGAL-01 (uso permitido) + LAB-01 | Gate F (completo) |
| **MVP-P — qualificado para distribuição pública** | MVP-I + revisão de segurança, histórico Git novo e limpo, licença, autorização de distribuição do fabricante ou exclusão do adaptador web, SBOM, `SECURITY.md`, instalação limpa por terceiros, revisão humana | MVP-I + SP08 | Gate R |

Testes locais verdes não tornam o produto pronto para publicação: o MVP-P exige os itens do Gate R e autorização
específica para criar o repositório remoto e publicar.

### 6.3 Condição externa

O MVP **utilizável com sistemas reais por terceiros** depende da autorização do fabricante ou de termos que permitam a
automação da interface web (ADR-0007, LEGAL-01). Sem ela, o MVP técnico é qualificado com o simulador e, internamente,
com o adaptador web em ambiente autorizado do mantenedor (LAB-01).

### 6.4 Critérios de aceitação do MVP

1. Instalação limpa por terceiro (TESTING §8) concluída sem nenhum recurso privado.
2. Todos os casos SEC, POL, APR, CAN, IDEM, CON, SCOPE, PHY, LEAK, INJ, ISO, YOLO, TGT, IFC, REV, AUD e REC passam.
3. Fluxo completo no simulador: consulta → inventário → matrizes → plano → aprovação → execução → evidências →
   reversão → relatório, por CLI e por Telegram.
4. Contador de efeitos físicos igual a zero em toda a suíte.
5. Qualificação em ambiente real autorizado: leitura, uma execução de pelo menos 10 operações e a reversão completa,
   com evidências no registro privado (somente MVP-I; critérios 1–4 bastam para o MVP-S).

### 6.5 Escopo exato ao fim da SP05

**Incluído:** instalação do plugin com pin e do broker (`isolated` e `single-user`); cadastro de operador, identidades
de canal, concessões e TOTP pela CLI administrativa; credenciais do operador no broker com validação; profile de
referência; consulta de sistemas concedidos; inventário de ambientes, módulos, entradas, saídas e dispositivos;
snapshot e diff de eventos de tecla; importação de topologia e personalização em CSV/JSON; matrizes física e lógica,
paralelos e conflitos; plano de ações de clique e segura; aprovação consolidada por `hhm approve` com fator humano, fora do
Hermes (ADR-0014; nunca pelo gateway); execução com precondição, releitura, parada em divergência e retomada; diff fora do escopo;
plano de reversão e sua execução aprovada; pacote de evidências; relatório técnico HTML; CLI e Telegram.

**Excluído:** cadastros L3 (ambientes, funções de saída, dispositivos, IR); ferramenta de consulta comercial de pedidos
(a leitura de personalização usada no planejamento está incluída); logs e relatório do sistema como ferramentas de
diagnóstico para o operador (o executor usa a leitura internamente); servidor MCP;
WhatsApp e Slack; PDF, caderno de comissionamento, manual e As Built; Heditor; leitura de plantas e PDFs de
topologia; qualquer acionamento físico (L4); onboarding de credenciais pelo chat; aprovação por segundo operador;
Windows.
