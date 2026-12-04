---
name: homemanager-ai
description: Consulte, programe e documente um sistema HomeManager pelo navegador.
---

# HomeManager AI

Versão 0.1.0 experimental. Consulta, programação e personalização pela interface oficial com Playwright. O integrador faz login manual; não há credenciais embutidas. **Toda alteração exige que o integrador clique em "Autorizar alterações" no navegador**; o agente não pode aprovar. Programação, personalização e releitura em HomeManager real ainda não validadas: não alegue execução que não ocorreu.

## Acesso

1. Instale a skill (comando do README). O instalador prepara `~/.homemanager-ai/venv` com Playwright e localiza um Chromium.
2. O integrador faz o login uma vez, no Terminal dele: `python3 -ISB "$SKILL_DIR/scripts/hm_browser.py" open --wait`. Ele digita o endereço, entra com usuário e segundo fator e pressiona Enter; a sessão fica salva em `~/.homemanager-ai/browser`. Nenhuma senha passa pelo agente. Se uma leitura mostrar a tela de login, a sessão expirou: peça que ele repita esse comando, não tente entrar por ele.
3. Peça o endereço do HomeManager (o integrador informa no chat) e use-o em `--url` e em `goto`. Confirme o alvo com `snapshot` ou `tables` e confira o nome do sistema exibido. Não prossiga se não for o sistema certo.
4. O perfil é do integrador. Não copie cookies, não compartilhe o perfil e não use a sessão de outra pessoa.

Onde fica a pasta instalada: `$HOME/.agents/skills/homemanager-ai` (Codex), `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills/homemanager-ai` (Claude Code) e `${HERMES_HOME:-$HOME/.hermes}/skills/homemanager-ai` (Hermes). Detalhes e comandos: [references/portal.md](references/portal.md). Ficha documental sem acesso: [references/field-guide.md](references/field-guide.md).

## Trabalho em linguagem natural

- **Consultar.** «Liste os ambientes e módulos deste sistema», «mostre os HomePads e as ações de cada botão». Use `snapshot` e `tables`; cite apenas o que a tela mostra. Lacuna não é zero.
- **Diagnosticar e documentar.** Conflitos, entradas compartilhadas, teclas sem função e tabelas técnicas saem das leituras; diga de qual tela veio cada dado e o que não foi possível ler.
- **Programar uma tecla.** Peça o antes e o pretendido por gesto (clique e pressão longa), com o dispositivo nomeado. Leia o editor oficial, monte os passos com papéis, rótulos e textos exatos vistos na tela, mostre o plano no chat e execute `run passos.json`. O integrador confere a lista na aba de confirmação do navegador e decide. Grave **uma lista inteira por evento**, sem acumular ações antigas nem tocar nos demais eventos.
- **Personalizar teclas.** Ícone, rótulo e posição são personalização no ADM; não confunda com a ação gravada no evento.
- **Configurar ações.** Iluminação, cortina e mídia pelos editores oficiais, pelo mesmo fluxo de confirmação. Não acione cargas, não use modo de teste e não altere o que não foi pedido.
- **Verificar.** Após a alteração autorizada, releia a mesma tela e compare com o plano. `capture` gera um JSON de tabela visível e `scripts/compare_reads.py` confere antes/depois, inclusive o que deveria permanecer igual.

## Regras de segurança

- Credenciais nunca no chat, na skill ou em arquivo de trabalho. O login é manual, no navegador.
- Alterações só por `run`, que abre a aba de confirmação no navegador visível. Navegue apenas para telas de consulta conhecidas: `goto` não pede confirmação. Recusa, fechamento ou 3 minutos sem resposta não alteram nada: informe o resultado, não repita sem novo pedido. Nunca tente aprovar a aba de confirmação, usar Playwright direto, copiar o perfil ou outra ferramenta para contornar a confirmação; o mesmo usuário do sistema não é isolamento, e o mecanismo depende dessa cooperação. Campos de senha, token ou código não são preenchidos.
- Antes de propor alterações: confirme o sistema, mostre o plano e garanta que existe backup ou que a alteração é reversível. O registro fica em `~/.homemanager-ai/browser/audit.log`.
- Pare em: sistema errado, sessão expirada, estado diferente do plano, erro de persistência ou efeito inesperado.
- Não invente rotas, seletores, endpoints ou capacidades. Use a interface que o navegador apresenta e leia o resultado.
- Relatórios e capturas podem conter dados do cliente: ficam na sua máquina; compartilhe só o trecho autorizado.

## Ficha documental (opcional)

Sem acesso ao sistema, o [guia de campo](references/field-guide.md) e o [CSV de exemplo](examples/survey.csv) permitem revisar uma transcrição autorizada. O [helper](scripts/field_report.py) lê somente o arquivo indicado, sem instalar pacotes. Ficha não é leitura do sistema.

## Limites

A skill não contém credenciais, dados de obras, materiais do fabricante nem garantia de que uma tela específica existe. Playwright e o Chromium são dependências locais; a versão da interface pode mudar e o procedimento deve ser reconferido na tela. Gravação bem-sucedida não prova funcionamento físico de cargas, e uma leitura de tela não substitui comissionamento.
