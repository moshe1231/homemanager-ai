# SECURITY — Arquitetura de segurança

> SP01 encerrada/Gate B aprovado; SP02 não autorizada. Apenas núcleo/simulador/CI/harness implementados.
> Broker, sistemas reais, executor e superfícies de produto continuam planejados. LEGAL-01/LAB-01/BL-112 abertas.

Escopo: o produto hermes-homemanager. A política de divulgação de vulnerabilidades (arquivo `SECURITY.md` na raiz)
será publicada antes da primeira release (BL-805). Ameaças detalhadas em `THREAT-MODEL.md`.

## 1. Objetivos de segurança

| ID | Objetivo |
| --- | --- |
| SO-1 | Credenciais e sessões da Home Manager nunca chegam ao modelo, a prompts, a respostas, a logs, a relatórios ou ao repositório |
| SO-2 | Nenhuma escrita sem: operador autenticado, concessão para o sistema e o nível, plano estruturado e aprovação válida vinculada ao hash do plano |
| SO-3 | Nenhum acionamento físico pelo produto (L4 inexistente) |
| SO-4 | Toda operação desconhecida ou de efeito indeterminado é negada |
| SO-5 | Alterações limitadas ao escopo aprovado, verificadas por releitura e diff completo |
| SO-6 | Isolamento entre operadores, clientes, sistemas e profiles |
| SO-7 | Auditoria completa, sanitizada e com detecção de adulteração |
| SO-8 | As garantias acima valem com YOLO ligado, com o modelo comprometido por prompt injection e com o profile mal configurado |

## 2. Vault e credenciais

Decisão em ADR-0004.

- **Onde vivem:** store do broker (cifrado; chave 0600 do usuário do broker ou keyring do SO) ou gerenciador de
  senhas externo acessado pelo broker (1Password ou Bitwarden com conta de serviço). Nunca no `.env` do Hermes, no
  vault do Hermes do profile do agente, em variáveis de ambiente do processo do agente ou no repositório.
- **Escopo:** por operador e por origem exata (`https://host:porta`). Uma credencial da empresa compartilhada pode ser
  cadastrada para vários operadores, mas o produto registra quem a usou.
- **Onboarding:** `hhm credential add` no terminal do broker, com prompt mascarado; seguido de `hhm credential
  validate`, que faz um login somente leitura. Itens não validados não são usados.
- **Ciclo de vida:** `validated → expired | invalid | revoked`. Falha de login marca `invalid` e bloqueia novas
  tentativas até intervenção humana (evita bloqueio de conta e laços de e-mail).
- **Exibição:** apenas metadados (operador, origem, identificador público, estado, última validação). Nenhum comando
  revela a senha.
- **Transporte:** somente HTTPS com certificado válido; HTTP sem TLS é recusado para qualquer credencial; não há opção
  para ignorar erro de certificado.
- **Discovery:** nesta SP00 só metadados do vault existente foram listados; nenhum valor foi lido.

## 3. Sessões

- Sessão = contexto de navegador e cookies do broker, por operador e origem, em diretório 0700 do broker.
- Expiração por inatividade (padrão 30 min) e absoluta (padrão 8 h); limite de sessões simultâneas por operador.
- Revogação (`hhm operator revoke`, `hhm session revoke`) apaga sessões e credenciais e invalida aprovações pendentes.
- Autorização de dispositivo do ADM: tratada como evento de onboarding; o broker não reenvia e-mails automaticamente.
- O navegador do broker não expõe porta de depuração; se precisar de CDP, usa pipe ou socket privado do processo.

## 4. Identidade e autenticação do operador

Detalhes em `GATEWAYS.md` e ADR-0006.

- **Chat:** identidade = (plataforma, user id) autorizados pelo gateway do Hermes **e** vinculados a um operador no
  broker. Nome de exibição, número digitado, assinatura em texto e mensagens encaminhadas são ignorados.
- **CLI e MCP local:** identidade = usuário do SO do processo cliente (`SO_PEERCRED` no modo `isolated`).
- **Fator de aprovação:** fator humano do operador (TOTP de um app autenticador digitado em TTY real, ou FIDO2),
  cadastrado e verificado no broker; exigido em toda aprovação de escrita. **Nunca enviado por chat** (ADR-0014). UID
  ou acesso à CLI, isolados, não constituem aprovação.

## 5. Autorização

Decisão em ADR-0008.

| Nível | Inclui | Exige | Padrão |
| --- | --- | --- | --- |
| L0 Consulta | Resumos: sistemas concedidos, ambientes, estado geral | Concessão L0 | Negado |
| L1 Auditoria e engenharia | Inventário detalhado, snapshots, logs, relatório, topologia, matrizes, planos (sem executar), documentos | Concessão L1 | Negado |
| L2 Programação | Executar planos `CONFIG_WRITE` aprovados (ações de teclas, reversões) | Concessão L2 + plano + aprovação | Negado |
| L3 Administração | Executar planos `REGISTRY_WRITE` aprovados (ambientes, dispositivos, funções de saída, dispositivos IR) | Concessão L3 + plano + aprovação | Negado |
| L4 Controle físico | — | Não implementado | Inexistente |

Regras: L2 não concede L3 nem L4; L3 não concede L2; concessões são por sistema; só o administrador concede pela CLI
do broker; concessões podem ter validade; toda decisão é auditada.

## 6. Aprovação vinculada ao plano

Decisão em ADR-0005 e ADR-0014 (que substitui a aprovação por chat da ADR-0006).

1. O broker calcula `plan_hash` sobre o JSON canônico e gera o resumo humano.
2. O operador revisa o resumo (no chat, na CLI ou em documento gerado) e aprova com `hhm approve <plan_hash>`, fora do
   Hermes, com o fator humano. O chat pode avisar que há plano pendente e mostrar o hash, mas não aprova.
3. O broker grava a aprovação com operador, identidade de plataforma, sistema, digest das operações, nível, emissão,
   validade (padrão 30 min) e nonce.
4. A execução consome a aprovação (uso único). Plano alterado = hash novo = aprovação anterior inválida.
5. Replay: o TOTP só é aceito uma vez por operador (contador), a aprovação só uma vez, e o hash curto precisa
   corresponder a exatamente um plano pendente daquele operador.

## 7. Segurança operacional

- **Configurar não é executar.** O catálogo distingue `READ`, `CONFIG_WRITE`, `REGISTRY_WRITE`, `ACTUATE`,
  `SYSTEM_CRITICAL`, `COMMERCIAL` e `UNKNOWN`. Só as três primeiras existem no produto; as demais são negadas sempre.
- **Sem testes físicos automáticos.** O executor não chama comandos, modo de teste, cenas, identificação de módulos,
  varreduras nem envio de IR. Verificação é só por releitura da configuração.
- **Efeito desconhecido é bloqueado.** Uma função nova da interface só entra no catálogo depois de análise do código da
  página, teste no simulador e, quando possível, observação passiva de logs num ambiente autorizado.
- **Execução segura:** lock por sistema; snapshot antes; backup opcional (somente download, armazenado no store
  privado do operador); piloto de 1 operação; precondição por operação; releitura do alvo e do evento complementar;
  parada na primeira divergência; snapshot e diff final; plano de reversão gerado.
- **Restauração integral de backup** não é reversão e não está no catálogo.

## 8. Isolamento

Decisão em ADR-0003.

| Camada | Garante | Não garante |
| --- | --- | --- |
| Profile dedicado | Config, skills, memória e sessões próprios; toolsets mínimos | Não é sandbox: com terminal, o agente acessa o filesystem do usuário |
| Hook `pre_tool_call` | Bloqueia ferramentas fora da allowlist, inclusive sob YOLO; callback que lança exceção ou estoura timeout falha fechado (BL-105) | Depende do plugin habilitado; falha aberta com diretiva malformada ou exceção no despachante; não alcança código executado pelo terminal do agente (T-27, T-30) |
| Broker com usuário do SO dedicado | Agente não lê credenciais, sessões, store nem auditoria; não altera política | Não protege contra root no host |
| Política no broker | Mesmo um cliente forjado não escreve sem aprovação com fator humano, feita fora do chat (ADR-0014) | — |
| Separação por operador e cliente | Concessões por sistema; store de dados por operador e sistema | Credencial compartilhada pela empresa na plataforma continua compartilhada |

Gateway multiplexado: o plugin resolve o profile e a identidade a cada chamada; o broker nunca reaproveita contexto
entre profiles.

## 9. Auditoria

ADR-0011: registro append-only, encadeado por sha256, com campos permitidos fixos. Nunca contém credenciais, cookies,
tokens ou corpos de resposta. `hhm audit verify` detecta adulteração. Relatório de execução por plano.

## 10. Proteção contra prompt injection

- Todo conteúdo externo (topologias, planilhas, PDFs, páginas, mensagens, nomes de dispositivos vindos da plataforma)
  é dado. O broker não interpreta texto livre como instrução.
- O modelo só fala com o broker por ferramentas tipadas e sem parâmetros de código, URL ou seletor.
- Aprovar exige ato humano fora do LLM e fora dos gateways, com fator de posse verificado pelo broker (ADR-0014).
- Planos montados a partir de documentos externos passam por validação determinística (entradas existentes,
  dispositivos existentes, ambientes coerentes, conflitos) e por revisão humana do resumo.

## 11. Dados e privacidade

- Dados de clientes (inventários, matrizes, snapshots, documentos) ficam no store do broker, separados por operador e
  sistema, com retenção configurável (padrão 180 dias para snapshots e backups).
- Respostas ao modelo trazem só o necessário para a tarefa; dados pessoais do cliente final (nome, endereço) não são
  coletados pelo produto.
- Logs do Hermes não recebem segredos porque o modelo nunca os vê; a redação nativa do Hermes é camada adicional.
- Documentos gerados passam por validação de dados sensíveis antes de sair do broker.

## 12. Cadeia de suprimentos

Dependências fixadas com hash; auditoria de vulnerabilidades e licenças; SBOM; scanner de segredos e análise estática
no CI; releases assinadas (detalhes em `OPEN-SOURCE.md` e `TESTING.md`).

## 12.1 Garantias corrigidas na SP01-R1

- R01/R08: CHAT negado invariavelmente e WEB não qualificado; concessão vinculada ao digest da identidade completa.
  O broker futuro deve resolver a origem/conta autoritativamente; o cliente não escolhe uma origem confiável.
- R02/R05: envelope de auditoria validado tanto ao gravar quanto ao verificar/reabrir; vocabulários fechados e
  correlação por digest calculado com separação de domínio. O log não guarda os identificadores originais.
- R03/R06: lease deve corresponder ao ativo; falha artificial do simulador valida evento e lista de ações antes de
  modificar o estado. Não há mecanismo persistente de broker implementado aqui.
- R04: negativos do gateway agora atingem sua autorização real, sem `skip` do hook; os negativos antigos não eram
  evidência desse mecanismo e sua atribuição foi retirada (`tests/hermes_contract/`).
- R07/R10: inspeção que falha não aprova nem conta o candidato como inspecionado; sem supressão inline; exceções
  precisamente revisadas; diagnósticos sem conteúdo; resultados do harness exclusivos por execução e validados.

## 13. Avaliação específica do Gate A (complemento)

Esta seção descreve principalmente requisitos do broker futuro. Somente o núcleo de política/modelos/auditoria e os
spikes têm evidência SP01/SP01-R1, conforme `SP01-REMEDIATION.md`. Isolamento de SO, autenticação independente e consumo
atômico continuam planejados na SP02. O hook `pre_tool_call` é defesa complementar, nunca fronteira principal.

### 13.1 Hermes em YOLO não alcança o serviço nem as credenciais

YOLO afeta somente o portão de aprovação do Hermes. A barreira principal é o sistema operacional:

1. O broker roda como usuário dedicado (`hhm`). O diretório de estado (`/var/lib/hhm`, 0700, dono `hhm`) contém
   credenciais cifradas, chave, sessões, perfis de navegador, store de dados e auditoria. O usuário do Hermes não tem
   leitura. YOLO não muda permissões de arquivo.
2. O único canal é um socket Unix em `/run/hhm/broker.sock` (diretório 0750, grupo `hhm-clients`; socket 0660). A cada
   conexão o broker lê `SO_PEERCRED` (uid, gid, pid) e aceita apenas UIDs listados; a lista é editada só pela CLI
   administrativa executada como `hhm` ou root.
3. O socket não dá poder por si: toda escrita exige aprovação válida com TOTP (13.6). Um cliente forjado com o UID do
   Hermes consegue no máximo fazer as leituras já concedidas ao operador identificado (risco T-27, mitigado em 13.3).
4. A guarda `pre_tool_call` (verificado: `block` vale sob YOLO) impede que o modelo use `terminal`, `code_execution`,
   `browser` e similares no profile dedicado. Se o profile estiver mal configurado, as camadas 1–3 continuam valendo.
5. A configuração do Hermes não guarda credenciais da Home Manager para o produto; nada útil aparece em `.env`,
   `config.yaml` ou vault do profile.
6. Limite: root no host e credenciais da plataforma guardadas fora do produto (outro vault ou profile do mesmo host)
   não são protegidos pelo produto (T-25, T-28).

### 13.2 Isolamento entre usuários do sistema operacional

| Recurso | Controle |
| --- | --- |
| Arquivos | `umask 077`; diretórios 0700 de `hhm`; verificação de dono e modo na inicialização (o broker recusa iniciar se o diretório for legível por outros); sem ACLs herdadas |
| IPC | Socket Unix com `SO_PEERCRED` e allowlist de UIDs; nenhum socket TCP; sem D-Bus; mensagens com tamanho máximo e schema |
| Navegador autenticado | Chromium iniciado pelo broker como `hhm`, perfil por operador e origem dentro do diretório do broker; CDP somente por pipe (`--remote-debugging-pipe`), nunca porta; sem extensões; downloads em diretório do broker; processo encerrado ao expirar a sessão |
| Processos | Unidade systemd do sistema com `User=hhm`, `NoNewPrivileges`, `ProtectSystem=strict`, `ProtectHome=yes`, `PrivateTmp=yes`, `ReadWritePaths=/var/lib/hhm /run/hhm`, `RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6`, `CapabilityBoundingSet=` vazio, `MemoryDenyWriteExecute` avaliado (Chromium pode exigir ajuste); `hidepid` no `/proc` recomendado para que o usuário do Hermes não veja argumentos e ambiente do broker |
| Rede | Broker não escuta em rede. Saída permitida só para as origens HTTPS cadastradas (allowlist de egress no próprio broker; firewall por UID com nftables como recomendação) |
| Memória de segredos | Segredo decifrado só no momento do login; nunca em variáveis de ambiente, argumentos de processo ou logs |

Modo `single-user` (sem usuário dedicado): o broker detecta que o cliente tem o mesmo UID e recusa toda escrita em
sistemas reais. Leitura real é permitida apenas com aviso explícito.

### 13.3 O plugin não executa operações fora do escopo aprovado

O plugin não tem poder próprio: é um cliente fino sem credenciais, sem sessão e sem acesso à plataforma.

- O catálogo de operações e a política vivem no broker. O plugin só envia intenções tipadas (`plan.execute(plan_hash)`).
- `plan.execute` não recebe operações: o broker carrega o plano aprovado pelo hash, do seu próprio store. Nenhum
  parâmetro do cliente altera o conteúdo executado.
- O adaptador só executa operações que estão no plano aprovado, contra o alvo do plano, com precondição de estado.
- Ferramentas sem parâmetros de URL, JavaScript, seletor ou função da plataforma.
- Para reduzir T-27, leituras L1 de um operador num canal exigem "desbloqueio" com validade curta (padrão 8 h), feito
  pelo operador com `hhm unlock` fora do Hermes, além da identidade do gateway; escrita sempre exige aprovação por
  plano com fator humano (ADR-0014). Nenhum código passa pelo chat.

### 13.4 Processamento do `/hm-approve` fora do LLM — **refutado em BL-106; substituído pela ADR-0014**

O desenho do complemento do Gate A usava o hook `pre_gateway_dispatch` como interceptação primária. Os spikes da SP01,
com o `GatewayRunner` real (`tests/hermes_contract/` §4), mostraram que:

- o hook **não é chamado** com a sessão ocupada em nenhum modo (`interrupt`, `queue`, `steer`). O texto do comando, com
  o código, chega ao modelo e é gravado em `state.db` e `agent.log`;
- exceção no hook **não** resulta em `skip`: a mensagem segue o fluxo normal;
- o hook roda antes da autorização e vê remetentes não autorizados.

Desenho vigente (ADR-0014, formalmente aceita na SP01-R1):

1. Nenhum gateway nem a CLI do Hermes recebe código de aprovação. O plugin real **não** registra `/hm-approve`. Uma
   mensagem do tipo aprovação no chat recebe só uma orientação para usar `hhm approve`.
2. Aprovação local: `hhm approve <plan_hash>` fora do Hermes. O resumo canônico vem do store do broker e o fator humano
   é TOTP lido de TTY real com eco desligado (stdin redirecionado é recusado) ou FIDO2 com presença do usuário. O segredo
   do fator fica no broker, fora do alcance do UID do agente.
3. UID, acesso ao terminal, TTY ou PTY não comprovam aprovação humana. A prova é o fator independente verificado
   pelo broker, com vínculo ao plano e consumo único; o agente pode criar um PTY. No modo `single_user` não há escrita real
   (`REAL_WRITE_NOT_ISOLATED`).
4. Evolução futura: central web de aprovação independente com passkeys (BL-610). O núcleo não depende dela.
5. Após R01, CHAT é negado independentemente da configuração (`APPROVAL_CHANNEL_DISABLED`). `PolicyConfig` recusa
   CHAT e WEB; `decide()` repete a barreira mesmo com configuração não validada. Só `local_cli` está qualificado.
   O default anterior era insuficiente (revisão independente); não há reativação por configuração.

### 13.5 Código de aprovação fora de histórico, logs e contexto do modelo

| Superfície | Controle (ADR-0014) |
| --- | --- |
| Contexto do modelo | O código nunca entra no processo do Hermes: a aprovação é feita por `hhm approve`, fora dele |
| Transcript e `state.db` do Hermes | Idem. BL-106 mostrou que qualquer texto enviado ao chat com o agente ocupado vai para `state.db` e `agent.log` |
| Histórico da plataforma de mensagens | O código não é enviado por chat |
| Histórico da CLI do Hermes | O código não é digitado ali |
| Terminal do operador (`hhm approve`) | Prompt mascarado, eco desligado e leitura de TTY real; o código não vai para argumento de linha de comando, variável de ambiente nem histórico do shell |
| Logs e auditoria do broker | O código nunca é registrado; só `factor_ok` e o contador. O `ApprovalRecord` não tem campo para o código (teste) |
| Texto comum com "autorizo" ou um código | Ignorado pelo broker; nenhuma aprovação é criada a partir do chat |

### 13.6 Vínculo da aprovação

Registro v1 de aprovação (ADR-0005): `approval_id`, `operator_id`, `identity` (sujeito em digest),
`system_digest` (identidade completa), `plan_hash` (SHA-256 do JSON canônico), `scope_digest` (alvo, nível, snapshot e
entradas de operações), `level`, `reference_snapshot_digest`, `issued_at`, `expires_at` (padrão 30 min),
`nonce`, `factor_counter`, `channel` (`local_cli`; `web` futuro), `factor` (`totp`; `passkey` futuro), `status` (`pending`,
`consumed`, `revoked`, `expired`). Implementado como modelo e schema na SP01 (`domain/approval.py`,
`schemas/approval-record.v1.json`); emissão e consumo atômico na SP02.

Anti-replay: o código do fator só é aceito se o contador for maior que o último aceito do operador; a aprovação é
consumida de forma atômica no início da execução; o `plan_hash` informado precisa corresponder a exatamente um plano pendente do
operador; nova aprovação para o mesmo plano revoga a anterior; mudança no plano gera hash novo.

### 13.7 Autorização consolidada e prática

- Um plano contém todas as operações de uma intervenção (dezenas de operações em vários lotes). **Uma aprovação cobre o
  plano inteiro**, vinculado a hash, escopo, alvo e validade.
- O resumo gerado pelo broker mostra contagens por lote e ambiente, operações de risco destacadas (ações que cruzam
  ambientes, substituição de defaults, remoções) e exclusões. O plano completo fica disponível como documento.
- Exclusões posteriores ou retomadas não exigem nova aprovação, desde que o conjunto executado seja **subconjunto** do
  aprovado e a aprovação ainda seja válida. Acrescentar ou alterar operações exige novo plano e nova aprovação.
- A validade pode ser estendida pelo operador apenas com novo TOTP, sem mudar o plano.
- Planos com mais de N operações (padrão 200) ou com operações L3 exigem também aprovação de um segundo operador,
  quando configurado (opcional, pós-MVP).

### 13.8 Falhas parciais, interrupções, concorrência e retomada

| Situação | Comportamento |
| --- | --- |
| Queda do broker ou do navegador durante uma operação | Ledger gravado antes (`IN_PROGRESS`) e depois de cada escrita, com `fsync`. Na retomada, operação `IN_PROGRESS` é **relida** antes de qualquer ação: igual ao pretendido → `OK`; igual ao anterior → regravar; outro estado → `ISOLADA` e parada |
| Resposta perdida após gravação | Tratada como `IN_PROGRESS` → releitura decide |
| Sessão expirada no meio do lote | Pausa; novo login automático pelo broker se a credencial estiver validada; retomada pelo ledger; aprovação continua válida até `expires_at` |
| Aprovação expira no meio | Termina a operação corrente e pausa; retomar exige estender a validade com TOTP |
| Duas execuções do mesmo plano | Segunda chamada recebe o estado da primeira (aprovação consumida, lock ocupado) |
| Outra pessoa altera o sistema | Precondição falha → `ISOLADA`; diff final aponta alterações externas; nada é sobrescrito |
| Lock expirado (broker travado) | Novo dono recebe fencing token maior; escritas com token antigo são rejeitadas pelo broker antes do adaptador |
| Interrupção pelo operador | `/hm-stop` ou `hhm stop`: termina a operação corrente, registra, libera lock |

Limite conhecido: a interface do fabricante não oferece transação nem versão de objeto; existe uma janela entre a
leitura e a gravação (T-10).

### 13.9 Programação sem acionamento físico inesperado

1. **Catálogo sem `ACTUATE`:** o adaptador não implementa comando, teste, cena, identificação de módulo, varredura ou
   envio de IR. Não há caminho de código para essas funções.
2. **Lista positiva de chamadas:** cada operação mapeia para uma única função de gravação conhecida da interface;
   chamadas a qualquer outra função são bloqueadas pelo adaptador e geram erro.
3. **Análise prévia por função:** antes de entrar no catálogo, a função de gravação é analisada no código da página do
   fabricante (o que ela chama, se envia comando ao módulo) e exercitada no simulador; o resultado fica registrado.
4. **Piloto de uma operação** por execução, seguido de verificação passiva de logs de acionamento e de teclas, quando a
   plataforma oferecer; qualquer linha nova na janela suspende a execução.
5. **Simulador** com contador de efeitos físicos que precisa permanecer zero em todos os testes.
6. **Qualificação real** (LAB-01) da função de gravação em ambiente autorizado, observando os equipamentos, antes de
   liberar o uso em sistemas de clientes.
7. Limite: efeito oculto do firmware ao receber nova configuração não é eliminável por software; a mitigação é 3, 4 e 6.

## Ressalva de robustez R2-O1 (LOW)

O scanner ainda usa árvore vazia também quando uma referência HEAD existente não resolve.
Os blobs continuam examinados; melhoria futura de diagnóstico em BL-010, sem reabrir SP01.
