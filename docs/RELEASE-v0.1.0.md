# HomeManager AI v0.1.0 — candidata privada

Estado: preparada para revisão do PR nº 5. Merge, tag/release e mudança de visibilidade dependem de autorização final do mantenedor. Não foram executados por esta decisão. O pin exato da skill e o SHA-256 do instalador estão no README; a documentação é posterior ao commit do pacote para evitar autorreferência.

## Conteúdo

- Uma skill nativa compartilhada para Codex CLI, Claude Code e Hermes Agent.
- Oito arquivos verificados por manifesto, recibo local, atualização conservadora dos layouts anteriores e desinstalação que preserva a sessão e o runtime do integrador.
- Playwright local e Chromium; login manual pelo integrador, consulta de documento principal, captura/comparação de tabelas e documentação.
- MIT integral para código/documentação próprios autorizados, na raiz e no NOTICE que acompanha a skill. Dependências e marcas de terceiros não foram relicenciadas. Não inclui material privado nem mapa proprietário da interface.

## Correções obrigatórias desta candidata

O sandbox Chromium passa a ser explicitamente exigido (`chromium_sandbox=True`). O comportamento anterior só omitia uma flag e não habilitava o sandbox do Playwright. Foram retirados o argumento e a variável de desativação: erro de sandbox não autoriza fallback. Instalação de arquivos e disponibilidade do navegador são estados distintos, informados separadamente. Repetir o instalador tenta reparar o runtime sem reescrever a skill.

O flag antigo `--allow-write` podia ser emitido pelo agente e não provava autorização humana. O driver agora recusa comandos mutáveis, inclusive com o flag, antes de abrir o navegador. O integrador realiza o salvamento diretamente na interface oficial. Não foi criado um serviço, canal ou framework de aprovação. **Esta medida bloqueia a escrita pelo driver, não cria isolamento de uma sessão acessível ao mesmo usuário do agente.** Não se promete que um modelo com shell não consiga contornar o driver; o perfil continua sensível. Para uma garantia independente de aprovação com escrita automática, seria necessária uma fronteira de autoridade ausente da arquitetura atual e fora do escopo autorizado.

## Verificação da candidata

Pacote fixado: `d2cd18952e0ca3df8178cf13705e71e28322b925`. Instalador SHA-256: `9a57ecca6206ac9cc02a351bff4f90f6e0ae8c95cc7b58c9e3ffa2f9cda22807`.

- Os três comandos literais do README foram executados contra o GitHub real em HOME descartável separado por destino (`.agents`, `.claude`, `.hermes`). Em cada um, os oito arquivos conferiram com o manifesto e o pacote fixado, Playwright 1.65.2 foi instalado, repetir preservou os mtimes e a remoção preservou perfil/runtime.
- As três instalações recusaram `click --allow-write` com `WRITE_NOT_AUTHORIZED` e URL executável com `INVALID_URL`.
- **O navegador não iniciou neste host com sandbox habilitado:** os três `selftest` retornaram `BROWSER_UNAVAILABLE`, e o instalador informou `browser setup incomplete`. Não foi desativado o sandbox nem alterado o isolamento do SO. Isso valida o transporte/instalação e a recusa segura, não o funcionamento operacional completo do navegador.
- Suíte local em cópia descartável com ancestrais seguros: 904 testes e 141 subtestes aprovados; dois testes opt-in da prévia offline não executados, 27 testes específicos Hermes fora desta rodada. O caminho original foi recusado pelas verificações de diretório gravável por grupo; nenhuma permissão foi afrouxada para fazê-lo passar.
- Ruff, formato, mypy, build do wheel e versão/licença MIT nos metadados verificados. Gate público de sanitização da árvore aprovado; histórico mantém uma exceção conhecida registrada, não certificado de publicabilidade. Revisão independente incremental aprovou as correções de URLs e sandbox, sem achados restantes nessa área.

## Não validado

Programação em sistemas HomeManager reais, personalização, login pela nova distribuição, inventário completo, restauração e acionamento físico não foram validados nesta versão. Testes sintéticos e comandos de instalação nos três destinos não demonstram operação por modelos nos três agentes. A edição manual pelo integrador não é substituta equivalente à programação operacional pela skill original.

A candidata pode ser aprovada para distribuição com essas limitações declaradas. Não representa conclusão da paridade operacional de gravação com autorização independente.
