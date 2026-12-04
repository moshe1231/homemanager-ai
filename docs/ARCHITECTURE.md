# ARCHITECTURE — Arquitetura recomendada

> SP01 encerrada/Gate B aprovado; SP02 não autorizada. Apenas núcleo/simulador/CI/harness implementados.
> Broker, sistemas reais, executor e superfícies de produto continuam planejados. LEGAL-01/LAB-01/BL-112 abertas.

Status: arquitetura aprovada no Gate A; ADR-0014 aceita na SP01-R1. O desenho do broker abaixo continua planejado
para SP02, não implantado. Gate B aprovado; SP01 encerrada; SP02 não autorizada. Decisões detalhadas em `docs/adr/`.

O desenho abaixo é a baseline do Gate A, com a aprovação fora do chat determinada pela ADR-0014. A [ADR-0015 aceita](adr/0015-nucleo-compartilhado-local-first.md) abre uma exceção estritamente sintética, sem escrita, para a CLI em processo; não abre acesso direto a credenciais, sessões ou sistemas reais.

## 1. Princípios

1. **O modelo de IA não é um componente de segurança.** Ele propõe; o código decide. Toda regra que protege sistema,
   cliente ou equipamento está em código determinístico, testado e fora do alcance do modelo.
2. **Somente leitura por padrão.** Escrita exige nível concedido, plano estruturado e aprovação humana vinculada ao
   hash do plano.
3. **Uma lógica, várias superfícies.** CLI, gateways do Hermes, MCP e outros agentes chamam o mesmo serviço; nada de
   regra de negócio por canal.
4. **Segredos fora do alcance do agente.** Credenciais e sessões autenticadas vivem num processo que o agente não
   consegue ler nem controlar.
5. **Simplicidade proporcional.** Cada componente abaixo existe porque resolve um risco ou uma necessidade concreta
   levantada no discovery. Itens opcionais estão marcados.

## 2. Visão geral

```
   Operador (CLI, Telegram, WhatsApp, Slack, ...)
        │  autenticação da plataforma + allowlist/pairing do Hermes          [TB1, TB2]
        ▼
 ┌──────────────────────── Hermes Agent (profile dedicado "homemanager") ───────────────────────┐
 │  LLM  ──►  ferramentas hm_* (plugin)      sem endpoint de aprovação no agente/gateway       │
 │            │                               │                                                  │
 │            │   hook pre_tool_call: nega terminal, navegador, CDP, execução de código,        │
 │            │   leitura do diretório do broker                                       [TB3]    │
 │            ▼                               ▼                                                  │
 │        cliente RPC do broker (sem regras de negócio, sem segredos)                            │
 └────────────┬──────────────────────────────────────────────────────────────────────────────────┘
              │ socket Unix local; identidade do processo verificada (SO_PEERCRED)              [TB4]
              ▼
 ┌──────────────────────── hhm-broker (usuário do SO dedicado) ─────────────────────────────────┐
 │  Policy Engine ─ Programming Engine ─ Approval Service ─ Audit Log ─ Lock Manager            │
 │  Operator Registry (identidades, fatores de aprovação, concessões por sistema)               │
 │  Vault Adapter (credenciais do operador)    Session Manager (sessões por operador/origem)     │
 │  Connector Port ──► adaptador Simulador | adaptador Web (navegador privado) | API oficial*   │
 │  Documentation Engine (opcional no mesmo processo ou como biblioteca)                         │
 └────────────┬──────────────────────────────────────────────────────────────────────────────────┘
              │ HTTPS válido, credenciais do operador                                           [TB5]
              ▼
     Home Manager: portal ADM e HomeWeb de cada sistema  ──►  módulos e equipamentos físicos     [TB6]

   * API oficial: só se o fabricante oferecer (ADR-0007).
   Superfícies adicionais do mesmo broker: servidor MCP (hhm-mcp) e CLI administrativa (hhm).
   Operador ─► CLI hhm approve (fora do Hermes) ─► fator independente validado no broker.
   UID, terminal, TTY/PTY não são provas de presença humana nem de autorização (ADR-0014).
```

## 3. Componentes

| Componente | Responsabilidade | Onde roda | ADR |
| --- | --- | --- | --- |
| Domain model | Schemas versionados: sistema, módulo, entrada, saída, dispositivo, ambiente, teclado, evento de tecla, ação, snapshot, topologia, matriz, plano, operação, aprovação, registro de auditoria | Biblioteca | 0005 |
| Connector Port | Interface única de leitura e escrita com a plataforma; erros estruturados; detecção de versão da interface | Broker | 0007 |
| Adaptador Simulador | Implementação em memória da plataforma, com fixtures sintéticas, injeção de falhas e "efeitos físicos" observáveis | Testes e demonstração | 0007 |
| Adaptador Web | Automação da interface web do fabricante num navegador **privado do broker** (perfil por operador), usando as funções da própria interface; nunca o CDP do agente | Broker | 0007 |
| Session Manager | Login, expiração por inatividade e absoluta, renovação, revogação, autorização de dispositivo do ADM | Broker | 0004 |
| Vault Adapter | Credenciais por operador e origem; fontes: store criptografado do broker, 1Password ou Bitwarden por CLI de serviço | Broker | 0004 |
| Operator Registry | Operadores, identidades de plataforma vinculadas, fator de aprovação (TOTP), concessões por sistema e nível, revogação | Broker | 0006 |
| Policy Engine | Decide cada pedido: operação do catálogo, classe de efeito, nível, sistema, operador, plano aprovado; nega o desconhecido | Broker | 0008 |
| Programming Engine | Topologia, matrizes, paralelos, conflitos, planejamento, validação, execução com precondição, releitura, diff fora do escopo, plano de reversão | Broker | 0005, 0010 |
| Approval Service | Gera o desafio, valida fator do operador, hash, validade, uso único; invalida quando o plano muda | Broker | 0005, 0006 |
| Lock Manager | Lease por sistema-alvo com fencing token; impede execuções concorrentes e duplicadas | Broker | 0010 |
| Audit Log | Registro append-only, encadeado por hash, sanitizado; exportação para relatório | Broker | 0011 |
| Documentation Engine | Modelo documental de fonte única; renderizadores HTML e PDF; Heditor opcional | Biblioteca | 0009 |
| Plugin Hermes | Ferramentas `hm_*` tipadas, comandos `/hm-*`, hook de guarda, skill embutida | Processo do Hermes | 0002, 0003 |
| Servidor MCP | Mesmas operações para outros agentes; política continua no broker | Processo separado | 0002 |
| CLI `hhm` | Administração (operadores, credenciais, concessões, auditoria) e uso local | Terminal do humano | 0002 |
| Profile de referência | Profile dedicado distribuível, com toolsets mínimos | Hermes | 0003 |

## 4. Interfaces

### 4.1 Connector Port (biblioteca, Python)

Assinaturas indicativas; o contrato definitivo nasce na SP01 com testes de contrato.

```
class ConnectorPort(Protocol):
    def identify(target: TargetRef) -> SystemIdentity           # código, login, versão da interface, origem
    def read(op: ReadOp, target: TargetRef, params) -> ReadResult  # inventários, eventos de tecla, relatório, logs
    def snapshot(target, scope: SnapshotScope) -> SystemSnapshot
    def write(op: WriteOp, target, payload, precondition: StateDigest) -> WriteResult
    def capabilities(target) -> CapabilitySet                    # o que este adaptador sabe fazer nesta versão
```

Toda operação pertence a um catálogo fechado (`READ`, `CONFIG_WRITE`, `REGISTRY_WRITE`; `ACTUATE` não existe no
catálogo do MVP). Uma função da plataforma que não esteja no catálogo não pode ser chamada pelo adaptador.

### 4.2 RPC do broker

JSON-RPC 2.0 sobre socket Unix, mensagens com schema versionado. Métodos principais:

| Método | Nível | Observação |
| --- | --- | --- |
| `session.whoami` | — | Operador resolvido, concessões, estado das credenciais |
| `systems.list`, `systems.describe` | L0 | Só sistemas concedidos ao operador |
| `inventory.read`, `snapshot.take`, `logs.read`, `report.read` | L1 | |
| `topology.import`, `matrix.build`, `plan.create`, `plan.validate`, `plan.show` | L1 | Planejamento não escreve |
| `approval.challenge`, `approval.submit` | — | Só pela CLI independente com fator humano validado no broker (ADR-0014); nunca via gateway |
| `plan.execute`, `plan.status`, `plan.resume` | L2 (ou L3) | Exige aprovação válida e lock |
| `revert.create`, depois `plan.execute` | L2 | Plano de reversão é um plano novo, com aprovação própria |
| `docs.build` | L1 | Gera documentos a partir de dados já coletados |
| `admin.*` | — | Só pela CLI administrativa, autenticada pelo usuário do SO |

Respostas de erro estruturadas: `code` estável (`POLICY_DENIED`, `APPROVAL_REQUIRED`, `APPROVAL_INVALID`,
`PLAN_CHANGED`, `PRECONDITION_FAILED`, `LOCKED`, `SESSION_EXPIRED`, `CREDENTIAL_INVALID`, `INTERFACE_CHANGED`,
`UNKNOWN_OPERATION`, ...), mensagem sanitizada e `retryable`.

### 4.3 Ferramentas do plugin

Uma ferramenta por intenção, schemas tipados, sem parâmetros livres de URL, JavaScript ou seletor:
`hm_whoami`, `hm_systems_list`, `hm_system_inventory`, `hm_snapshot`, `hm_topology_import`, `hm_plan_create`,
`hm_plan_show`, `hm_plan_execute`, `hm_plan_status`, `hm_revert_create`, `hm_docs_build`. Nenhuma ferramenta aceita
um código de aprovação: aprovar é ato humano fora do Hermes, por `hhm approve` com fator verificado pelo broker (ADR-0014).

## 5. Fluxos

### 5.1 Onboarding do operador

1. O administrador da instalação cria o operador na CLI (`hhm operator add`), vincula as identidades de plataforma
   (ex.: Telegram user id) e concede sistemas e níveis.
2. O operador cadastra as próprias credenciais na CLI do broker (prompt mascarado) ou aponta um item de 1Password ou
   Bitwarden. O Hermes e o modelo nunca recebem o valor.
3. O operador ativa o fator de aprovação (TOTP) pela CLI, em canal fora do chat.
4. Validação: o broker faz login de teste (somente leitura), resolve as origens e marca a credencial como validada.
   Se o ADM pedir autorização de dispositivo, o broker informa e espera a aprovação humana no e-mail.

### 5.2 Consulta (L0/L1)

Operador pede no chat → modelo chama `hm_system_inventory` → plugin repassa ao broker com a identidade da sessão →
Broker resolve alvo pela identidade completa do seu registro → Policy Engine verifica concessão pelo digest dessa
identidade e nível → adaptador lê → resultado normalizado e sanitizado volta ao modelo. `system_code` isolado não
garante unicidade; uma origem declarada pelo cliente não resolve o alvo (R08; resolução definitiva BL-203).

### 5.3 Programação (L2)

```
topologia/personalização ─► matrizes ─► plano (JSON canônico, sha256) ─► validação (policy + engine)
       ─► operador lê o resumo do plano e o hash ─► hhm approve <plan_hash> + fator humano  (fora do Hermes e do chat)
       ─► broker registra aprovação (operador, sistema, operações, hash, validade, nonce)
       ─► modelo ou operador chama hm_plan_execute
       ─► lock do sistema ─► snapshot + backup opcional ─► para cada operação:
              ler estado ─► igual ao pretendido? JÁ_CONFORME
                         ─► igual ao anterior esperado? gravar ─► reler alvo e evento complementar ─► OK | FALHA
                         ─► diferente? ISOLADA (não grava) e interrompe o lote
       ─► snapshot final ─► diff fora do escopo ─► evidências ─► plano de reversão gerado (não aprovado)
       ─► libera lock ─► auditoria
```

Qualquer mudança no plano após a aprovação muda o hash e invalida a aprovação. A execução é retomável: operações
já `OK` ou `JA_CONFORME` no ledger não são regravadas.

### 5.4 Reversão

O plano de reversão é gerado automaticamente a partir do snapshot anterior e do estado pós-execução, com precondição
igual ao estado gravado. É um plano novo, com hash e aprovação próprios. A restauração integral de backup não é
usada como reversão.

### 5.5 Documentação

O Documentation Engine monta o modelo documental com dados do broker (inventário, matrizes, plano, resultados,
snapshots, pendências) e renderiza relatório, caderno de comissionamento e manual. Programação digital verificada e
comissionamento físico aparecem sempre separados.

## 6. Limites de confiança

| ID | Fronteira | Do lado não confiável | Controle principal |
| --- | --- | --- | --- |
| TB1 | Operador ↔ plataforma de mensagens | Contas, mensagens encaminhadas, nomes de exibição | Identidade = user id da plataforma; nunca texto da mensagem |
| TB2 | Plataforma ↔ gateway Hermes | Qualquer remetente | Allowlist ou pairing do Hermes; allowlist própria do broker por operador |
| TB3 | Modelo ↔ ferramentas | O modelo e todo conteúdo que ele leu (documentos, páginas, anexos) | Ferramentas tipadas; guarda `pre_tool_call`; política e aprovação no broker |
| TB4 | Processo do Hermes ↔ broker | O processo do Hermes inteiro (inclusive plugins e terminal, se existirem) | Usuário do SO separado; socket com verificação de credenciais do processo; o broker revalida tudo |
| TB5 | Broker ↔ Home Manager | Rede e respostas da plataforma | HTTPS com certificado válido; parsing defensivo; detecção de mudança de interface |
| TB6 | Home Manager ↔ equipamentos | — | Catálogo sem operações `ACTUATE`; separação entre configurar e acionar |
| TB7 | Conteúdo de entrada ↔ engine | Topologias, plantas, planilhas, PDFs, mensagens | Tratado como dado; parsers determinísticos; confirmação humana antes de virar plano |

## 7. Modos de implantação

| Modo | Uso | Isolamento | Níveis permitidos |
| --- | --- | --- | --- |
| `dev` | Desenvolvimento e demonstração com simulador | Broker no mesmo usuário | Todos, só no simulador |
| `single-user` | Avaliação por um técnico na própria máquina | Broker no mesmo usuário | L0 e L1 em sistemas reais; escrita real recusada |
| `isolated` | Produção | Broker com usuário do SO dedicado, diretório 0700, socket com allowlist de UIDs | L0 a L3 conforme concessão; L4 nunca |

O broker detecta o modo pelas credenciais do processo cliente e pelo dono dos próprios arquivos; não é uma opção que
o agente possa alterar.

## 8. Estrutura de código proposta (SP01)

```
pyproject.toml
src/hermes_homemanager/
    domain/          schemas e canonicalização
    policy/          níveis, catálogo, decisões
    engine/          topologia, matrizes, planner, executor, verificação, reversão
    connector/       port, simulator/, web/
    broker/          servidor RPC, operadores, aprovação, locks, auditoria, credenciais, sessões
    docs_engine/     modelo documental e renderizadores
    surfaces/
        hermes_plugin/   plugin.yaml, register(), ferramentas, comandos, guarda, skill/
        mcp/             servidor MCP
        cli/             hhm
tests/               unit, contract, security, integration (simulador), e2e
fixtures/synthetic/  sistemas, topologias e personalizações fictícias
profile/             distribuição de referência do profile dedicado
```

## 9. Skill Home Manager (embutida no plugin)

A skill orienta o modelo; não contém regras de segurança, rotas, seletores ou credenciais. Carregamento progressivo:

| Arquivo | Conteúdo | Quando carregar |
| --- | --- | --- |
| `SKILL.md` | Quando usar; ferramentas `hm_*`; fluxo padrão (identificar → ler → planejar → pedir aprovação → executar → verificar → documentar); o que o produto nunca faz | Sempre que o pedido envolver Home Manager |
| `references/autenticacao.md` | Estados de credencial e sessão; o que dizer ao operador quando falta cadastro ou há autorização de dispositivo | Erros `CREDENTIAL_*`, `SESSION_*` |
| `references/consultas.md` | Inventários, snapshots, leitura de pedidos e personalizações | Consultas L0/L1 |
| `references/engenharia.md` | Topologia, paralelos, conflitos, defaults, configurações temporárias, decisões | Planejamento |
| `references/programacao.md` | Planos, lotes, piloto, resumo para aprovação, retomada, reversão | Execução |
| `references/administracao.md` | Cadastros L3 (pós-MVP) | Pedidos de cadastro |
| `references/diagnostico.md` | Comunicação de módulos, logs, relatório do sistema | Manutenção |
| `references/documentacao.md` | Documentos disponíveis, estados, linguagem para cliente | Relatórios |
| `references/seguranca.md` | Por que não aciona, não testa e não aprova; como tratar pedidos fora do escopo | Pedidos de risco |

## 10. Avaliação das superfícies: plugin, MCP, CLI

| Superfície | Benefício real | Custo | Decisão |
| --- | --- | --- | --- |
| Plugin Hermes | Ferramentas tipadas, comandos slash fora do LLM (aprovação), hook `block` válido sob YOLO, skill embutida, instalação com pin e capacidades declaradas | Acoplado ao Hermes; API interna evolui | **MVP** |
| Servidor MCP | Reuso por outros agentes; separação de processo natural; filtros `include/exclude` e `trust` no cliente | Sem canal de aprovação fora do LLM; precisa do broker para segurança | **Pós-MVP (SP06)** |
| CLI `hhm` | Administração fora do chat (operadores, credenciais, TOTP, concessões, auditoria); uso local por técnicos; scripts | Mais uma interface a documentar | **MVP** (administração obrigatória) |
| Ferramentas nativas no core do Hermes | — | A política do Hermes é manter integrações de terceiros fora do core | Rejeitado |
| Schemas tipados | Validação antes do broker; erros estruturados | — | Obrigatório em todas as superfícies (JSON Schema gerado dos modelos de domínio) |
| Separação leitura/escrita | Permite expor só leitura a um cliente (ex.: MCP de terceiros) | — | Ferramentas e métodos RPC separados por classe de efeito |

## 11. Profile dedicado `homemanager` (referência distribuível)

Nenhum profile ativo é criado ou alterado na SP00. A distribuição de referência é entregue na SP06.

| Aspecto | Definição |
| --- | --- |
| Identidade | `SOUL.md`: assistente de engenharia Home Manager; responde em linguagem técnica; nunca afirma teste físico; nunca aprova; explica limites |
| Responsabilidades | Consultas, auditoria, engenharia, planos, execução de planos aprovados, documentação |
| Skills | Apenas a skill embutida do plugin (`homemanager:homemanager`) e skills de documentação opcionais; sem skills de outros domínios |
| Ferramentas permitidas | Ferramentas `hm_*`; `clarify`; leitura de anexos recebidos (se necessário, limitada); `memory` somente para preferências do operador |
| Ferramentas proibidas | `terminal`, `process`, `code_execution`, `browser` (inclusive vault e CDP), `computer_use`, `delegation`, `cronjob`, `send_message` para terceiros, `skill_manage`, `file` de escrita, MCPs alheios. Bloqueadas por configuração de toolsets **e** pela guarda `pre_tool_call` |
| Vault | Nenhum item da Home Manager no vault do profile; credenciais ficam no broker |
| Permissões | Herdadas do broker por operador; o profile não concede nada |
| Gateways | CLI + gateways habilitados pelo dono; allowlist explícita recomendada; `group_sessions_per_user: true` |
| Memória | Sem dados de clientes; instruções no SOUL e na skill; o broker devolve o mínimo |
| Isolamento de sessões | Sessão por usuário; o broker revalida identidade a cada chamada |
| Política de autorização | Somente leitura até o broker responder o contrário; aprovações só por `hhm approve` (ADR-0014) |
| Detecção de profile inseguro | O plugin verifica, ao carregar e por chamada, se toolsets proibidos estão ativos; se estiverem, o broker é avisado e recusa escrita real (BL-503) |

## 12. Por que não algo mais simples

| Alternativa | Por que não basta |
| --- | --- |
| Só uma skill melhorada | Segurança textual; o modelo com navegador e terminal pode ignorar tudo (ver modelo de ameaça) |
| Só ferramentas de plugin no processo do Hermes | Plugins rodam com privilégio do agente; em profile com terminal o modelo lê credenciais e chama a plataforma direto. Aceitável apenas nos modos `dev` e `single-user` sem escrita real |
| Só servidor MCP | Não resolve aprovação fora do LLM nem a guarda dos outros toolsets; o Hermes ignora a aprovação de MCP `untrusted` em YOLO |
| Reusar o navegador persistente do agente | O modelo controla o CDP e executa JavaScript na página autenticada; não há separação após o login |
