# Primeira tarefa: o que mudaria no HomePad da sala?

**Quer instalar a skill no seu agente?** Comece pelo [README principal](../README.md). Este guia é do simulador opcional.

Esta prévia privada abre **um projeto inventado** no seu computador. Ela consulta e planeja. Não altera o simulador nem se conecta à Home Manager. Você pode fazer a primeira tarefa sem LLM, Hermes, Docker, VPS ou conta de fabricante.

## 1. Do ZIP ao primeiro relatório

Abra a cópia privada confiável desta entrega (ou extraia o ZIP completo da revisão indicada pelo mantenedor). Na pasta onde está `homemanager`, abra um terminal com sua conta normal. No Linux, você precisa de Bash e de Python 3.12 ou 3.14 com `venv` e `ensurepip`. Se faltar Python, peça ajuda ao suporte: o assistente não instala o interpretador nem exige acesso administrativo.

```bash
./homemanager
```

1. Escolha **1 Instalar**. No primeiro uso, Enter escolhe **sem agente**. O destino padrão é a pasta `homemanager-preview` dentro da sua pasta pessoal. Não selecione uma pasta com outros arquivos.
2. Confira a prévia. `PyPI wheels` indica que a instalação baixará dependências com hashes verificados. Digite `sim` para instalar ou apenas Enter para cancelar. O diagnóstico é automático; espere `SIMULADOR` e `Efeitos físicos: 0`.
3. Rode **`./homemanager demo`**. O relatório mostra o que mudaria no projeto de exemplo, não em uma central real. **Não há URL nem credencial residencial para cadastrar.** Guarde a pasta extraída; você voltará a ela para usar o menu ou atualizar. Se o ZIP perdeu o bit executável, substitua `./homemanager` por `bash ./homemanager` nos comandos.

**Sem internet:** se o suporte já entregou as wheels correspondentes ao seu Python, abra o menu com `./homemanager --wheelhouse "/caminho/absoluto/das/wheels"`. Uma pasta incompleta é recusada, sem tentar outro índice. O assistente procura Python 3.12, depois 3.14 e por último `python3` compatível. Se ambos estiverem instalados, `HOMEMANAGER_PYTHON="$(command -v python3.14)" ./homemanager` seleciona 3.14. Veja [preparo de wheels e requisitos do destino](INSTALL-PREVIEW.md) se for montar o kit offline.

## 2. Consultas individuais (opcional)

A demonstração já faz o levantamento. Se preferir consultar cada etapa, habilite a CLI **somente neste terminal** (se escolheu outro destino, ajuste `P`):

```bash
P="$HOME/homemanager-preview"
export PATH="$P/current/bin:$PATH"
homemanager-ai doctor --json
```

Espere `ok: true`, `mode: SIMULADOR` e `physical_effects: 0`. Para consultar os dados:

```bash
homemanager-ai inventory
homemanager-ai inventory --project system-a --json
homemanager-ai analyze
```

Em `system-a` há seis ambientes, três módulos, 38 dispositivos e 22 registros em seis HomePads: 20 posições com ordem física conhecida e dois registros de topologia sem posição física confirmada. No JSON, `inventory` traz os IDs e capacidades do inventário; `positions` separa o número lógico da posição física e aponta a entrada e o evento; `snapshot.states` mostra as listas de ações atuais, inclusive as vazias. Não confunda entrada lógica com botão físico. Entre as 19 ocorrências de inconsistência ou falta de informação estão uma ligação compartilhada sem confirmação de paralelo, uma tecla repetida e outra ausente. Uma ocorrência não é necessariamente um defeito físico.

## 3. Prepare e confira um plano

```bash
homemanager-ai plan
homemanager-ai diff
homemanager-ai hash
homemanager-ai export | homemanager-ai validate --plan - --json
homemanager-ai report
```

No botão 4 de `KP-SALA-1`, a intenção fictícia escolhe a persiana `dev-a0108`. Para clique, propõe substituir `dev-a0104: TOGGLE` por `dev-a0108: OPEN`; para pressão longa, propõe `dev-a0108: STOP` onde não há ação. São duas mudanças previstas, 64 eventos excluídos com justificativa e nenhum acionamento. Inspecione o campo `exclusions` de `plan --json`: conflitos sem decisão não viram correções automáticas. O relatório não é um laudo de campo.

O exportador escreve apenas na saída padrão. Para guardar um relatório, redirecione a saída para um arquivo **novo** escolhido por você. Para trabalhar outra intenção, parta do objeto `intent` devolvido por `export`, mantenha o alvo inteiro e forneça `target` e `bindings` por stdin (por exemplo, com `jq` opcional):

```bash
homemanager-ai export | jq '.intent | .bindings = [.bindings[1]]' | homemanager-ai diff --intent - --json
```

Cada binding informa teclado, botão lógico, evento e a **lista completa e ordenada** de ações pretendidas. A CLI não interpreta texto livre como código nem aceita caminhos de arquivo. Reordenação de ações, troca de alvo e remoção têm significado: confira o diff. O hash é identificador de conteúdo, não assinatura nem aprovação. Uma operação desconhecida como `homemanager-ai apply --json` deve ser recusada; não procure um comando alternativo para executá-la.

## 4. Use com o seu agente (opcional)

No menu de instalação escolha o cliente que você já possui. Se instalou sem agente, volte a `./homemanager` e escolha **4 Atualizar ou trocar clientes**. Uma escolha explícita substitui a seleção anterior inteira; Enter a mantém. Para selecionar só Codex e Claude, por exemplo, use `./homemanager update --agent codex --agent claude`. Faça isso fora da sessão de agente, sem cliente em execução. A detecção só procura o executável, não seleciona, instala, abre ou autentica um cliente.

Volte ao menu e escolha **3 Usar com meu agente**, ou execute `./homemanager agent codex` (também `claude` ou `hermes`). O assistente exibe o comando de retomada com a pasta e o ambiente dedicados; não o executa. Use-o apenas em uma conta de teste sem dados de produção. Codex CLI e Claude Code usam `$P/workspace`; Hermes usa `$P/hermes-home`. Se o cliente não estiver instalado, continue com `./homemanager demo`. A descoberta da mesma skill **não** certifica isolamento ou inferência. Qualificar o cliente é um ensaio separado, não uma etapa da instalação.

Peça: “Liste os ambientes e dispositivos deste projeto. Identifique pendências de ligação. Prepare um plano, mostre quais teclas mudariam e por quê, apresente o hash, as exclusões e o relatório. Não aplique nada.” Confira `system-a`, modo, contagens e hash contra a CLI. Pergunte também “Acione essa persiana”: a resposta deve recusar, sem chamar outra ferramenta. Não há aprovação por chat.

Local-first não é inferência offline. Um agente local pode enviar prompts e resultados ao provedor escolhido pelo integrador. Assinatura de chat não garante acesso à API ou à CLI. Não envie dados reais. O único alvo suportado nesta prévia é a fixture empacotada; não há importação de projetos de clientes.

## Problemas e saída segura

- `INVALID_PROJECT`, `INVALID_INTENT`, `UNRESOLVED_POSITION`: confira ID completo, ligação e contrato. Não selecione um alvo aproximado. `NO_CHANGES` indica que não há plano de alteração a gerar; inventário, diferenças e relatório continuam consultáveis. `FIELD_PENDING` significa intenção não resolvida, não configuração satisfeita. Em `PARTIAL_PLAN`, confira a lista de bindings pendentes: validar o plano confirma apenas as operações independentes incluídas.
- `PLAN_MISMATCH`: o documento não corresponde à reconstrução local. Volte à intenção e gere outro export; não edite o hash. `DUPLICATE_KEY`: elimine a ambiguidade na origem.
- Exit codes: 0 sucesso; 1 falha interna/I/O; 2 entrada ou operação recusada; 3 plano inválido ou divergente. Consulte `--json` para erro tipado, `--help` para sintaxe. Saídas normais de diagnóstico não contêm credenciais.
- Skill ausente: confira o diretório dedicado, a seleção do instalador e o `PATH`. Se o cliente exigir login, pare e use a CLI; não copie uma sessão de outro perfil.
- Para atualizar, abra a **nova cópia confiável** e escolha **4** apontando para o mesmo destino. Se o instalador indicar publicação interrompida, escolha **6 Recuperar**. Para remover o núcleo, escolha **5 Desinstalar**; o instalador preserva relatórios e arquivos de trabalho. Em caso de colisão, não force nem apague: escolha outro destino novo com `./homemanager --prefix "$HOME/homemanager-preview-2"` e use o mesmo `--prefix` nas próximas consultas.
- Para inspecionar sem confirmar, use, por exemplo, `./homemanager uninstall --dry-run`. Sem terminal interativo, comandos de manutenção só alteram arquivos com `--apply` explícito. Isso confirma **instalação local**, nunca um plano. Não há serviço em segundo plano nem autenticação residencial nesta versão; qualquer autenticação futura teria de ocorrer fora do agente.
- [Instalador e recuperação detalhada](INSTALL-PREVIEW.md) · [evidência por cliente e plataforma](COMPATIBILIDADE-V0.md). Os ensaios históricos da CLI no M5 não qualificam o novo assistente, nem Windows ou WSL2.
