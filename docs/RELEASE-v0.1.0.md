# HomeManager AI v0.1.0 — experimental

Estado: candidata do PR nº 5. Merge, tag/release e mudança de visibilidade dependem de autorização final do mantenedor e não foram executados. O pin exato da skill e o SHA-256 do instalador estão no README; a documentação é posterior ao commit do pacote para evitar autorreferência.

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
| Aba de confirmação no navegador, clique por script ignorado, página hostil sem efeito, clique real aplica a alteração | Sim | Ver CI macOS abaixo | Página sintética local que sabota `Promise.race` e `addEventListener`, Chromium com sandbox, sem portal nem conta |
| Navegador com sandbox nesta VPS | — | Não | `BROWSER_UNAVAILABLE`: namespaces bloqueados no host |
| Login, consulta, programação, personalização e releitura em HomeManager real | Sim (genérico, pela tela) | **Não** | Sem acesso a sistema real nesta versão |
| Um modelo (Codex, Claude, Hermes) conduzindo o fluxo completo | Instruções na skill | **Não** | Sem inferência qualificada nos três agentes |
| Efeito físico (cargas, cortinas, dimerização) | — | **Não** | Leitura de tela não comprova atuação |

**Programação em sistemas HomeManager reais não foi validada nesta versão.** Os rótulos de tela usados nos exemplos são ilustrativos; a skill depende do que a interface apresenta.

## Verificação da candidata

Preenchida abaixo após o commit do pacote.
