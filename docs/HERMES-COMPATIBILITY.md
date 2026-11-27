# HERMES-COMPATIBILITY — Mecanismos do Hermes Agent e como o produto os usa

> SP01 encerrada/Gate B aprovado; SP02 não autorizada. Apenas núcleo/simulador/CI/harness implementados.
> Broker, sistemas reais, executor e superfícies de produto continuam planejados. LEGAL-01/LAB-01/BL-112 abertas.

## 1. Versão de referência e fontes

| Item | Valor |
| --- | --- |
| Hermes Agent | 0.21.5 (`hermes --version`: `v0.21.5+4775.g3ebbaf5`, 2026-09-24), instalação por git |
| Revisão | `rc.30-v0.21.5-97-g3ebbaf524`, commit `3ebbaf524344f93943169e63854cb952541563f9` |
| Python do Hermes | 3.14; `pyproject.toml` exige `>=3.11,<3.15` |
| Licença do Hermes | MIT |
| Documentação local | `website/docs/` do checkout instalado |
| Documentação pública | https://hermes-agent.nousresearch.com/docs (índice `llms.txt`, consultado em 2026-11-25) |

Consultados no checkout: `website/docs/user-guide/{features/skills,features/plugins,features/hooks,features/mcp,features/credential-vault,security,profiles,profile-distributions,multi-profile-gateways,egress}.md`,
`website/docs/developer-guide/{creating-skills,plugins/index,middleware,secret-source-plugin,observer-hooks,gateway-session-lifecycle,multiplexing-gateway}.md`,
`website/docs/reference/{mcp-config-reference,toolsets-reference}.md`, e código em `agent/vault_store.py`,
`agent/vault_backends/base.py`, `tools/browser_vault_tool.py`, `tools/approval.py`, `tools/mcp_tool_handlers.py`,
`model_tools.py`, `hermes_cli/plugins.py`, `gateway/session_context.py`, `gateway/run_inbound.py`, `gateway/run_busy.py`.
Consultados só no site público (não presentes no checkout desta versão): `developer-guide/plugins/public-api`,
`developer-guide/browser-vault-plugin`, seção "Plugin code inside the gateway" de `user-guide/features/plugins`.

> **Regra:** recurso descrito apenas no site público é **DOCUMENTAÇÃO MAIS NOVA**, não recurso da versão instalada.
> Exemplos encontrados nesta SP00: `ctx.register_login_backend`, `plugins.isolation: host`, `ctx.session_surface()`,
> `hermes_cli.plugin_session` e `hermes_cli/data/plugin_api.json` **não existem** no checkout 0.21.5 instalado.

Legenda: **NATIVO** (existe e foi verificado no código ou na doc local), **NATIVO-NOVO** (documentado só no site
público; não presente na versão instalada), **A
DESENVOLVER** (este projeto).

## 2. Matriz de mecanismos

| Mecanismo | Situação | O que existe | Uso no produto |
| --- | --- | --- | --- |
| Agent Skills (`SKILL.md`) | NATIVO | Frontmatter, carregamento progressivo (`references/`, `scripts/`, `templates/`), `required_environment_variables`, skills em plugin (`ctx.register_skill`, namespace `plugin:skill`), diretórios externos, skills de projeto com confiança explícita | Skill embutida no plugin, só com workflows; nenhuma regra de segurança depende dela (ADR-0002) |
| Instalação de skills | NATIVO | `hermes skills install` (hub, GitHub, URL), varredura de segurança na instalação, `skills.write_approval` | Não é o canal principal: a skill viaja dentro do plugin |
| Plugins | NATIVO | `plugin.yaml` + `register(ctx)`; `ctx.register_tool`, `register_hook`, `register_command` (slash em CLI e gateway), `register_cli_command`, `register_skill`, `register_middleware`, `register_approval_transport`, `call_mcp` (allowlist por servidor), `get_config`/`set_config`, `state`; desabilitados por padrão (`plugins.enabled`); instalação por git com pin de commit; capacidades declaradas com consentimento | **Canal principal de distribuição e de ferramentas** (ADR-0002) |
| Plugins — limite de confiança | NATIVO | A doc afirma: plugins rodam em processo, com privilégios do agente; capacidades são consentimento e auditoria, **não sandbox** | O conector **não** pode confiar só em rodar dentro do processo do Hermes para proteger segredos (ADR-0004) |
| Portable Agent Plugins v1 | NATIVO | `plugin.json`, `skills/`, `mcp.json`; instalado desabilitado | Alternativa futura de empacotamento para outros agentes |
| Ferramentas estruturadas | NATIVO | Schema JSON por ferramenta, toolsets, `check_fn`, handlers `(args, **kwargs) -> str` | Ferramentas `hm_*` com schemas tipados e erros estruturados |
| Hook `pre_tool_call` | NATIVO | Retorna `block`, `approve` (escala para o portão humano) ou `modify`; falha fechado em timeout ou exceção; `block` vence `approve` | Guarda do profile dedicado: bloqueia terminal, navegador, CDP, execução de código e leitura do store do conector (ADR-0003) |
| Portão de aprovação humana | NATIVO (verificado) | `request_tool_approval` e aprovação de comandos perigosos; **ignorados sob YOLO e `approvals.mode: off`**; bloqueios hardline não | Não serve para aprovar planos: aprovação de plano é própria e não depende do modo de aprovação do Hermes (ADR-0005, ADR-0006) |
| Middleware | NATIVO | Requisição e execução de LLM e ferramentas | Não usado no MVP |
| Comandos slash de plugin | NATIVO | Executados pelo gateway antes do loop do agente, sem LLM, com o contexto de sessão vinculado, **somente com a sessão ociosa**; com o agente ocupado, comandos que não estão no registro nativo seguem o `busy_input_mode` (interrupt, queue ou steer) e o texto chega ao modelo (`gateway/run_inbound.py`, verificado no complemento do Gate A) | Somente comandos sem segredos; alternativa de aprovação por hook rejeitada (ADR-0014 aceita) |
| Hook `pre_gateway_dispatch` | NATIVO | **Medido em BL-106:** chamado só para mensagens que entram pelo caminho de sessão ociosa; com o agente ocupado (interrupt/queue/steer) não é chamado; exceção no callback não descarta a mensagem; roda antes da autorização | Não usado para aprovação (ADR-0014) |
| Identidade da sessão | NATIVO | `gateway.session_context.get_session_env("HERMES_SESSION_PLATFORM" / "HERMES_SESSION_USER_ID" / "HERMES_SESSION_CHAT_TYPE" / ...)`, ContextVars por tarefa | Identidade do operador = plataforma + user_id autenticados pelo gateway (ADR-0006). Verificar estabilidade da API na SP01 (BL-104) |
| Autorização no gateway | NATIVO | Allowlists por plataforma, global, pairing por código com TTL e bloqueio, `unauthorized_dm_behavior`, sessões por usuário em grupos (`group_sessions_per_user`) | Primeira barreira; o produto acrescenta allowlist própria por sistema (GATEWAYS.md) |
| MCP (cliente) | NATIVO | stdio e HTTP; filtro `tools.include/exclude`; `trust: untrusted` exige aprovação para ferramentas sem `readOnlyHint` (ignorada sob YOLO); ambiente filtrado para o subprocesso | Servidor MCP próprio na SP06, com política dentro do servidor; `trust: untrusted` só como camada adicional |
| MCP (servidor Hermes) | NATIVO | `hermes mcp serve` expõe conversas | Não usado |
| Vault | NATIVO | Itens locais criptografados por profile (Fernet, 0600); preenchimento só na origem exata; prompt mascarado; 2FA; 1Password/Bitwarden com múltiplas origens; modelo vê só metadados | Onboarding e armazenamento da senha do operador. **Limitação:** preenche páginas no navegador do agente; não entrega o segredo a um conector (ADR-0004) |
| Vault — backends de plugin | NATIVO-NOVO | `ctx.register_login_backend` só para plugins verificados do catálogo | Não utilizável nesta versão nem por plugin comunitário |
| Secret sources | NATIVO | Plugins que injetam variáveis de ambiente do processo a partir de gerenciadores | Não adequado: segredo do operador viraria variável do processo do agente |
| Profiles | NATIVO | Estado isolado (config, `.env`, skills, memória, sessões, cron); **não é sandbox** (doc explícita); `terminal.cwd` | Profile dedicado `homemanager` (ADR-0003), sempre com guardas adicionais |
| Distribuição de profile | NATIVO | `distribution.yaml`, `hermes profile install <git>`, arquivos do autor versus do usuário | Distribuir o profile dedicado de referência (SP06) |
| Gateway multiplexado | NATIVO | Um processo para vários profiles com escopo de segredos por contexto | O conector deve funcionar nesse modo sem misturar estado entre profiles (BL-507) |
| Hooks de gateway (`~/.hermes/hooks/`) | NATIVO | Confiáveis por posicionamento | Não usados |
| Redação de segredos | NATIVO | Saída de ferramentas e logs; senhas preenchidas registradas no redator | Camada adicional; o produto sanitiza o que retorna (SECURITY.md) |
| Egress (iron-proxy, isolamento de rede Docker) | NATIVO | Só para o backend de terminal Docker | Recomendação de implantação para isolar terminal, se habilitado (opcional) |
| Proteção de escrita de arquivos | NATIVO | Denylist de caminhos sensíveis; `HERMES_WRITE_SAFE_ROOT`; **o terminal contorna** (doc explícita) | Insuficiente sozinha; o profile dedicado desabilita terminal |
| Modo YOLO | NATIVO | Ignora aprovações de comandos, de plugins (`approve`) e de MCP `untrusted`; não ignora hardline, regras de negação nem **`block` de `pre_tool_call`** | Toda política do produto usa negação determinística, nunca o portão de aprovação do Hermes (ADR-0003, ADR-0005) |
| Compatibilidade entre versões | NATIVO | Contrato de plugin aditivo, sem número de API; hooks com `**kwargs` | Declarar faixa testada de versões; testes de contrato contra o Hermes instalado em CI (BL-105) |
| Auditoria | NATIVO (parcial) | Logs do gateway, `state.db`, hooks observadores | Auditoria própria, append-only, encadeada por hash e sanitizada (ADR-0011) |

## 3. Implantação planejada

Plugin com pin, profile de referência e broker isolado são entregas futuras. Não dependem de
skill, navegador ou serviço corporativo existente. Instalação não substitui profiles ativos.
Aprovação não passa pelo plugin/gateway; somente CLI independente com fator validado no broker.
O harness sintético permite reproduzir os contratos sem montar estado operacional do agente.

## 4. Riscos de compatibilidade

| Risco | Mitigação |
| --- | --- |
| APIs de plugin internas mudam | Usar só o que a doc local declara; testes de contrato com o Hermes real em CI; faixa de versões declarada |
| `get_session_env` não está na lista pública documentada desta versão | Encapsular a leitura de identidade num único módulo; teste de contrato; fallback que nega escrita quando a identidade não é resolvida |
| Recursos novos (isolamento de plugin em host, backends de vault) mudam a arquitetura recomendada | Reavaliar a ADR-0004 quando a versão mínima suportada os incluir |
| Usuário roda o plugin num profile com terminal e navegador habilitados | O plugin detecta e recusa operações de escrita fora de um profile endurecido (BL-503) |
