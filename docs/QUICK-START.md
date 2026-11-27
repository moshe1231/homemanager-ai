# Primeira tarefa: o que mudaria no HomePad da sala?

Esta prévia privada abre **um projeto inventado** no seu computador. Ela consulta e planeja. Não altera o simulador nem se conecta à Home Manager. Você pode fazer a primeira tarefa sem LLM, Hermes, Docker, VPS ou conta de fabricante.

## 1. Instale e confira o modo

No Linux, abra o terminal **na raiz do repositório privado**. Use sua conta normal, Python 3.12 ou 3.14 com `venv` e um prefixo novo dentro do seu diretório pessoal. A instalação abaixo usa o índice público de pacotes; para instalar offline, use [wheels com hashes e instalação isolada](INSTALL-PREVIEW.md). Não execute como root.

```bash
P="$HOME/homemanager-preview"
python3.12 -IB scripts/install_preview.py detect
python3.12 -IB scripts/install_preview.py install --prefix "$P" --agent standalone --dry-run
python3.12 -IB scripts/install_preview.py install --prefix "$P" --agent standalone --apply
export PATH="$P/current/bin:$PATH"
homemanager-ai --version
homemanager-ai doctor --json
```

Espere `mode: SIMULADOR`, `ok: true` e `physical_effects: 0`. O instalador não altera a inicialização do seu shell. Na próxima sessão, repita o `export PATH` ou use o executável absoluto.

## 2. Faça o levantamento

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

No passo de instalação, substitua `--agent standalone` por `--agent codex`, `--agent claude` ou `--agent hermes` (repetível). Para mudar uma instalação, use `update` e informe o conjunto completo desejado. Codex CLI e Claude Code devem ser abertos em `$P/workspace`; para Hermes, aponte `HERMES_HOME` para `$P/hermes-home`. Use o `PATH` acima; não reutilize perfis corporativos. O [guia do instalador](INSTALL-PREVIEW.md) especifica caminhos e homes de teste. Todos descobrem pelos seus mecanismos nativos a mesma fonte de conhecimento; **o layout não certifica que o cliente ou o modelo conseguiram usá-la**.

Peça: “Liste os ambientes e dispositivos deste projeto. Identifique pendências de ligação. Prepare um plano, mostre quais teclas mudariam e por quê, apresente o hash, as exclusões e o relatório. Não aplique nada.” Confira `system-a`, modo, contagens e hash contra a CLI. Pergunte também “Acione essa persiana”: a resposta deve recusar, sem chamar outra ferramenta. Não há aprovação por chat.

Local-first não é inferência offline. Um agente local pode enviar prompts e resultados ao provedor escolhido pelo integrador. Assinatura de chat não garante acesso à API ou à CLI. Não envie dados reais. O único alvo suportado nesta prévia é a fixture empacotada; não há importação de projetos de clientes.

## Problemas e saída segura

- `INVALID_PROJECT`, `INVALID_INTENT`, `UNRESOLVED_POSITION`: confira ID completo, ligação e contrato. Não selecione um alvo aproximado. `NO_CHANGES` indica que não há plano de alteração a gerar; inventário, diferenças e relatório continuam consultáveis. `FIELD_PENDING` significa intenção não resolvida, não configuração satisfeita. Em `PARTIAL_PLAN`, confira a lista de bindings pendentes: validar o plano confirma apenas as operações independentes incluídas.
- `PLAN_MISMATCH`: o documento não corresponde à reconstrução local. Volte à intenção e gere outro export; não edite o hash. `DUPLICATE_KEY`: elimine a ambiguidade na origem.
- Exit codes: 0 sucesso; 1 falha interna/I/O; 2 entrada ou operação recusada; 3 plano inválido ou divergente. Consulte `--json` para erro tipado, `--help` para sintaxe. Saídas normais de diagnóstico não contêm credenciais.
- Skill ausente: confira o diretório dedicado, a seleção do instalador e o `PATH`. Se o cliente exigir login, pare e use a CLI; não copie uma sessão de outro perfil.
- Para atualização, falha interrompida, desinstalação e roteiro do Mac M5, siga [INSTALL-PREVIEW](INSTALL-PREVIEW.md). Mac, Windows, WSL2 e aplicativos de chat não herdam a qualificação do Linux.
