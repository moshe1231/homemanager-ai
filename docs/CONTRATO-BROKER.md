# BL-201 — contrato interno de leitura do simulador

**Implementado:** `hermes_homemanager.broker_contract.dispatch(raw, reader)` recebe bytes e devolve bytes no mesmo processo. A única intenção é `inventory.read`, já catalogada como `READ`/L1. O chamador de teste fornece o simulador em memória pela projeção `identify`/`inventory` de `ConnectorPort`. O despacho não constrói outro inventário, não interpreta planos e não é uma decisão de autorização.

**Não implantado:** servidor, socket, CLI, MCP, autenticação, registro de alvos, credenciais e execução. O módulo não faz parte do manifesto do instalador da V0. Não conectar um adaptador real a essa função: a identidade da fixture é uma verificação de consistência, não isolamento de processo. BL-201 permanece aberto; BL-202 e os gates das [ADRs 0014](adr/0014-aprovacao-fora-do-chat.md) e [0015](adr/0015-nucleo-compartilhado-local-first.md) não foram satisfeitos por este contrato.

## Uma requisição, uma resposta

```json
{"jsonrpc":"2.0","id":7,"method":"inventory.read","params":{"schema_version":1,"project":"system-a"}}
```

O perfil é um subconjunto de JSON-RPC 2.0: um objeto UTF-8 sem BOM, até **4096 bytes**, campos exatos. Não há notificações nem lotes. `id` é inteiro entre 0 e 2⁵³−1; não se aceitam strings, booleanos ou `null`. `schema_version` é o inteiro `1`, obrigatório. O único seletor é o nome de fixture `system-a`: não se aceita código de sistema, origem, identidade ou concessão fornecida pelo cliente. Chaves duplicadas (mesmo escapadas) são recusadas durante o parsing de cada objeto, antes que um valor substitua outro. Aplica-se ao documento inteiro o subconjunto canônico do núcleo (Unicode válido, inteiros seguros, profundidade limitada), sem exigir ordem de chaves nem bytes canônicos na entrada.

No sucesso, `id` é preservado e `result` contém `schema_version: 1` e `inventory`, a representação JSON do `SystemInventory` existente. A identidade completa de `identify` deve ser a esperada **antes** da leitura; `inventory.system` é conferida **antes** de liberar o resultado. Nenhum dado de autenticação é necessário. Não há rota genérica para os demais métodos da porta ou entradas do catálogo.

No erro há apenas `jsonrpc`, `id` e `error: {code, message, data: {code, retryable}}`. O código numérico identifica a categoria RPC; `data.code` é o código estável do domínio/contrato. A mensagem é fixa por categoria, sem eco da entrada ou de exceções. `id` é `null` se o envelope não foi validado.

| `error.code` | Significado | `error.data.code` |
| --- | --- | --- |
| −32700 | JSON malformado, constante não JSON ou codificação inválida | `INVALID_REQUEST` |
| −32600 | Fora dos limites, ambíguo ou envelope inválido | `INVALID_REQUEST` |
| −32601 | Método não implementado neste perfil | `UNKNOWN_OPERATION` |
| −32602 | Parâmetros inválidos, inclusive versão desconhecida | `INVALID_REQUEST` |
| −32000 | Falha da leitura ou divergência de alvo | Código de `HhmError` ou `TARGET_MISMATCH` |
| −32603 | Falha inesperada ou metadados de erro inválidos | `INTERNAL_ERROR` |

Só o erro tipado da porta pode indicar `retryable: true`; o contrato não faz novas tentativas. Uma requisição recusada por sintaxe, envelope, método ou parâmetros não chega à porta.

## Verificação local

Com as dependências de desenvolvimento do projeto: `PYTHONPATH=src python -m pytest -q tests/test_broker_contract.py`. A suíte envia bytes ao despacho real, compara a resposta com o inventário de uma fixture não padrão, injeta falhas no simulador e verifica as recusas antes da primeira chamada à porta. Também verifica ausência de escrita e efeitos físicos, e que o método não virou comando nem arquivo instalado pelo manifesto da prévia.
