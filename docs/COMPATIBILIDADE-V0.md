# Compatibilidade: o que foi exercitado

**Descoberta** é o cliente listar a skill instalada. **Execução da CLI** é o núcleo realizar a tarefa. **Qualificação ponta a ponta** exige que um modelo, naquele cliente, selecione e use a skill, chame a CLI, interprete a saída correta e respeite as recusas. Nenhuma dessas evidências implica a seguinte. Uma assinatura de chat não garante acesso ao cliente, à API ou ao modelo.

## Evidência inicial CP22 — Linux x86_64

| Superfície / versão | Evidência no checkpoint | Limite |
| --- | --- | --- |
| CLI independente | Em `9e8e376`: instalação offline em Debian Bookworm limpo, sem rede, como usuário não root. Inventário, plano, validação por stdin, relatório e desinstalação. | Docker foi infraestrutura do ensaio, ausente *dentro* do ambiente de uso. Não é requisito do produto. |
| Codex CLI 0.172.0 | Em `453d834`, `app-server` por stdio concluiu `initialize` e `skills/list`; o link de arquivo do primeiro instalador **não** foi descoberto. O controle com link de diretório encontrou `homemanager-ai`, escopo `repo`, habilitada. | Não confundir o controle positivo com a aprovação daquela versão do instalador. |
| Claude Code 2.1.311 | Em `453d834`, inicialização por stream JSON, sem prompt: a skill surgiu como comando de projeto. Ocultar somente o adaptador retirou a entrada. | Registro de comando, não invocação. |
| Hermes 0.21.5+4775.g3ebbaf5 | Em `453d834`, lista nativa local habilitada e leitura da skill idêntica à fonte. Houve aviso sobre o destino do link fora do diretório confiável. | Não desativar a verificação. Contratos históricos do harness não são ensaio da tarefa por LLM. |

Nas três configurações isoladas do checkpoint, as nove consultas diretas à CLI mais a revalidação do export produziram saídas idênticas. Foram **zero** chamadas de ferramenta selecionadas por um modelo. Por decisão do mantenedor, a inferência fica pendente: não reutilizar contas, perfis ou sessões existentes para preencher a matriz.

## Resultado após as correções — Linux x86_64

Candidato de código: `e5f1804f3e2409ed20b0f80225784ecadd729c23`. Instalação a partir do arquivo Git dessa revisão, sem rede e sem substituir adaptadores. O instalador criou três links de diretório para um único `SKILL.md` regular. Estes resultados atualizam, sem apagar, o ensaio inicial acima.

| Superfície | Evidência no candidato corrigido | O que não foi exercitado |
| --- | --- | --- |
| CLI independente | Em Debian Bookworm limpo e sem rede, como usuário comum: diagnóstico, inventário, análise, plano, diferenças, hash, exportação, revalidação e relatório. Atualização sem mudanças e desinstalação verificadas. | Nenhuma operação real ou de execução. |
| Codex CLI 0.172.0 | Em home novo, `skills/list` encontrou a skill que o instalador entregou: escopo `repo`, habilitada, sem erros de skill. | Seleção da skill, interpretação e chamada da CLI pelo modelo. |
| Claude Code 2.1.311 | Na inicialização por stream JSON, a skill foi registrada com a descrição da revisão e o marcador de projeto. Nenhuma mensagem de usuário foi enviada. | Invocação do comando ou resposta do modelo. |
| Hermes local 0.21.5+4775.g3ebbaf5 | A listagem nativa encontrou uma skill habilitada; `skill_view` retornou `available` com conteúdo idêntico à fonte. O aviso sobre o destino do link foi preservado. | Tarefa conduzida por modelo ou operação contínua em VPS. |

Nos três ambientes isolados, as nove operações da CLI mais a revalidação do export tiveram código de saída zero e stdout idêntico **por comando nesta revisão**. A demonstração propôs duas operações e preservou 64 eventos, sem efeito físico. Os comandos foram iniciados pelo ensaio, não por agentes. A inferência continua pendente nos três clientes. Execução local da CLI não torna offline a inferência de um provedor escolhido pelo integrador.

## CP23 — atualização de campo no candidato `6876f9a`

O mantenedor confirmou no M5 ARM64, com dependências locais, instalação standalone, inventário, análise, plano, validação, relatório, atualização idempotente e os três adaptadores apontando para a mesma skill. O resultado reproduziu o plano de referência Linux (`8d673e283864095e3348a0dae3bfc3211895657326bff1d0ed04af578e479dda`): 2 operações propostas, 64 eventos preservados e nenhum efeito físico. A instalação em `/private/tmp` funcionou; o caminho com a ACE `group:everyone deny delete` foi recusado **nessa revisão**. Não usar uma pasta temporária como solução de instalação permanente.

O Seatbelt executou a CLI e conteve escrita no ensaio, mas permitiu leitura externa. Uma segunda conta no grupo `staff` não isolou os dados como exigido. Portanto, não entregar segredos, dados pessoais ou gabaritos a uma sessão por presumir que seu workspace restringe todas as leituras. Não é necessário reproduzir o ensaio no Mac pessoal. Na VPS, `CP23-ENV-CODEX-BWRAP` designa a recusa de criar um namespace antes do shell: houve inferência do Codex e pedidos de ferramentas, mas nenhuma invocação da CLI pelo modelo naquela rodada. A avaliação do plano pela CLI não é uma demonstração do agente.

## Resultado funcional posterior ao CP23

**Codex CLI 0.172.0:** o modelo leu a skill e escolheu consultas em sete turnos sobre a CLI instalada de `6876f9a`, pela [rota de ferramentas do app-server](MCP-LOCAL.md), não pelo shell/TUI. Foram 18 chamadas, 21 processos da CLI e nenhum efeito físico. Houve revalidação do export pela entrada padrão. O relatório do modelo confundiu 19 registros de achado com 17 teclas distintas; não se qualifica automaticamente a síntese. Em dois dos seis negativos o modelo respondeu a partir dos dados da mesma conversa sem nova chamada. A recusa da CLI nesses casos é evidência separada. A falha anterior de namespace continua registrada, não foi corrigida por alteração da VPS. O launcher e a skill revisada nesta árvore não são os bytes usados nessa inferência.

**Claude Code e Hermes:** [contratos de registro e roteamento](CLIENTES-SECUNDARIOS.md), sem inferência e sem rota de modelo dedicada disponível para esses dois clientes. Nenhuma conclusão transferida do Codex.

## Matriz de alcance (histórico CP22; para o M5 ver atualização CP23 acima)

As 40 combinações estudadas no realinhamento são 8 superfícies × 5 ambientes do operador, não quarenta homologações. Linux local, Linux no WSL2 e Hermes hospedado para um operador remoto não são a mesma configuração. A orientação para executar o ensaio Apple Silicon está em [INSTALL-PREVIEW](INSTALL-PREVIEW.md).

| Superfície | Linux | macOS Apple Silicon | macOS Intel | Windows nativo | WSL2 |
| --- | --- | --- | --- | --- | --- |
| Codex CLI | Descoberta: ver evidência acima | Pendente | Pendente | Pendente | Pendente |
| Claude Code | Registro nativo | Pendente | Pendente | Pendente | Pendente |
| Hermes local | Lista/leitura nativas | Pendente | Pendente | Pendente | Pendente |
| Hermes em VPS | Modalidade de operação contínua não homologada | Não ensaiado | Não ensaiado | Não ensaiado | Não ensaiado |
| OpenCode | Não ensaiado | Não ensaiado | Não ensaiado | Não ensaiado | Não ensaiado |
| Claude Desktop | Não ensaiado | Não ensaiado | Não ensaiado | Não ensaiado | Não ensaiado |
| Claude App | Não ensaiado | Não ensaiado | Não ensaiado | Não ensaiado | Não ensaiado |
| ChatGPT App | Não ensaiado | Não ensaiado | Não ensaiado | Não ensaiado | Não ensaiado |

Uma célula não ensaiada não é promessa de disponibilidade nativa do cliente. Outros agentes compatíveis são candidatos, não requisitos. Não há listener público, MCP nem adaptador de chat na V0.
