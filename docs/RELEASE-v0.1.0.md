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

## Não validado

Programação em sistemas HomeManager reais, personalização, login pela nova distribuição, inventário completo, restauração e acionamento físico não foram validados nesta versão. Testes sintéticos e comandos de instalação nos três destinos não demonstram operação por modelos nos três agentes. A edição manual pelo integrador não é substituta equivalente à programação operacional pela skill original.

A candidata pode ser aprovada para distribuição com essas limitações declaradas. Não representa conclusão da paridade operacional de gravação com autorização independente.
