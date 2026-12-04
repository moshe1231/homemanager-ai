# HomeManager AI v0.1.0 — navegador e autorização

## Começar

O instalador prepara Playwright e Chromium, sem extensões. Use o endereço HTTPS oficial que o integrador já utiliza, não uma rota adivinhada. O operador abre o navegador e faz login manual, incluindo aprovação de dispositivo/segundo fator. Não entregue senha, código, cookie ou backup ao agente.

```sh
SKILL_DIR="$HOME/.agents/skills/homemanager-ai"
# Claude: ${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills/homemanager-ai
# Hermes: ${HERMES_HOME:-$HOME/.hermes}/skills/homemanager-ai
python3 -ISB "$SKILL_DIR/scripts/hm_browser.py" open "https://SEU-ENDERECO-OFICIAL" --wait
```

Feche o navegador pelo Enter do terminal antes de outra operação: o Chromium não admite dois processos usando o mesmo perfil. O perfil local `~/.homemanager-ai/browser` contém a sessão autenticada, não é um cofre nem uma fronteira contra o agente que tem shell sob o mesmo usuário. A documentação anterior que prometia que cookies nunca poderiam chegar ao agente era incorreta. Não leia, copie, sincronize ou exporte esse perfil. O operador deve autorizar o tratamento dos dados antes de usá-los com um modelo.

Use `--url` nas leituras: a sessão pode persistir sem preservar a aba. Confira sistema, ambiente e fonte na saída antes de concluir algo.

```sh
python3 -ISB "$SKILL_DIR/scripts/hm_browser.py" snapshot --url "https://SEU-ENDERECO"
python3 -ISB "$SKILL_DIR/scripts/hm_browser.py" tables --url "https://SEU-ENDERECO/RELATORIO"
```

A saída usa a página exibida, não uma API HomeManager. A navegação aceita somente URLs HTTPS sem credenciais embutidas; `javascript:`, `data:` e arquivos locais são recusados antes de abrir o navegador. Isso não torna uma URL HTTPS isenta de efeitos colaterais: use somente relatórios/telas de consulta conhecidos e autorizados pelo integrador, nunca rotas de ação. Não se garante modo somente leitura no servidor. O driver consulta o documento principal, não implementa navegação por iframe nem descoberta de módulos. Limite a leitura à fonte autorizada; uma tabela não comprova cobertura de outras telas.

## Quem autoriza e quem grava

Um `--allow-write` pode ser fornecido pelo próprio modelo: não identifica o integrador nem vincula a aprovação ao plano. Sem um canal independente e uma sessão fora do alcance do agente, a arquitetura atual não garante autorização independente de escrita.

Por isso a v0.1.0 **recusa todos os comandos mutáveis**, avulsos ou em lote, mesmo com `--allow-write`: `click`, `fill`, `select` e `press`. O flag só permanece para recusar com segurança chamadas antigas, não habilita acesso. Não há fallback por configuração.

O agente prepara a lista inteira pretendida por entrada/gesto e identifica as exclusões; **o integrador realiza a edição e o salvamento na interface oficial**. Isso não é programação pela skill. Não contornar a recusa usando outra ferramenta. Não é oferecida garantia contra um agente malicioso com acesso ao perfil pelo mesmo usuário do SO. Esta é uma limitação real da arquitetura, não resolvida por uma confirmação de chat ou pelo sandbox do Chromium.

## Comparar leituras

```sh
python3 -ISB "$SKILL_DIR/scripts/hm_browser.py" capture antes.json --url "https://SEU-ENDERECO/RELATORIO" --table 0
python3 -ISB "$SKILL_DIR/scripts/compare_reads.py" inventory antes.json
python3 -ISB "$SKILL_DIR/scripts/compare_reads.py" compare antes.json depois.json plano.json
```

O operador deve atualizar/reabrir o relatório oficial após sua intervenção e confirmar o mesmo sistema, relatório, filtros e abrangência. O plano de comparação indica o hash dos bytes anteriores, a chave estável de linha e as células pretendidas; formato em `compare_reads.py --help`. Saídas 0/1/2 significam correspondência/divergência/entrada inválida. Captura, hash ou correspondência não provam autoria nem gravação. Não normalize ordem de ações para fazê-las parecer iguais.

## Sandbox e limites

O driver passa `chromium_sandbox=True` explicitamente. Não aceita `--no-sandbox` e ignora a antiga variável de desativação. Se o SO bloquear o sandbox, o navegador não abre: o instalador informa preparo incompleto sem alterar isolamento, serviços ou permissões. Os arquivos da skill permanecem instalados; repetir o comando tenta reparar a dependência sem reescrevê-los. `HOMEMANAGER_AI_SKIP_BROWSER=1` instala apenas a skill, não qualifica o navegador.

**Programação em sistemas HomeManager reais ainda não validada nesta versão.** Não se comprovou login, inventário completo, gravação, personalização, restauração ou atuação física pela nova distribuição. Testes locais sintéticos e instalação nos três destinos não equivalem a inferência ou operação real nos três agentes.

**English:** v0.1.0 supports authorized page reading and planning. Human sign-in is manual. Automated mutations are blocked even with `--allow-write`; the integrator saves directly in the official UI. The same-user browser profile is not isolated from an agent with shell access. Chromium sandbox is explicitly enabled and cannot be disabled by this driver. Real HomeManager programming is unvalidated. Installation and synthetic tests do not establish live compatibility.
