# ADR-0015 — Uma integração local, várias interfaces de agente

Status: **Aceita (CP22)**. O mantenedor autorizou a implementação da V0 privada, exclusivamente sintética e sem execução. Não autoriza distribuição, credenciais ou operações reais. Substitui parcialmente duas decisões: na [ADR-0002](0002-forma-do-produto.md), a CLI com skill compartilhada passa à frente do plugin e poderá chamar o núcleo em processo **apenas na prévia sintética sem autoridade de execução**; na [ADR-0004](0004-credenciais-e-sessoes.md), o cofre cifrado próprio deixa de ser pressuposto e dá lugar à preferência por um backend existente com isolamento demonstrado. Os demais requisitos das decisões anteriores permanecem vigentes. Não altera a [ADR-0014](0014-aprovacao-fora-do-chat.md).

## Contexto

Um integrador deve conseguir experimentar o produto no próprio notebook sem VPS, Hermes, Docker, terminal administrativo ou conta Home Manager real. Não faz sentido exigir um serviço de escrita para abrir um inventário sintético. Tampouco é seguro dar ao processo do agente acesso a cookies só porque a interface se diz de consulta. O pacote da SP01 já separa domínio, política, auditoria e conector em memória; o harness de contratos Hermes não é dependência de execução desse pacote.

## Alternativas e decisão

1. Um plugin/motor por agente ou um produto hospedado: descartar. Duplicam regras ou obrigam a confiar em um operador central.
2. Apenas uma skill com acesso ao navegador do agente: descartar para sessões reais. Instruções, configuração e hooks não contêm um agente que controla o próprio processo.
3. Tornar o MCP obrigatório: adiar. O protocolo padroniza ferramentas, não resolve autorização do alvo, isolamento do navegador, consentimento nem distribuição.
4. **Núcleo comum + CLI sob demanda + uma skill de domínio.** Na prévia sintética sem escrita (V0), a CLI chama a biblioteca e o simulador em processo. A execução e a reversão propostas para V1 passam por serviço isolado e aprovação independente, ainda que o alvo seja sintético. Um agente que já executa a CLI não precisa de outro daemon. O integrador também pode usar o simulador sem LLM. Checklists e exemplos pertencem a uma única fonte; só caminhos de descoberta/descritores variam por agente e versão.

Habilitar MCP local via stdio somente se uma plataforma prioritária não conseguir usar a CLI com segurança ou se descoberta tipada reduzir erros demonstrados em testes. A fachada encaminha o mesmo contrato e não aceita scripts arbitrários ou campos de aprovação. Clientes nativos de Hermes, Codex, Claude e OpenCode devem ser mínimos; não há regra de negócio no adaptador. MCP remoto autenticado é trilha futura: endpoint do próprio integrador, TLS, escopos e audiência limitados, revogação e separação de operadores. Nada de host público, HTTP local ou túnel habilitado no setup padrão. Não há dependência de serviço central ou de outro provedor de modelos.

## Limite das operações

| Capacidade | Processo e dados | Condição de habilitação |
| --- | --- | --- |
| Inventário, diff, plano e relatório sintéticos | Núcleo/CLI no processo do usuário; fixtures, sem conta, segredo ou navegador | Qualificar instalação e o fluxo anunciado para cada combinação de SO e agente; sem alegar suporte a programação real |
| Consulta real e snapshots | Serviço local sob identidade isolada; somente backend autorizado, navegador e perfil de sessão exclusivos, alvos verificados; devolver apenas os campos necessários | LEGAL-01, LAB-01, autorização específica, testes de isolamento e auditoria de zero escrita; na ausência de qualquer requisito, somente simulador |
| Programação real | O mesmo serviço, não um segundo motor; revalida identidade, grants, política e plano canônico do seu próprio store | Gate anterior + fator fora do agente, consumo atômico de uso único, validade e anti-replay, locks com fencing, ledger durável, precondições, releitura, falhas parciais e reversão homologada |
| Administração e acionamento | Administração separada, por operador humano. Acionamentos ausentes do catálogo MVP | Não conceder por extensão de uma consulta ou de um plano de programação |

Preferir backend seguro existente do SO ou gerenciador do integrador, acessível apenas à identidade do serviço. Testar se o processo do agente pode obter tanto o segredo como a sessão já autenticada (incluindo perfis, depuração, backups e IPC). Sem prova de que nem o segredo nem a sessão podem ser reaproveitados pelo agente, o backend não é qualificado. Não criar cofre próprio por conveniência nem exigir o Vault do Hermes; se nenhum backend atender, manter a capacidade real bloqueada e submeter alternativas a outra decisão. Segredos não passam por mensagens, arquivos de skill/config desprotegidos, argumentos da CLI, variáveis compartilhadas, logs ou memória de modelo. Dados de um projeto enviados ao provedor do agente também são divulgação: minimizar campos; explicar a escolha antes do uso. Local-first não quer dizer que um modelo hospedado seja offline.

Aprovação por chat permanece proibida independentemente da configuração. É o serviço que mostra o resumo canônico ao operador por interface local fora do agente; fator humano independente vinculado ao operador, alvo, plano/hash, escopo e validade. UID, terminal, TTY ou PTY não bastam. Rejeitar replay, troca de alvo, plano alterado e concorrência no consumo. O modo real fica indisponível onde essa fronteira não for demonstrada.

## Consequências e critérios de aceitação

- Reutilizar dados tipados, schemas, digests, fixtures, auditoria e política. Não renomear imports, serviços, CLI, schemas e ferramentas em massa; compatibilidade de identificadores externos exige migração e testes próprios.
- A primeira demonstração útil pode listar ambientes sintéticos, detectar uma inconsistência e gerar relatório simples. HTML/JSON básico deve funcionar sem Heditor; PDF avançado, gateways, agendamento, MCP remoto e operação contínua não são requisitos.
- Uma pessoa sem acesso administrativo instala em notebook limpo, escolhe um agente que já possui, conclui a tarefa sem intervenção do mantenedor, atualiza, recupera uma atualização interrompida e desinstala sem perder dados nem configuração alheia. Repetir por célula de suporte anunciada; testar também instalação offline do pacote com dependências previamente obtidas.
- Implantação local pode ser pontual; Hermes local depende de a máquina estar ligada para rotinas. VPS é escolha do integrador, não requisito nem qualificação automática de produção. Não reconstruir componentes nativos do agente.
- As substituições parciais em 0002/0004 valem no recorte acima. A V0 inicia em Linux; Apple Silicon será avaliado separadamente. Sem prova de segurança de um SO, publicar no máximo as capacidades sintéticas qualificadas desse SO. Nenhum gate de licença, laboratório ou publicação é dispensado.
