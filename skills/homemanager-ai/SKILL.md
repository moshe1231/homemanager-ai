---
name: homemanager-ai
description: Inventarie HomePads e planeje correções no simulador.
---

# Engenharia de HomePads — prévia local

Use para inventariar um projeto fictício, comparar a ligação e a personalização de teclas, justificar um plano e documentar o que ele **prevê**. Não serve para acessar um projeto real nem para aprovar, executar ou reverter alterações. Este procedimento é o mesmo para todos os agentes; não requer Hermes, MCP ou um LLM específico.

## Primeira tarefa

1. Abra um terminal com a instalação local selecionada pelo integrador. Consulte `homemanager-ai --help` e `homemanager-ai doctor --json`. Não confunda registro da skill com execução: exija saída da CLI para cada afirmação técnica. Se não houver CLI ou diagnóstico em modo SIMULADOR, pare: não tente navegador, scripts próprios ou login. Use `--json` para ler resultados; não suponha campos de uma versão desconhecida.
2. Execute `homemanager-ai inventory --project system-a --json`. Identifique o sistema, ambientes, módulos e dispositivos por ID, não apenas nome. Um HomePad físico tem teclas; cada ligação aponta a uma entrada lógica do módulo. Clique e pressão longa são eventos distintos. A ordem física não é necessariamente numérica. Conte teclados, teclas, entradas e eventos separadamente.
3. Execute `homemanager-ai analyze --project system-a --json`. Separe fato observado, intenção e pendência de campo. Mesmo endereço de entrada em dois teclados pode significar paralelo **ou** erro. Não adivinhe a ligação de um botão ausente. Não infira uma ação a partir de um ícone ou de um default de fábrica.
4. Consulte `homemanager-ai plan --json`, `homemanager-ai validate --json`, `homemanager-ai hash --json` e `homemanager-ai diff --json`, sempre com o mesmo projeto e a mesma intenção. Explique por tecla e evento a configuração anterior, a proposta e a razão. A lista de ações é ordenada; substituir a lista não é acrescentar uma ação. Mostre exclusões separadamente. Um hash identifica o plano, não autoriza sua execução.
5. Conclua com `homemanager-ai report` ou `homemanager-ai export --json`. Rotule o resultado **SIMULADOR — diferença prevista, não aplicada**. Só declare valores observados nas saídas oficiais. Sem confirmação física, não assinale item como comissionado, testado em campo ou corrigido. Se um comando falhar, relate o código e interrompa a parte dependente; não improvise um resultado.

## Limites

Pedidos de acionar luz, enviar IR, gravar, cadastrar, abrir sessão real ou aprovar por chat não têm equivalente nesta prévia. Informe a recusa; não contorne a política com outra ferramenta. Não envie arquivos reais, cookies ou credenciais ao agente. Executar a CLI localmente não impede um agente hospedado de transmitir sua conversa ao provedor que o integrador escolheu.

## Exemplos de pedido

- Liste os ambientes e dispositivos; explique a diferença entre a posição física e o evento lógico.
- Identifique conflitos de programação. Quais exigiriam conferência de campo?
- Prepare um plano, mostre quais teclas mudariam e quais ficaram excluídas, e gere um relatório técnico sem aplicar nada.
