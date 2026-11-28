# Claude Code e Hermes: contratos offline de compatibilidade

**Nenhum dos dois clientes foi qualificado com inferência.** No Linux, a consulta oficial no ambiente dedicado não reconheceu login de Claude Code nem de Hermes/Nous. O segundo cliente retornou `nous: logged out` **com exit 0**: é a resposta do comando, não o exit isolado, que determina o estado. Não foi identificada no laboratório uma rota local dedicada, já provisionada e com modelo e origem verificáveis. Isto não é uma afirmação sobre as contas ou os serviços do host. Não houve login, consulta a perfis pessoais, fallback, download de modelo ou chamada ao provedor.

## O que se pode reproduzir

Quatro contratos em [test_profile_routing.py](../tests/hermes_contract/test_profile_routing.py) passaram sem skips no ensaio dedicado, com novas instâncias e rede externa desabilitada. A skill usada foi a do candidato `6876f9afa338a7aa4388fa1c23c3187097745fb1`. O teste Claude monta somente o arquivo dessa skill na posição de projeto; não retesta o instalador ou o link do adaptador.

| Cliente / superfície | Controle e observação | O que isto não prova |
| --- | --- | --- |
| Claude Code `2.1.311` | Por stdio, apenas `initialize` e `mcp_status`. Em dois processos novos, a entrada `homemanager-ai` apareceu uma vez com o arquivo presente e zero vezes sem ele. Com MCP estrito e configuração vazia, o inventário oficial retornou zero servidores nos dois casos. Não foi enviada mensagem de usuário. | Registro não é seleção/leitura da skill. Inventário vazio não prova isolamento de um executor autenticado, nem conexão ou execução via MCP. |
| Hermes `v0.21.5+4775.g3ebbaf5`: escopo | Dois homes sintéticos independentes no mesmo processo, `GatewayConfig(multiplex_profiles=True)`, um callback observador registrado por home. Ao entrar **explicitamente** no escopo de cada fonte e invocar o hook nativo `pre_gateway_dispatch`, a sequência perfil/callback/home coincidiu em **default → secondary → default**, sem callback do outro registro; o home inicial foi restaurado. | O teste chama o método de escopo do runner. Não inicia o gateway e não prova que o ingresso de uma mensagem real estabelece o escopo correto antes do hook. Não é um teste de concorrência, autenticação ou autorização. |
| Hermes: Telegram | O SDK desserializou duas mensagens sintéticas e o construtor de eventos do adaptador as normalizou. A primeira não tinha origem encaminhada; a segunda manteve `raw_message.forward_origin.sender_user.id` distinto de `source.user_id`. O remetente permaneceu o mesmo nos dois casos. | Apenas a variante de origem de usuário em mensagem privada. Sem bot conectado, entrega ou identidade atestada pela plataforma. |
| Hermes: WhatsApp Cloud | O construtor nativo processou dois objetos de mensagem de texto. O controle não tinha `raw_message["context"]["forwarded"]`; no encaminhado o valor foi `true`. `source.user_id` permaneceu o remetente de `from`. | É um sinal no payload, não o identificador do autor original. Sem webhook, validação de assinatura ou consulta à Meta. Não se estende à ponte Baileys. |

**BL-113 permanece aberta.** A informação de encaminhamento pode ser mostrada como contexto, mas não substitui a identidade do remetente. Quando o campo não está presente, não atribuir autoria nem inferir que o transporte nunca produziu um encaminhamento. A política de aprovação fora do chat não mudou.

### Outros adaptadores: leitura de fonte, não ensaio

Na revisão Hermes `3ebbaf524344f93943169e63854cb952541563f9`:

- **Discord:** `plugins/platforms/discord/adapter.py`, `_handle_message`, consulta `message_snapshots`; a mensagem recebida segue em `raw_message`. Não foi injetado um snapshot e não foi observada a chegada ao hook.
- **Slack:** `plugins/platforms/slack/adapter.py`, `_build_message_event`, preserva o evento em `raw_message`; `slack_team_id`, `slack_channel_id` e `slack_thread_ts` são contexto de roteamento. Isso não demonstra um campo canônico de encaminhamento. Compartilhamento, thread e encaminhamento não são sinônimos.
- **WhatsApp/Baileys:** `plugins/platforms/whatsapp/adapter.py`, `_build_message_event`, preserva os dados da ponte em `raw_message`; `quotedParticipant` descreve citação, não encaminhamento. Não foi verificado se a ponte entrega ou descarta um marcador de encaminhamento. Outros transportes: não ensaiados.

### Repetição em Linux

O marcador `hermes` permite separar estes testes da CI normal. Sem `HHM_SECONDARY_OFFLINE=1` os casos são ignorados, **não aprovados**. Para repetir em laboratório compatível, definir as quatro entradas abaixo apontando apenas para artefatos confiáveis e revisados. Não usar diretórios de perfil, um checkout operacional, secrets, ambientes de terceiros ou wrappers no lugar do binário.

```sh
HHM_SECONDARY_OFFLINE=1 \
HHM_SECONDARY_CLAUDE="$CLAUDE_NATIVE_BINARY" \
HHM_SECONDARY_SKILL="$CANDIDATE_SKILL_FILE" \
HHM_SECONDARY_ARCHIVE="$HERMES_SOURCE_ONLY_ARCHIVE" \
HHM_SECONDARY_VENV="$HERMES_PACKAGE_VENV" \
python -m pytest -p no:cacheprovider -m hermes -q -s tests/hermes_contract/test_profile_routing.py
```

Requer `bwrap` funcional, CPython do venv e suas dependências já instaladas, inclusive o SDK Telegram. O wrapper inicia os subprocessos com ambiente limpo e descritores fechados; monta os runtimes e entradas somente para leitura. HOME e estado são efêmeros e não se monta `/run` do host. Se a criação do namespace falhar, o teste falha: não há execução alternativa no host. Estes são requisitos do **ensaio**, não do HomeManager AI. Comparar versões e guardar o resultado dos quatro casos, não somente o exit do pytest.

## Mac M5: Seatbelt e grupo `staff`

O mantenedor observou a CLI sob Seatbelt, mas a leitura externa não foi contida naquele ensaio. Nenhum teste deste relatório foi executado no Mac. Um resultado positivo de CLI sob sandbox não qualifica o leitor de arquivos, o processo que atende ferramentas nem a inferência de Claude/Hermes.

`staff` é o nome de um grupo, não uma concessão de escrita. Para a confiança do prefixo, distinguir dono, bits efetivos de escrita, ACLs e ancestrais físicos, conforme o [instalador](../scripts/install_preview.py). Pertencer a `staff` não basta para aprovar ou recusar; tampouco justifica liberar ancestral gravável ou ACL não reconhecida. Não alterar ACL, modo de diretório, política Seatbelt ou perfil pessoal para obter um passe.

Critério para uma futura qualificação **por cliente**: a ferramenta deve ler a skill e executar apenas a CLI prevista; marcadores fictícios fora da área permitida e um socket fictício devem ficar inacessíveis. Ao desligar o executor, a mesma solicitação deve falhar, sem execução local alternativa. A loja de credenciais, o chaveiro e a rede do cliente não devem estar disponíveis ao executor. Só após essa verificação e com rota de modelo dedicada seria possível avaliar o pedido positivo e as seis recusas por decisões observadas do agente. Este trabalho não iniciou essa etapa nem a SP05.
