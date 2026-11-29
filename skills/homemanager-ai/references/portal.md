# Acesso e operação pelo navegador

O agente dirige um Chromium local com Playwright e usa a interface oficial que você já conhece. Você faz o login; nenhuma senha, cookie ou código de segundo fator passa pelo agente. O perfil fica em `~/.homemanager-ai/browser` (0700), separado das suas abas pessoais.

## Preparo

O instalador cria `~/.homemanager-ai/venv` com Playwright `1.65.2`, grava `~/.homemanager-ai/browser.json` com o Chromium encontrado e valida a abertura do navegador. Se a máquina não tiver Chromium, ele tenta instalar um. Para repetir ou reparar:

```sh
python3 -m venv "$HOME/.homemanager-ai/venv"
"$HOME/.homemanager-ai/venv/bin/python" -m pip install "playwright==1.65.2"
"$HOME/.homemanager-ai/venv/bin/python" -m playwright install chromium
```

`HM_BROWSER=/caminho/do/chrome` força outro binário. `HOMEMANAGER_AI_SKIP_BROWSER=1` pula o preparo. Em contêiner ou host que bloqueia namespaces de usuário, o Chromium não abre com sandbox: use `HOMEMANAGER_AI_NO_SANDBOX=1` apenas nesse ambiente, ciente de que o isolamento do navegador fica reduzido.

## Sessão

```sh
SKILL_DIR="$HOME/.agents/skills/homemanager-ai"   # Codex
# SKILL_DIR="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills/homemanager-ai"   # Claude Code
# SKILL_DIR="${HERMES_HOME:-$HOME/.hermes}/skills/homemanager-ai"          # Hermes

python3 -ISB "$SKILL_DIR/scripts/hm_browser.py" open "https://SEU-ENDERECO-OFICIAL" --wait
```

O navegador abre em modo visível; autentique-se, escolha o sistema e pressione Enter no terminal para fechar. A sessão permanece no perfil. Confirme o alvo antes de trabalhar:

```sh
python3 -ISB "$SKILL_DIR/scripts/hm_browser.py" snapshot --url "https://SEU-ENDERECO"
python3 -ISB "$SKILL_DIR/scripts/hm_browser.py" tables --url "https://SEU-ENDERECO/RELATORIO"
```

O Chromium abre em modo headless por padrão nos comandos seguintes; use `--headless` só quando não houver tela.

## Ações em sequência

Uma sessão de trabalho é uma lista de passos em JSON, executada de uma vez, no máximo 50. Sem `--allow-write`, qualquer passo que altere a página é recusado antes de abrir o navegador.

```json
[
  {"goto": {"url": "https://SEU-ENDERECO/RELATORIO"}},
  {"tables": {}},
  {"click": {"role": "button", "name": "Editar"}},
  {"snapshot": {"limit": 4000}}
]
```

```sh
python3 -ISB "$SKILL_DIR/scripts/hm_browser.py" run passos.json
```

Passos disponíveis: `goto`, `snapshot`, `tables`, `capture`, `click` (`role`+`name` ou `text`), `fill` (`label`, `value`), `select` (`label`, `value`), `press` (`key`) e `expect_text` (`text`). Comandos avulsos (`goto`, `snapshot`, `tables`, `capture`, `click`, `fill`, `select`, `press`, `screenshot`, `selftest`) também existem; use `--url` para navegar antes.

Gravação exige `--allow-write` e autorização explícita do operador para aquele escopo. Cada passo que altera a página é registrado em `~/.homemanager-ai/browser/audit.log` (horário, ação, alvo, URL). O flag é um controle cooperativo, não uma barreira contra um agente malicioso.

## Programar uma tecla

1. Abra o editor do evento pela interface, leia a lista atual e identifique o dispositivo.
2. Proponha a lista **inteira** do gesto, em ordem, e diga o que deve permanecer.
3. Peça autorização; só então execute os passos de preenchimento e salvamento com `--allow-write`.
4. Releia o mesmo evento e o gesto complementar. `capture` + `compare_reads.py` registram a diferença esperada e o que ficou preservado.

## Pedidos em linguagem natural

| Peça ao agente | O que ele deve entregar |
|---|---|
| «Liste os ambientes e módulos deste sistema.» | Navegar pela interface oficial e listar somente o que está visível; apontar o que não aparece. |
| «Mostre as ações do clique e da pressão longa deste HomePad.» | Ler o evento e o complementar, sem confundir ícone com dispositivo. |
| «Programe esta tecla para…» | Plano com antes/pretendido, autorização, gravação de uma lista inteira por evento e releitura. |
| «Mude só o ícone desta tecla.» | Personalização no ADM, sem alterar a ação gravada. |
| «Verifique o que mudou depois da minha alteração.» | Duas leituras independentes, comparação e limite do que não foi coberto. |

## Limites

- A interface pode mudar; o agente deve ler a tela, não depender de rota fixa. Não invente seletores: use papel, rótulo e texto visíveis.
- Uma gravação confirmada na tela não prova acionamento físico, curso de cortina, dimerização ou funcionamento de carga.
- O perfil contém a sessão autenticada: trate-o como credencial. Não sincronize, não copie e não compartilhe.
- Capturas e relatórios podem conter dados do cliente; ficam na sua máquina e só saem com sua autorização.

**English:** The agent drives a local Chromium through Playwright. You sign in yourself; no password or cookie goes through the agent. Reads are free; writes require `--allow-write` and your explicit authorization, and are logged in the local profile. Use the official interface the browser presents; never invent routes or selectors. A visible save is not proof of physical behavior.
