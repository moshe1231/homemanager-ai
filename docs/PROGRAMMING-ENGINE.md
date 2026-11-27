# PROGRAMMING-ENGINE — Engenharia e programação de HomePads e pulsadores

> SP01 encerrada/Gate B aprovado; SP02 não autorizada. Apenas núcleo/simulador/CI/harness implementados.
> Broker, sistemas reais, executor e superfícies de produto continuam planejados. LEGAL-01/LAB-01/BL-112 abertas.

Componente do broker que transforma topologia e personalização em um plano verificável, executa somente o que foi
aprovado e prova o resultado. Contrato abstrato planejado; não descreve uma interface real autorizada.

## 1. Escopo

- **MVP:** ações de clique e segura de entradas de módulos (`CONFIG_WRITE`, L2) e a reversão dessas ações.
- **Depois do MVP:** cadastros planejados (ambientes, funções de saída para cortinas, edição de
  dispositivos, dispositivos IR) como `REGISTRY_WRITE` (L3), cada um com operação própria no catálogo.
- **Fora de escopo:** qualquer acionamento, cena executada, teste ou envio de IR.

## 2. Modelo de dados

Schemas versionados (`schema_version`), identificadores estáveis, JSON canônico (ADR-0005).

| Entidade | Campos principais | Contrato sintético |
| --- | --- | --- |
| `SystemIdentity` | `system_code`, `login`, `origin`, `interface_version`, `integrator_account` | O alvo é identificado por todos os campos; nome amigável não basta |
| `Module` | `module_id`, `family` (ex.: relés 12 saídas, 8 saídas, IR), `address`, `inputs[]`, `outputs[]` | Nomes podem se repetir com endereços diferentes |
| `Input` | `module_id`, `index`, `input_type`, `virtual_keypad_device` | Tipos genéricos do contrato; sem regra implícita de cadastro real |
| `Output` | `module_id`, `index`, `function` | Capacidade abstrata definida pelo adaptador autorizado |
| `Device` | `device_id`, `name`, `type`, `environment_id`, `allowed_actions[]`, `path` | Tipos e ações sintéticos não definem codificação do fabricante |
| `Environment` | `environment_id`, `name` | Agrupador abstrato; sem inferir semântica de portal real |
| `KeyEvent` | `module_id`, `input_index`, `event` (`click`/`hold`) | 2 eventos por entrada |
| `ActionList` | lista ordenada de `{device_id, action_code, environment_id}` | A gravação substitui a lista inteira; lista vazia remove |
| `SystemSnapshot` | `system`, `taken_at`, `scope`, `key_events{KeyEvent → ActionList}`, `digest` | Snapshot completo de todas as posições, não só das alvo |
| `PhysicalKeypad` | `keypad_id` (rótulo de campo), `model` (teclas e ordem física), `location`, `environment`, `buttons[]` | Ordem das teclas depende do modelo |
| `Customization` | `keypad_id`, `button` → `icon_code`/texto, origem (pedido) | Ícones indicam a função esperada |
| `TopologyLink` | `keypad_id`, `button` → `module_id`, `input_index`, fonte, confiança | Topologias digitadas têm erros |
| `ParallelGroup` | `group_id`, `keypads[]`, base da decisão | Teclados em paralelo compartilham entradas |
| `EngineeringDecision` | `id`, `text`, `author_role`, `date`, `scope` | Decisões do responsável técnico viram dados, não texto solto |
| `PhysicalMatrixRow` | teclado × botão × entrada × função pretendida × estado | |
| `LogicalMatrixRow` | entrada × evento × atual × pretendido × operação × lote × justificativa × dependências | |
| `Operation` | `op_id`, `kind` (CREATE, REPLACE, REMOVE), `key_event`, `expected_before`, `intended`, `lot`, `effect_class` | `MAINTAIN`, `PRESERVE`, `WAIT` não geram escrita |
| `ProgrammingPlan` | `plan_id`, `target`, `level`, `reference_snapshot_digest`, `operations[]`, `exclusions[]`, `lots[]`, `pilot_op_id`, `requested_validity` | Hash canônico (ADR-0005) |
| `ExecutionLedger` | por operação: `status`, `read_before`, `written_at`, `read_after`, `other_event_before/after`, `fencing_token` | Retomada |
| `RevertPlan` | `ProgrammingPlan` derivado do snapshot anterior | Plano novo, nova aprovação |

### 2.1 Status de entrada (contrato genérico)

| Status | Significado | Gera escrita? |
| --- | --- | --- |
| `READY` | Função definida por topologia e personalização | Sim |
| `ENGINEERING_DECISION` | Função definida por decisão registrada do responsável | Sim |
| `REGISTRY_DEPENDENCY` | Depende de cadastro ausente (ex.: dispositivo não criado); não bloqueia as demais | Não, até o cadastro |
| `FIELD_PENDING` | Conflito ou dúvida física; isolada | Não |
| `NOT_SUPPORTED` | Função pretendida não existe na plataforma | Não |
| `TEMPORARY` | Configuração de obra a preservar | Não |

## 3. Pipeline

| # | Etapa | Entrada | Saída | Regras |
| --- | --- | --- | --- | --- |
| 1 | Identificar o sistema | Pedido do operador | `SystemIdentity` confirmada | Correspondência exata de código, login e origem com um sistema concedido; ambiguidade = parar |
| 2 | Consultar estado | Sistema | Inventário + `SystemSnapshot` | Somente leitura; completo; digest |
| 3 | Normalizar topologia | Documentos do operador | `TopologyLink[]` com fonte e confiança | Parsers determinísticos; números repetidos e saltos viram divergência, não correção silenciosa |
| 4 | Interpretar personalização | Pedido do fabricante ou cadastro manual | `Customization[]` | Ordem física por modelo |
| 5 | Ambientes e dispositivos | Inventário | Mapa ambiente → dispositivos por tipo | Sem inventar dispositivo |
| 6 | Matrizes | 3, 4, 5 | Matriz física e lógica | Unidades contadas separadamente: teclados, botões, entradas, eventos, pares dispositivo-ação, operações |
| 7 | Paralelos | Matriz física | `ParallelGroup[]` | Mesma entrada em vários teclados = paralelo **ou** erro; exige decisão ou confirmação |
| 8 | Conflitos | Matrizes | Lista de conflitos | Entrada compartilhada com funções incompatíveis = `FIELD_PENDING` |
| 9 | Plano | Matrizes, decisões, regras | `ProgrammingPlan` | Uma escrita por evento por entrada; lotes por domínio; piloto definido |
| 10 | Validar | Plano | Lista de erros/avisos | Policy Engine + validações do engine (seção 4) |
| 11 | Aprovação | Plano válido | Aprovação vinculada ao hash | ADR-0005, ADR-0006 |
| 12 | Snapshot e backup | Sistema | Snapshot de referência + backup opcional | Snapshot precisa ter o mesmo digest de referência do plano; senão, replanejar |
| 13 | Executar | Plano aprovado | Ledger | Seção 5 |
| 14 | Confirmar persistência | Ledger | Releituras | Alvo e evento complementar |
| 15 | Fora do escopo | Snapshots antes/depois | Diff | Qualquer diferença fora do plano = incidente |
| 16 | Reversão | Snapshot anterior + ledger | `RevertPlan` | Gerado, não aprovado |
| 17 | Evidências | Tudo | Pacote de evidências + auditoria | Fonte do Documentation Engine |

## 4. Regras de validação do plano

- Toda entrada e todo dispositivo citado existe no inventário do snapshot de referência.
- Ação compatível com o tipo do dispositivo (`allowed_actions`).
- Uma única operação por `KeyEvent`; nenhuma entrada em dois lotes no mesmo evento.
- `expected_before` igual ao snapshot de referência.
- Ações cruzando ambientes geram aviso explícito no resumo (ex.: tecla de um quarto desligando outro ambiente).
- Desligar contextualizado ("Power") não inclui persianas nem outros ambientes, salvo decisão registrada.
- Defaults declarados pelo adaptador ou fixture são **estado inicial**, não decisão de projeto:
  substituir só por operação explícita; remoção em massa proibida sem decisão registrada.
- Configurações `TEMPORARY` não são tocadas.
- Pendências localizadas não bloqueiam operações independentes; dependências entre operações são declaradas.
- Contagens declaradas no plano conferem com as operações (falha explícita, não aviso).

## 5. Algoritmo de execução (contrato planejado)

```
pré: aprovação válida e não consumida; lock do sistema com fencing token; modo isolated; interface verificada
consumir aprovação
snapshot S0; exigir digest(S0) == plan.reference_snapshot_digest  → senão ABORTAR(PRECONDITION_FAILED)
backup opcional
para cada lote, começando pela operação piloto isolada:
    para cada operação:
        se ledger[op] ∈ {OK, JA_CONFORME}: pular
        atual = ler(op.key_event); outro = ler(evento_complementar)
        se atual == op.intended: ledger[op] = JA_CONFORME; continuar
        se atual != op.expected_before: ledger[op] = ISOLADA_ESTADO_DIVERGENTE; PARAR lote e execução
        gravar(op.key_event, op.intended, fencing_token)
        depois = ler(op.key_event); outro_depois = ler(evento_complementar)
        se depois == op.intended e outro_depois == outro: ledger[op] = OK
        senão: ledger[op] = FALHA_PERSISTENCIA; PARAR
    snapshot do lote; diff contra S0 + operações OK; diferença extra → PARAR e reportar
    após o piloto: verificação passiva opcional (logs de acionamento e teclas sem novas linhas na janela)
snapshot final S1; diff(S0, S1) == conjunto das operações OK  → senão INCIDENTE
gerar RevertPlan; liberar lock; registrar auditoria
```

Propriedades exigidas e testadas:

- **Idempotência:** executar duas vezes não grava duas vezes.
- **Segurança por precondição:** nunca sobrescreve estado que não seja o esperado.
- **Parada na primeira falha** e retomada pelo ledger.
- **Sem efeitos fora do alvo:** cada gravação toca um único `KeyEvent`.
- **Nada físico:** o adaptador não tem operação de comando; a verificação passiva é complementar.

## 6. Situações de campo

| Situação | Tratamento |
| --- | --- |
| Primeira programação funcional | Estado inicial = defaults de fábrica + pequenas intervenções de obra; o plano substitui defaults explicitamente |
| Sistema já programado | `expected_before` vem do snapshot real; mudanças são REPLACE com justificativa; nada de "limpar tudo" |
| Defaults de fábrica | Declarados explicitamente pelo adaptador/fixture, nunca inferidos como regra interna do fabricante |
| Configuração temporária de obra | `TEMPORARY`, preservada até decisão |
| Substituição de ações | REPLACE com a lista final completa (a gravação substitui) |
| Lógica × ligação física | Matriz física e lógica separadas; o engine nunca afirma ligação física; pendências físicas ficam para o campo |
| Programação por entrada e evento | Unidade de escrita = `KeyEvent` |
| Pendências localizadas | Isoladas; não bloqueiam lotes independentes |
| Decisões de engenharia | Registradas como `EngineeringDecision` com autor e data; o modelo pode propor, não registrar |

## 7. Reversão

- `RevertPlan` é gerado ao fim de cada execução, com `expected_before` = estado gravado e `intended` = estado de S0.
- Aprovação própria; mesmas regras de execução. Reversão parcial = subconjunto do plano, com hash próprio.
- Restauração integral de backup não é reversão.
- Primeira validação real exige ambiente autorizado (LAB-01); até lá a reversão é validada só no simulador.

## 8. Evidências

Pacote por execução: plano canônico e hash, aprovação (sem o TOTP), snapshots S0/S1 e por lote com digests, ledger,
diff, verificação passiva (quando houver), RevertPlan, registros de auditoria. Armazenado no store do operador;
documentos públicos só com dados sintéticos.

## 9. Regras genéricas do contrato

1. A gravação de um evento substitui a lista inteira; não acumula.
2. O adaptador autorizado deve validar ações por tipo; o contrato sintético não revela codificações reais.
3. Leituras em lote precisam ser assíncronas e retomáveis; avaliações longas estouram limites de tempo.
4. Logs históricos não definem topologia, cabeamento nem função.
5. Contagens de unidades diferentes nunca são somadas ou comparadas entre si.
6. Abrir uma tela não é teste; scans e testes não fazem parte de tarefas de leitura.
