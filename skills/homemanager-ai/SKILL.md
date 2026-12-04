---
name: homemanager-ai
description: Consulte telas e prepare a programação de HomePads.
---

# HomeManager AI

Versão 0.1.0. Consulta de telas autorizadas, preparação de programação e documentação com Playwright. O integrador faz login manual; não há credenciais embutidas. **Gravação automática bloqueada**, inclusive com `--allow-write`. Programação, personalização e releitura em HomeManager real ainda não validadas. Não alegue paridade operacional ou execução que não ocorreu.

## Acesso

1. Instale a skill (comando do README). O instalador prepara `~/.homemanager-ai/venv` com Playwright e localiza um Chromium.
2. Abra o login: `python3 -ISB "$SKILL_DIR/scripts/hm_browser.py" open "https://SEU-ENDERECO-OFICIAL" --wait`. Entre com seu usuário, segundo fator e sistema. A sessão fica no perfil local `~/.homemanager-ai/browser`; nenhuma senha passa pelo agente.
3. Confirme o alvo: peça `snapshot` ou `tables` e confira o nome do sistema exibido. Não prossiga se não for o sistema certo.
4. O perfil é seu. Não copie cookies, não compartilhe o perfil e não use a sessão de outra pessoa.

Onde fica a pasta instalada: `$HOME/.agents/skills/homemanager-ai` (Codex), `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills/homemanager-ai` (Claude Code) e `${HERMES_HOME:-$HOME/.hermes}/skills/homemanager-ai` (Hermes). Detalhes e comandos: [references/portal.md](references/portal.md). Ficha documental sem acesso: [references/field-guide.md](references/field-guide.md).

## Trabalho em linguagem natural

- **Consultar.** «Liste os ambientes e módulos deste sistema», «mostre os HomePads e as ações de cada botão». Use `snapshot` e `tables`; cite apenas o que a tela mostra. Lacuna não é zero.
- **Programar uma tecla.** Peça o antes e o pretendido por gesto (clique e pressão longa), com o dispositivo nomeado. O agente confere os dados autorizados e mostra o plano. O integrador efetua a edição e o salvamento no editor oficial. A proposta descreve **uma lista inteira por evento**, sem acumular ações antigas ou alterar os demais eventos. Não diga que a skill aplicou o plano.
- **Personalizar teclas.** Ícone, rótulo e posição são personalização no ADM; não confunda com a ação gravada no evento.
- **Configurar ações.** Iluminação, cortina e mídia pelos editores oficiais. Não acione cargas, não use modo de teste e não altere o que não foi pedido.
- **Verificar.** Após o salvamento feito pelo integrador, releia a mesma tela e compare com o plano. `capture` gera um JSON de tabela visível e `scripts/compare_reads.py` confere antes/depois, inclusive o que deveria permanecer igual.

## Regras de segurança

- Credenciais nunca no chat, na skill ou em arquivo de trabalho. O login é manual, no navegador.
- Não executar `click`, `fill`, `select` ou `press`: estão bloqueados no driver. Um argumento, diálogo ou TTY controlável pelo agente não prova consentimento humano. Não contornar via Playwright direto, cópia de perfil ou ferramenta genérica. O perfil sob o mesmo usuário não impede tecnicamente esse contorno; não o anunciar como isolamento. O integrador executa o salvamento na interface oficial.
- Antes de o integrador salvar: confirme o sistema, mostre o plano e garanta que existe backup ou que a alteração é reversível.
- Pare em: sistema errado, sessão expirada, estado diferente do plano, erro de persistência ou efeito inesperado.
- Não invente rotas, seletores, endpoints ou capacidades. Use a interface que o navegador apresenta e leia o resultado.
- Relatórios e capturas podem conter dados do cliente: ficam na sua máquina; compartilhe só o trecho autorizado.

## Ficha documental (opcional)

Sem acesso ao sistema, o [guia de campo](references/field-guide.md) e o [CSV de exemplo](examples/survey.csv) permitem revisar uma transcrição autorizada. O [helper](scripts/field_report.py) lê somente o arquivo indicado, sem instalar pacotes. Ficha não é leitura do sistema.

## Limites

A skill não contém credenciais, dados de obras, materiais do fabricante nem garantia de que uma tela específica existe. Playwright e o Chromium são dependências locais; a versão da interface pode mudar e o procedimento deve ser reconferido na tela. Gravação bem-sucedida não prova funcionamento físico de cargas, e uma leitura de tela não substitui comissionamento.
