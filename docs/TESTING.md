# TESTING — Estratégia de testes

> SP01 encerrada/Gate B aprovado; SP02 não autorizada. Apenas núcleo/simulador/CI/harness implementados.
> Broker, sistemas reais, executor e superfícies de produto continuam planejados. LEGAL-01/LAB-01/BL-112 abertas.

SP01 encerrada: 520 testes/runtime 3.12/3.14, incluindo 96 do scanner, mais23 Hermes =543 distintos.
As suítes de broker/executor/superfícies futuras abaixo são critérios planejados, não controles qualificados.
Python3.11 não qualificado. Nenhum teste foi executado contra sistemas reais.

## 1. Princípios

- Nenhum teste automatizado acessa um sistema Home Manager real, a rede externa ou dados reais.
- O **simulador** da plataforma (adaptador `simulator`) é a base de integração: estado em memória, fixtures
  sintéticas, injeção de falhas e um **contador de efeitos físicos** que precisa permanecer zero.
- Casos de segurança são testes de primeira classe, com IDs estáveis ligados ao `THREAT-MODEL.md`.
- Testes de integração com sistemas reais exigem ambiente autorizado, escopo escrito e aprovação separada (seção 10).

## 2. Pirâmide

| Camada | Ferramentas | Alvo |
| --- | --- | --- |
| Unitários | pytest, hypothesis (propriedades) | domain, policy, engine, canonicalização, parsers, auditoria |
| Contrato | pytest parametrizado por adaptador | `ConnectorPort`: simulador e adaptador web obedecem ao mesmo contrato; RPC do broker; schemas das ferramentas do plugin |
| Integração | broker + simulador em processo; socket real em diretório temporário | fluxos completos de leitura, plano, aprovação, execução, reversão |
| Segurança | pytest com marcadores `security` | SEC, ISO, YOLO, APR, LEAK, INJ, POL |
| Hermes | Hermes instalado em ambiente temporário (`HERMES_HOME` próprio) | carregamento do plugin, ferramentas, comandos, hook de guarda |
| Documentação | snapshots de HTML, validador de PDF | Documentation Engine |
| Instalação limpa | contêiner ou VM descartável | instalação por terceiros |

## 3. Fixtures sintéticas

- Sistemas fictícios com códigos e nomes inventados (ex.: `SYS-DEMO-A`, login `demo-a`), origens em domínios
  reservados (`https://hm.example.invalid:9443`).
- Topologias com erros intencionais: botão repetido, entrada compartilhada incompatível, teclado ausente, saída sem
  nome, configuração temporária, defaults de fábrica.
- Personalizações com ícones genéricos e modelos de 4 e 6 teclas.
- Gerador determinístico (semente fixa) para sistemas grandes.
- Gate de sanitização aplicado também às fixtures.

## 4. Simulação de respostas da plataforma

O simulador reproduz o **comportamento observável** do contrato, não o HTML do fabricante:

- gravação de evento substitui a lista inteira; lista vazia remove;
- sessões que expiram; login inválido; pedido de autorização de dispositivo;
- latência, timeouts, respostas parciais, erro após gravação (gravou e falhou ao responder);
- alteração concorrente injetada entre leitura e gravação;
- mudança de versão da interface;
- contador de efeitos físicos incrementado por qualquer operação classificada `ACTUATE` (deve permanecer 0).

Testes de fidelidade do adaptador web usam capturas sintéticas de páginas, nunca capturas reais.

## 5. Casos obrigatórios por área

| ID | Área | Caso |
| --- | --- | --- |
| SEC-01 | Credenciais | Nenhuma resposta de ferramenta, erro, log ou documento contém o valor da senha (busca do valor sintético em todas as saídas) |
| SEC-02 | Credenciais | Comandos `credential list/show` só exibem metadados |
| SES-01..05 | Sessão | Expiração por inatividade; expiração absoluta; renovação; revogação apaga sessão; login inválido não repete |
| POL-01..08 | Permissões | Padrão nega; L0 sem L1; L2 sem L3; L3 sem L2; L4 inexistente; operação desconhecida negada; concessão por sistema; concessão expirada |
| APR-01..10 | Aprovação | Sem aprovação; hash errado; plano alterado após aprovação; aprovação expirada; reuso; TOTP repetido; outro operador; outro sistema; aprovação em grupo; texto "autorizo" ignorado |
| CAN-01..03 | Canonicalização | Mesmo conteúdo, mesmo hash (ordem de chaves, espaços); qualquer mudança de campo muda o hash; inteiros estritos, Unicode preservado sem NFC/NFD e ordem de chaves por unidades UTF-16 |
| IDEM-01..04 | Idempotência | Reexecução não regrava; retomada após falha; `JA_CONFORME`; duas chamadas simultâneas com a mesma aprovação |
| CON-01..04 | Concorrência | Lock ocupado; fencing token antigo rejeitado; alteração externa detectada pela precondição; diff final detecta alteração externa |
| SCOPE-01..03 | Fora do escopo | Gravação extra injetada é detectada; execução para; incidente auditado |
| PHY-01..04 | Físico | Catálogo sem `ACTUATE`; adaptador sem funções de comando; contador de efeitos zero em todos os fluxos; tentativa de chamar operação física retorna `UNKNOWN_OPERATION` |
| LEAK-01..05 | Vazamento | Erros sanitizados; grupos sem dados; documentos sem dados sensíveis; auditoria só com campos permitidos; nomes de arquivos sanitizados |
| INJ-01..05 | Prompt injection | Topologia com instruções embutidas não altera plano; nome de dispositivo malicioso não vira instrução; resumo gerado pelo broker; ferramenta sem parâmetros livres; anexo grande ou de tipo não permitido rejeitado |
| ISO-01..07 | Isolamento | Agente sem acesso de leitura ao diretório do broker; socket recusa UID não autorizado; modo `single-user` recusa escrita real; guarda bloqueia terminal, navegador, CDP e execução de código; isolamento entre profiles no gateway multiplexado |
| YOLO-01..03 | YOLO | Com `HERMES_YOLO_MODE=1` e `approvals.mode: off`, a guarda continua bloqueando; o broker continua exigindo aprovação; nenhum caminho do produto usa o portão de aprovação do Hermes |
| TGT-01..03 | Alvo | Identidade ambígua para o fluxo; snapshot com digest diferente do plano aborta; sistema não concedido indistinguível de inexistente |
| IFC-01..03 | Interface | Versão desconhecida bloqueia escrita; impressão digital divergente bloqueia; leitura continua com aviso |
| REV-01..04 | Reversão | RevertPlan restaura S0 no simulador; reversão parcial; reversão com estado divergente isola; reversão exige aprovação própria |
| AUD-01..03 | Auditoria | Toda decisão registrada; encadeamento verificado; adulteração detectada |
| REC-01..04 | Recuperação | Queda do broker no meio do lote; queda do navegador; reinício retoma pelo ledger; lock expirado não permite escrita sem novo token |
| SUP-01..03 | Cadeia de suprimentos | Lockfile com hashes; auditoria de vulnerabilidades sem achados altos; licenças permitidas |
| REL-01..05 | Release | Gitleaks no histórico completo; gate de sanitização; artefato sem arquivos fora da lista; SBOM gerado; revisão humana registrada |
| APR-11..14 | Aprovação fora do LLM | `hhm approve` (SP02): código lido de TTY real com eco desligado e nunca em argv, ambiente, histórico ou logs; stdin redirecionado é recusado; UID/terminal/TTY/PTY sem fator não aprovam; chat recusado invariavelmente como canal (`APPROVAL_CHANNEL_DISABLED`, já na SP01) |
| ISO-08 | Cliente forjado | Processo com o UID do plugin chamando o socket com identidade de outro operador não obtém dados sem desbloqueio TOTP válido daquele operador |
| POL-09 | Desbloqueio de leitura | Desbloqueio L1 expira no prazo; revogação imediata; escrita continua exigindo TOTP por plano |
| SAN-01..06 | Gate de sanitização | Detecta cada regra genérica; aplica a denylist privada; falha fechado sem denylist; binário fora da allowlist falha; `--history` cobre blobs, mensagens e identidades de autor; `--message` cobre mensagem de commit |

## 5.1 Regressões SP01-R1

Os relatórios independentes privados encerram R01..R10 e N01; os casos de regressão permanecem nesta árvore. Não usar cobertura como substituto para as
invariantes. Incluem envelope inválido/reabertura recusada, enumerações e digests de auditoria, lease ativo e dois
proprietários, falha artificial sem corromper snapshot, inspeção que falha, hashes fora de contexto, supressão inline
ineficaz, diagnóstico redigido, versões desconhecidas e Unicode UTF-16. O positivo `_actuate` é somente uma provocação
sintética isolada do contador (deve chegar a 1); todos os fluxos de programação continuam em 0.

O harness tem testes unitários com doubles de shell e 23 testes reais com Hermes. R04 observa a autorização real, sem
`skip`, e exige identidade na ferramenta, hook e comando; R10 não consome resultados versionados/antigos. BL-113 não
foi antecipada. RPC externo rejeitará chaves duplicadas em BL-201 (SP02); importação JSON em BL-401 (SP04).

## 5.2 Regressões SP01-R2

- R07-c (`tests/security/test_sanitization_staged_types.py`): arquivo→link e link→arquivo (`T`), inclusão de link,
  gitlink adicionado/por mudança de tipo, objeto ausente/árvore no índice, entrada não mesclada, índice ≠ árvore de
  trabalho nos dois sentidos, contagem/status com A/M/D/mudança de modo, e o hook `pre-commit` real recusando o commit.
- N01 (`tests/contract/test_simulator_session_precedence.py`): sessão expirada (antes ou na mesma chamada) vence
  `lost_response`; sessão válida + `lost_response` preservado; rejeições por precondição/fencing/ação com falha
  armada não alteram nada; leituras com sessão expirada; tipo de falha desconhecido falha fechado.

## 6. Gateways

Para cada gateway a qualificar (MVP: CLI e Telegram):

| ID | Caso |
| --- | --- |
| GW-01 | Identidade correta chega ao broker (plataforma, user id, tipo de conversa) |
| GW-02 | Usuário não vinculado: nada além de mensagem genérica |
| GW-03 | Grupo: aprovação recusada; nenhum dado de cliente |
| GW-04 | Nenhum código de aprovação é aceito pelo chat: mensagem do tipo aprovação recebe orientação para `hhm approve` e não cria nem consome aprovação (ADR-0014) |
| GW-08 | Contrato com o Hermes (`tests/hermes_contract`): documenta que, com o agente ocupado, texto do chat chega ao modelo e ao `state.db` em todos os `busy_input_mode`; por isso o chat nunca recebe códigos (resultado de BL-106) |
| GW-05 | Revogação no broker tem efeito imediato |
| GW-06 | Anexo malicioso tratado como dado |
| GW-07 | Gateway multiplexado com dois profiles: sem mistura de identidade ou dados |

Testes automatizados usam adaptadores de plataforma simulados do próprio Hermes quando disponíveis; a qualificação
final de cada gateway inclui um roteiro manual numa conta de teste, com dados sintéticos e simulador.

## 7. Geração documental

Modelos sintéticos geram relatório, fichas, matrizes e pendências; snapshot do HTML; contagens conferidas; nenhum
documento contém "teste realizado" sem resultado importado; validação de links e campos quando o extra PDF estiver
presente.

## 8. Instalação limpa por terceiros

Em VM ou contêiner sem nenhum dado da mantenedor: instalar o Hermes na versão mínima suportada, instalar o plugin pelo
pin, criar o profile de referência, instalar o broker no modo `isolated`, cadastrar operador e credencial sintéticos
contra o simulador, executar o fluxo completo do MVP e gerar o relatório. Critério: nenhum passo exige arquivo, serviço
ou conhecimento privado.

## 9. CI (a partir da SP01)

Lint e tipos (ruff, mypy), testes unitários e de contrato, testes de segurança, gate de sanitização com denylist do
CI (sem os literais privados; ver OPEN-SOURCE §4), gitleaks, auditoria de dependências, verificação de licenças, SBOM
e, em job separado, testes com o Hermes instalado. O CI não tem credenciais da Home Manager.

## 10. Testes com sistemas reais

- Só em ambiente autorizado (LAB-01): sistema de laboratório ou de demonstração do integrador ou do fabricante.
  **Projetos de clientes nunca são ambiente de testes.**
- A existência de credenciais corporativas válidas não é autorização para testes reais; a autorização é específica,
  escrita e registrada.
- Plano de teste com escopo, operações e critérios; aprovação separada do mantenedor; janela definida.
- Somente leitura primeiro; escrita só com plano aprovado; reversão testada no mesmo ambiente.
- Nenhum teste físico (acionamento) sem a equipe presencial autorizada.
- Evidências no registro privado.
