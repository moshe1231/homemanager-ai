# HomeManager AI v0.1.0 — navegador, confirmação e registro

## Começar

O instalador prepara Playwright e Chromium, sem extensões. Use o endereço HTTPS oficial que o integrador já utiliza, não uma rota adivinhada. O integrador abre o navegador e faz login manual, incluindo aprovação de dispositivo/segundo fator. Não entregue senha, código, cookie ou backup ao agente.

```sh
SKILL_DIR="$HOME/.agents/skills/homemanager-ai"
# Claude: ${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills/homemanager-ai
# Hermes: ${HERMES_HOME:-$HOME/.hermes}/skills/homemanager-ai
python3 -ISB "$SKILL_DIR/scripts/hm_browser.py" open "https://SEU-ENDERECO-OFICIAL" --wait
```

Feche o navegador pelo Enter do terminal antes de outra operação: o Chromium não admite dois processos usando o mesmo perfil. O perfil local `~/.homemanager-ai/browser` contém a sessão autenticada; trate-o como credencial. Não leia, copie, sincronize ou exporte esse perfil. O integrador decide quais dados podem ser tratados por um modelo.

## Consultar

Use `--url` nas leituras: a sessão persiste, a aba não. Confira sistema, ambiente e fonte na saída antes de concluir algo.

```sh
python3 -ISB "$SKILL_DIR/scripts/hm_browser.py" snapshot --url "https://SEU-ENDERECO"
python3 -ISB "$SKILL_DIR/scripts/hm_browser.py" tables --url "https://SEU-ENDERECO/RELATORIO"
```

A saída usa a página exibida, não uma API HomeManager. A navegação aceita somente URLs HTTPS sem credenciais embutidas; `javascript:`, `data:` e arquivos locais são recusados antes de abrir o navegador. Uma URL HTTPS não é garantia de ausência de efeitos: use telas de consulta conhecidas, nunca rotas de ação. O driver lê o documento principal; não navega por iframes nem descobre módulos sozinho. Uma tabela não comprova cobertura de outras telas.

## Programar e personalizar: confirmação pelo integrador

Alterações (`click`, `fill`, `select`, `press`) existem somente dentro de `run PASSOS.json`, até 50 passos, sempre com o navegador visível. Antes do primeiro passo de alteração, o driver abre **uma aba própria**, "HomeManager AI — confirmar alterações", separada da página oficial, com o sistema (origem e título) e a lista exata dos passos restantes, valores incluídos. Nada é alterado até o integrador clicar em **Autorizar alterações** nessa aba.

- Só um clique real (`isTrusted`) decide, e os botões só ficam ativos 1 segundo depois de a aba aparecer. Não há argumento, variável de ambiente, passo ou resposta no chat que aprove; `--allow-write` deixou de existir. Como a aba não pertence à página oficial, scripts e estilos do sistema não a alcançam.
- Recusar, fechar a aba ou não responder em 3 minutos encerra sem alterar nada; o prazo é controlado pelo driver.
- A aprovação vale para a origem mostrada; navegar para outro sistema depois dela é recusado.
- Botões, rótulos e textos precisam corresponder exatamente a um único elemento; ambiguidade faz o passo falhar em vez de agir no primeiro encontrado.
- `press` aceita apenas teclas de navegação (Enter, Tab, Shift+Tab, Escape, Space, setas, Home, End, PageUp, PageDown); não digita texto nem cola.
- Campos de credencial (senha, token, código de verificação, chave de acesso, PIN, ou campo do tipo senha) nunca são preenchidos, mesmo com aprovação.
- A lista inteira é validada antes de abrir o navegador; um passo inválido em qualquer posição impede a execução. Para alterações, o driver usa somente o navegador registrado pelo instalador.

```json
[
  {"goto": {"url": "https://SEU-ENDERECO/TELA-DO-TECLADO"}},
  {"snapshot": {}},
  {"click": {"role": "button", "name": "Editar"}},
  {"select": {"label": "Ação", "value": "Ligar"}},
  {"click": {"role": "button", "name": "Salvar"}},
  {"expect_text": {"text": "Salvo"}}
]
```

```sh
python3 -ISB "$SKILL_DIR/scripts/hm_browser.py" run passos.json
```

Os rótulos acima são ilustrativos. O agente monta os passos com papéis, rótulos e textos que **leu na tela atual**, mostra o plano no chat e só então executa `run`; o integrador confere na aba de confirmação e decide. Se a tela não corresponder ao esperado, o passo falha e a execução para.

## Registro das alterações

Cada execução acrescenta linhas JSON a `~/.homemanager-ai/browser/audit.log` (permissão 0600): pedido de confirmação com os passos (valores substituídos pelo tamanho), decisão (`approve`, `decline`, `timeout`, `closed`), cada alteração aplicada (ação, alvo, valor, URL), navegação após a aprovação, recusas, falhas e conclusão. O valor só entra no registro depois de aplicado; o de um campo de credencial recusado nunca entra. Capturas e imagens não podem ser gravadas dentro do perfil nem do diretório `~/.homemanager-ai`.

## Comparar antes e depois

```sh
python3 -ISB "$SKILL_DIR/scripts/hm_browser.py" capture antes.json --url "https://SEU-ENDERECO/RELATORIO" --table 0
python3 -ISB "$SKILL_DIR/scripts/compare_reads.py" inventory antes.json
python3 -ISB "$SKILL_DIR/scripts/compare_reads.py" compare antes.json depois.json plano.json
```

Releia o mesmo relatório oficial depois da alteração e confirme sistema, filtros e abrangência. O plano informa o hash da leitura anterior, a chave de linha e as células pretendidas (`compare_reads.py --help`). Saídas 0/1/2: correspondência/divergência/entrada inválida. Não normalize a ordem de ações para fazê-las parecer iguais. Correspondência na tela não prova efeito físico.

## Limite de segurança

A confirmação impede que uma alteração seja aprovada só pela chamada de ferramenta do agente ou por scripts da página oficial: o driver não consegue aprová-la sozinho. Dois limites permanecem:

- **Navegação sem confirmação.** `goto`, `open` e `--url` antes da aprovação não pedem confirmação. Se o sistema alterar estado ao simplesmente abrir uma URL, isso não passa pelo integrador: use somente telas de consulta conhecidas, nunca endereços de ação.
- **Mesmo usuário do sistema operacional.** Não é isolamento contra um agente com shell no mesmo usuário, que poderia escrever outro programa para usar o perfil ou simular entrada. O mecanismo pressupõe um agente cooperativo e o integrador diante do navegador. Não contorne a confirmação com outra ferramenta.

## Sandbox e ambiente

O driver passa `chromium_sandbox=True` explicitamente, não aceita `--no-sandbox` e ignora a antiga variável de desativação. Se o sistema operacional não oferecer o sandbox do Chromium — por exemplo, Linux com namespaces de usuário bloqueados por AppArmor, contêineres e algumas VPS —, o navegador não abre e o instalador informa `browser setup incomplete`, sem alterar isolamento, serviços ou permissões. Os arquivos da skill continuam instalados e repetir o comando tenta reparar a dependência. Nesses ambientes use a skill em um computador com interface gráfica e sandbox disponível. `HOMEMANAGER_AI_SKIP_BROWSER=1` instala apenas a skill.

**Programação em sistemas HomeManager reais ainda não foi validada nesta versão.** O que foi implementado e o que foi efetivamente validado estão em `docs/RELEASE-v0.1.0.md` no repositório.

**English:** v0.1.0 reads authorized pages and applies changes only after the integrator clicks "Autorizar alterações" in a separate confirmation tab opened by the driver (trusted clicks only, 1-second activation delay; decline, close or a 3-minute timeout changes nothing; approval bound to the shown origin; exact locators; navigation keys only; credential fields never filled). Requests, decisions, changes, failures and completion are appended to `audit.log`. Navigation before approval is not confirmed, and this is not an isolation boundary against a same-user agent with shell access. The Chromium sandbox is always on; where the host cannot provide it, the browser does not start and that is reported. Real HomeManager programming is not validated.
