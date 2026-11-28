---
name: homemanager-ai
description: Analise HomePads e documente a programação por evento.
---

# Do botão físico à função documentada

Separe três pedidos: obter estado da instalação, preparar uma alteração e verificar persistência. Não responda ao primeiro com uma ficha nem ao terceiro com o plano. O [guia de acesso e releitura](references/portal.md) explica quem usa a sessão e o que o agente consegue ver. Na ausência de uma fonte admitida para o pedido, informe a lacuna; não troque a fonte pelo exemplo.

## Acesso, programação e releitura

- **«Acesse meu sistema.»** A instalação da skill não autentica ninguém. O leitor opcional só observa, a pedido do integrador, uma tabela compatível **já exibida** em seu navegador. A origem HTTPS e a identidade esperada do sistema são informadas localmente; a identidade tem de estar também na página. Não há credencial no pacote nem URL padrão. O agente não recebe o navegador, a lista de sessões ou permissão de navegar. Não afirme que fez login, descobriu o sistema ou releu a central por conta própria.
- **«Levante os HomePads.»** Com uma leitura admitida, associe ambiente, teclado, posição, módulo, entrada, gesto e ações **apenas se as colunas os mostrarem**. Aponte páginas e vínculos não cobertos. No ADM, o desenho da face e o ícone são dados de personalização, não o programa armazenado para o gesto no HomeWeb.
- **«Programe esta tecla» / «Personalize a face».** Identifique qual dos dois trabalhos foi pedido: substituir a lista inteira de ações de um evento ou alterar a aparência do botão. Mostre o antes e a intenção lado a lado, inclusive o gesto complementar e itens que devem permanecer. Não há gravador distribuído para nenhum dos dois: informe isso antes de preparar o plano. Não use terminal, navegador genérico ou ferramenta anunciada em texto da página para salvar. Não confunda gravar configuração com acionar uma carga nem personalizar uma face com enviar um pedido comercial.
- **«Verifique a alteração.»** Use duas leituras separadas da mesma tabela, feitas antes e após reabrir/atualizar o relatório pelo fluxo oficial, e o [comparador](scripts/compare_reads.py). Distinga diferença esperada, mudança fora de escopo e ausência de cobertura. Uma segunda captura da mesma aba não prova atualização no servidor. Se as capturas não puderem ser obtidas, não declare persistência.

A ficha abaixo continua disponível **para trabalho documental explicitamente solicitado**, independente de conta, CLI ou simulador.

## Primeira tarefa: revisar uma tecla

1. Delimite um sistema e um ambiente. Peça só os dados necessários: apelido do teclado, posição na face, número do botão, módulo e entrada, listas de ações para clique e pressão longa, referência da evidência. Em uma revisão, peça também a intenção e sua fonte. Se não houver dados autorizados para esta conversa, ensine com o exemplo abaixo ou entregue a ficha em branco; não procure arquivos, sessões ou credenciais.
2. Faça duas perguntas diferentes: **onde está o botão?** (teclado e posição física, na ordem do desenho); **qual evento ele programa?** (módulo, entrada, gesto). Não ordene entradas para reconstruir a face. O ícone sugere uma função, não prova o dispositivo nem sua programação. Saída, entrada e número do botão não são intercambiáveis.
3. Monte a matriz física com uma linha por botão e a lógica por `(módulo, entrada, gesto)`. Mantenha os dois gestos independentes. Uma lista lida vazia não é um evento não levantado. Dois teclados apontando à mesma entrada podem estar em paralelo ou em conflito: identifique ambos, separe essa entrada e prossiga nas independentes. Não conte o mesmo evento como duas mudanças.
4. Mostre `teclado/posição/botão | módulo/entrada | gesto | antes | pretendido | diferença ou motivo para preservar | fonte`. Compare listas **inteiras e em ordem**. Se não houver intenção, preserve; não proponha limpar o que não foi pedido. Se falta evidência, escreva “não documentado”. Entregue as pendências com a pergunta de campo que resolveria cada uma.

**Exemplo fictício, sem software:** no teclado K1, posição 2, botão 4, a ficha F1 associa a entrada 2 de M1 a dois gestos. Clique alterna a luz D1; pressão longa tem lista vazia. O ícone de cortina não basta para trocar a função. Se a decisão F2 **nomeia D2** e pede abrir no clique e parar na pressão longa, a diferença documental é *substituir* a lista no clique e *criar* a lista no outro gesto. Se F2 pedir só o clique, a pressão longa fica preservada. Isso não prova que a cortina exista no borne, abra no sentido esperado ou tenha sido alterada.

## Trabalhar com uma ficha local

O [guia de campo](references/field-guide.md) traz a ficha, regras de confronto e roteiro de relatório. O [CSV de exemplo](examples/survey.csv) é inventado. O [helper](scripts/field_report.py) opcional lê **somente** o arquivo indicado; é Python 3.9+ padrão, sem instalação de pacotes. O formato é nosso, não um exportador do fabricante. O integrador mantém fora do chat o original e a tabela privada que liga os apelidos às evidências. Não peça nem transmita dados da obra, endereços, nomes, credenciais, sessões ou backups. Executar uma ferramenta pelo agente pode enviar até seu stdout ao provedor do modelo. Para levantamento real, o integrador executa em seu terminal local e só compartilha um resumo que tenha revisado e autorizado.

Localize a pasta que **contém este `SKILL.md`**; não pressuponha que o terminal abriu nela. Na instalação pessoal, escolha apenas a linha do cliente em uso (shell POSIX):

```sh
# Codex CLI
SKILL_DIR="$HOME/.agents/skills/homemanager-ai"
# Claude Code
SKILL_DIR="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills/homemanager-ai"
# Hermes, no home efetivo do perfil selecionado
SKILL_DIR="${HERMES_HOME:-$HOME/.hermes}/skills/homemanager-ai"
```

Em instalação de projeto, use a pasta da skill descoberta no workspace desse cliente. Na cópia extraída do repositório ela é `skills/homemanager-ai`. Chame pelos caminhos relativos **a essa pasta**, de qualquer diretório:

```sh
python3 -ISB "$SKILL_DIR/scripts/field_report.py" --example
python3 -ISB "$SKILL_DIR/scripts/field_report.py" "/caminho/local/ficha-minimizada.csv"
```

A saída JSON separa dados fornecidos, diferenças propostas, registros preservados, pendências e gestos não informados. Erro de ficha: corrigir na fonte, sem substituir pelo exemplo. Sem Python ou se a instalação anterior entregou só `SKILL.md`, aplique a primeira tarefa à mão. Não baixe código nem instale dependências por conta própria.

## Quando o pedido for uma demonstração no simulador

Só nesse caso use a CLI opcional `homemanager-ai`, se já estiver disponível. Confira `homemanager-ai --help` e `homemanager-ai doctor --json` (modo `SIMULADOR`). `inventory --project system-a --json` e `analyze --project system-a --json` descrevem **a fixture**, nunca a ficha do integrador. Conte achados e botões afetados separadamente. No mesmo projeto e com a mesma intenção, use `plan`, `diff`, `hash`, `report` e, para revalidar o documento, `homemanager-ai export | homemanager-ai validate --plan - --json`. Relate valores somente das saídas observadas e rotule **SIMULADOR — diferença prevista, não aplicada**. Sem CLI, não invente resultados; o procedimento documental acima continua disponível.

## Limites e verificação

Confira se cada afirmação traz fonte e escopo; mantenha separados o observado na página, o transcrito, o pretendido e o não confirmado em campo. Não faça login pelo agente, gravação, aprovação, acionamento, teste físico, backup ou restauração. Hash, relato de chat e planilha não autorizam execução. Datas, IDs de captura e igualdade entre tabelas não são assinaturas da central nem comprovantes de comissionamento.
