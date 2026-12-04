# HomeManager AI v0.1.0 — experimental

Estado: publicada com autorização do mantenedor. O pin exato da skill e o SHA-256 do instalador estão no README; o commit do pacote precede o da documentação para evitar autorreferência.

## Mudanças da revisão de publicação

- **Instalação pública:** os comandos baixam o instalador e os arquivos por `curl` (somente HTTPS, inclusive redirecionamentos) de `raw.githubusercontent.com`, sem conta no GitHub. Continuam fixados num commit de 40 caracteres, com SHA-256 do instalador conferido antes de executar e manifesto fechado para os oito arquivos.
- **Python:** o instalador roda em Python 3.9; o ambiente do navegador exige 3.10+ (Playwright 1.65.2). Se não houver, o instalador avisa como resolver.
- **Navegador:** o instalador testa, em ordem, os Chromium do Playwright e o Google Chrome encontrados e grava o primeiro que abrir **com sandbox**. No Ubuntu 23.10+, o Google Chrome traz o perfil AppArmor que permite o sandbox.
- **Login:** `open --wait` abre uma página inicial sem exigir endereço; o integrador digita o endereço e entra. Como muitos sistemas usam cookies de sessão, que o Chromium descarta ao fechar, o driver guarda os cookies da sessão em `session.json` (0600) no perfil e os restaura a cada execução.

## Conteúdo

- Uma skill nativa compartilhada por Codex CLI, Claude Code e Hermes Agent, instalada por um comando por agente.
- Oito arquivos verificados por manifesto, recibo local, atualização conservadora dos layouts anteriores e desinstalação que preserva a sessão e o runtime do integrador.
- Playwright e Chromium locais; login manual do integrador no perfil `~/.homemanager-ai/browser`.
- MIT integral para código/documentação próprios autorizados, na raiz e no NOTICE que acompanha a skill. Dependências e marcas de terceiros não foram relicenciadas. Não inclui material privado nem mapa proprietário da interface.

## Confirmação pelo integrador

`--allow-write` foi removido: o agente podia fornecê-lo. As alterações (`click`, `fill`, `select`, `press`) só rodam dentro de `run PASSOS.json`, com o navegador visível. Antes da primeira alteração o driver abre uma aba própria, separada da página oficial, com o sistema e a lista exata dos passos restantes, e espera o clique do integrador em **Autorizar alterações**.

- Só cliques reais (`isTrusted`) decidem, com os botões ativos após 1 segundo. A aba não pertence à página oficial: scripts e estilos do sistema não a leem, alteram ou respondem. O prazo de 3 minutos é controlado pelo driver.
- Recusar, fechar a aba ou não responder não altera nada.
- A aprovação vale para a origem exibida; navegar para outra origem depois dela é recusado.
- Localizadores exatos e únicos; `press` só com teclas de navegação; campos de credencial nunca preenchidos, por rótulo ou tipo do campo.
- A lista inteira é validada antes de abrir o navegador; alterações usam somente o navegador registrado pelo instalador.
- Pedido (valores ocultados), decisão, cada alteração aplicada, navegação após a aprovação, recusas, falhas e conclusão vão para `audit.log` (0600). Capturas não podem ser gravadas no perfil nem no runtime.

Limites que permanecem: navegação (`goto`, `open`, `--url`) antes da aprovação não pede confirmação, então um sistema que altere estado ao abrir uma URL não fica protegido — a skill orienta navegar só por telas de consulta. **A confirmação não isola o perfil de um agente com shell no mesmo usuário do sistema**, que poderia escrever outro programa; o mecanismo pressupõe agente cooperativo e integrador presente. Nenhum serviço, canal ou framework novo foi criado.

## Sandbox e ambiente

`chromium_sandbox=True` é exigido explicitamente, sem argumento, variável ou fallback que o desative. Onde o sistema operacional não oferece o sandbox do Chromium (Linux com namespaces de usuário bloqueados por AppArmor, contêineres, algumas VPS), o navegador não abre e o instalador informa `browser setup incomplete`, sem alterar isolamento, serviços ou permissões. Os arquivos da skill continuam instalados. **A VPS usada no desenvolvimento é um desses ambientes**; isso é uma limitação do ambiente, não da distribuição.

## Implementado e validado

| Capacidade | Implementado | Validado | Como |
|---|---|---|---|
| Instalação idempotente nos três agentes | Sim | Sim | Comandos literais do README contra o GitHub real, HOME descartável por destino (ver abaixo) |
| Recusa de alteração sem confirmação, recusa, tempo esgotado, fechamento | Sim | Sim | Testes automatizados do driver |
| Aprovação presa à origem, campos de credencial, validação prévia, registro | Sim | Sim | Testes automatizados do driver |
| Aba de confirmação no navegador, clique por script ignorado, página hostil sem efeito, clique real aplica a alteração | Sim | Sim (macOS ARM64) | CI macOS, Chromium 159 com sandbox: página sintética em endereço HTTPS interceptado que sabota `Promise.race` e `addEventListener`; clique por script esgota o prazo sem alterar, clique real aplica e o registro mostra as três alterações e a conclusão |
| Navegador com sandbox nesta VPS | — | Não | `BROWSER_UNAVAILABLE`: namespaces bloqueados no host |
| Login, consulta, programação, personalização e releitura em HomeManager real | Sim (genérico, pela tela) | **Não** | Sem acesso a sistema real nesta versão |
| Um modelo (Codex, Claude, Hermes) conduzindo o fluxo completo | Instruções na skill | **Não** | Sem inferência qualificada nos três agentes |
| Efeito físico (cargas, cortinas, dimerização) | — | **Não** | Leitura de tela não comprova atuação |

**Programação em sistemas HomeManager reais não foi validada nesta versão.** Os rótulos de tela usados nos exemplos são ilustrativos; a skill depende do que a interface apresenta.

## Verificação da candidata

Pacote publicado: `874603324a37ba5f7b96180b6d84db9697493e66` (commit do merge do PR nº 5 em `main`; instalador e oito arquivos idênticos byte a byte aos do commit de pacote `234a1e408ccbd88c6ac7066ae1449213c4f35ae3`). Instalador SHA-256: `98fc686adfd54d722cad7779f63534636e17c8eb44903c969ca005736a178cd1`. As verificações abaixo foram feitas na candidata `1e17fcc7daa7e4e75e787a2439835d31924411a2` (instalador `9a57ecca…`); a revisão de publicação foi verificada novamente contra o repositório público, sem `gh` nem login no GitHub.

- **Três destinos.** Os três comandos literais do README foram executados contra o GitHub real, em HOME descartável por destino (`.agents`, `.claude`, `.hermes`). Em cada um: oito arquivos idênticos ao manifesto e ao pacote fixado, Playwright 1.65.2 instalado, repetição sem reescrever (mtimes preservados), alteração com `--headless` recusada, `--allow-write` e comandos de escrita avulsos inexistentes, URL executável recusada, remoção com perfil e runtime preservados.
- **Navegador com sandbox na CI macOS ARM64:** `selftest` e o fluxo de confirmação passaram com Chromium 159 e sandbox ativo (job `darwin-acl` do PR).
- **Navegador nesta VPS:** os três `selftest` retornaram `BROWSER_UNAVAILABLE` e o instalador informou `browser setup incomplete`. O host bloqueia namespaces de usuário; o sandbox não foi desativado.
- Suíte local: 923 testes e 185 subtestes aprovados, 4 opt-in não executados aqui (navegador real e prévia offline), 27 específicos do Hermes fora desta rodada. Ruff, formato, mypy e sanitização da árvore aprovados. CI do PR: Python 3.12, 3.14, integração e macOS ARM64 aprovados.
- Duas revisões independentes de segurança do mecanismo de confirmação. A primeira encontrou que uma confirmação desenhada dentro da página oficial podia ser respondida por scripts da própria página; a confirmação passou para uma aba separada do driver. A segunda confirmou essa correção e apontou desvios menores (caracteres invisíveis em rótulos de credencial, regressão no regex de tabelas, lacunas de registro), corrigidos e cobertos por testes.
