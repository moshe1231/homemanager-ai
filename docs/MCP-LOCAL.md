# HomeManager AI: fachada local de consulta por stdio (opcional)

A CLI continua sendo o produto; MCP é um transporte opcional para clientes que não podem usar um shell com segurança (ADR-0015). `scripts/homemanager_mcp.py` é um servidor MCP stdio sem dependências externas. Ele não importa o motor nem calcula o resultado. Cada consulta invoca a CLI selecionada pelo operador com argv fixo, ambiente mínimo e `shell=False`. A saída UTF‑8 da CLI, inclusive a quebra final, vai para `content[0].text`; seu status vai para `_meta["homemanager-ai/exitCode"]` e `isError`. A leitura da skill é identificada como leitura de arquivo, não execução da CLI. Se a dependência falhar, não existe resposta substituta.

## Configuração do integrador

Prepare uma instalação sintética confiável da prévia. **Dentro do executor de ferramentas isolado**, configure o cliente MCP para iniciar um processo (não um comando de shell) com estes campos; substitua os caminhos pelo layout real **naquele executor**:

```json
{
  "command": "/usr/bin/python3",
  "args": ["-IB", "/opt/adapters/homemanager_mcp.py",
           "--cli", "/lab/preview/current/bin/homemanager-ai",
           "--skill", "/lab/preview/current/skills/homemanager-ai/SKILL.md"]
}
```

Os caminhos vêm da configuração administrativa, nunca dos argumentos de uma ferramenta. Use instalação e adaptador montados para leitura, usuário sem privilégios, sem egress, perfis de agente, segredos, volumes de produção nem sockets de controle. A fachada por si só **não é um sandbox**. Não a configure no perfil autenticado do mantenedor como substituto desse isolamento. O cliente/controlador usa seu próprio login oficial separado. Não existe listener HTTP, servidor MCP remoto ou acesso residencial. O instalador atual não distribui nem registra esta fachada: o integrador deve fornecer o script e o cliente de transporte. Nenhuma mudança de instalador ou dependência é necessária para continuar usando apenas a CLI.

## Contrato

- `initialize` / `notifications/initialized`, `tools/list`, `tools/call` e `ping` via JSON-RPC 2.0, um objeto por linha. Apenas ferramentas; sem recursos genéricos, prompts, execução de comandos ou leitura por caminho.
- `skill` e `help` não recebem parâmetros. `doctor`, `inventory`, `analyze`, `plan`, `validate`, `hash`, `diff`, `report`, `export`: único projeto `system-a` (implícito ou explícito). Os retornos de domínio vêm da mesma CLI instalada.
- Para uma intenção própria, os verbos a partir de `analyze` aceitam `bindings`: 1–64 objetos com `keypad_id`, `button` (1–64), `event` (`click`/`hold`) e `actions` (até 32 objetos com `device_id`, `environment_id`, `action_code`). IDs limitados a 64 caracteres alfanuméricos, `_` e `-`. A identidade completa vem de `inventory` da CLI; não é fornecida pelo modelo. Os limites efetivos do núcleo continuam valendo. Sem bindings, usa-se a intenção de demonstração da CLI.
- `validate({"replay":true})` executa `export` e entrega os **bytes exatos** a `validate --plan -` pela entrada padrão, sem arquivo intermediário. Um erro de exportação interrompe a cadeia. Sem `replay`, `validate` verifica uma prévia nova. Hash não é aprovação.
- Campos extras, chaves duplicadas, tipos/valores inválidos e ferramentas desconhecidas são recusados antes de qualquer subprocesso. Limite de 256 KiB por linha de entrada; frame grande encerra a conexão. O CLI recebe no máximo 20 s por invocação. Logs em stderr registram argv da CLI, PID, exit e hashes/quantidade de bytes, não o conteúdo da intenção nem o ambiente.

## O que foi exercitado no Codex

No laboratório Linux CP23, a configuração MCP remota testada não registrou a fachada (`unknown MCP server`). O caminho isolado alternativo usa **o app-server oficial do Codex com `dynamicTools`**: o cliente integrador anuncia o catálogo real de `tools/list` e encaminha cada `item/tool/call` a `tools/call` do processo MCP. Devolve o texto efetivamente recebido; não fornece gabarito ou prompts adicionais. O processo MCP não recebe a credencial nem o checkout. O shell do modelo não é usado. Isso não é execução direta de `homemanager-ai` no shell do Codex nem suporte plug-and-play da TUI. As interfaces de app-server são dependentes de versão.

Consulte os rastros e o veredito em `.ci-artifacts/entrega-integrador/codex/`. Distinga três coisas: consulta escolhida pelo modelo (`dynamicToolCall` e callback com o mesmo ID); subprocesso **da CLI** (argv, PID, stdout e exit); controle do verificador sem inferência (nunca contado como ação do modelo). A checagem de integridade não é uma assinatura do provedor.
