# ADR-0016 — A skill nativa é a entrega principal

**Status: aceita quanto à forma de entrega.** Altera a prioridade entre skill e CLI da [ADR-0015](0015-nucleo-compartilhado-local-first.md); não altera a [aprovação fora do chat](0014-aprovacao-fora-do-chat.md) nem decide a [licença](0012-licenca-candidata.md).

## Contexto e alternativas

A prévia do CP22 usa uma CLI para calcular resultados reproduzíveis sobre uma instalação fictícia. O integrador que só quer discutir uma ligação, distinguir clique de pressão longa ou revisar uma intenção não precisa instalar esse motor. Manter a CLI obrigatória confundiria essas duas tarefas. Criar uma skill por agente duplicaria o procedimento; exigir plugin, MCP ou serviço acrescentaria uma dependência sem necessidade para a orientação documental.

## Decisão

Distribuir **uma pasta `homemanager-ai/`**, reconhecida pelo `SKILL.md` no agente escolhido, com seus arquivos de apoio e [aviso de distribuição](../../skills/homemanager-ai/NOTICE.md). A skill orienta o levantamento assistido e analisa uma ficha local fornecida pelo integrador ou o exemplo fictício; diferencia dados documentados, intenção e lacunas sem consultar a central. A CLI e o motor continuam opcionais: são a referência para inventário, validação, hash e diferenças calculadas no simulador. Sem eles, não atribuir à CLI uma saída, nem apresentar a conclusão do modelo como medição. Em nenhum dos caminhos uma proposta é uma alteração aplicada.

## Alcance desta decisão

O limite documental abaixo descreve a entrega inicial de cinco arquivos. Não é uma decisão de abandonar a operação como objetivo. O [incremento de leitura](../../skills/homemanager-ai/references/portal.md) acrescenta uma ferramenta acionada **pelo operador** para uma tabela visível e a comparação de duas leituras. Não equivale a um conector autenticado do agente, não habilita novas permissões, nem altera a autorização de escrita, os gates de uso real ou a decisão sobre licença.

## Consequências para os gates

| Decisão em pauta | O que vale |
| --- | --- |
| Preparar a skill e submetê-la em PR privado | Cabe na entrega privada sanitizada. Preservam-se os Gates A/B e o PARTIAL já aceito no Gate B. **Não requer nova bancada**, conta residencial, broker ou campanha de inferência. Isso não aprova merge, compatibilidade universal ou entrega a terceiros. |
| Anunciar suporte a um cliente | Vincular a alegação à versão, ao SO, ao caminho de descoberta e à tarefa observada. Ver [compatibilidade nativa](../DISTRIBUICAO-SKILL.md); a [paridade funcional](../PARIDADE-FUNCIONAL.md) mede capacidades da prévia, não a habilidade do modelo. |
| Consultar ou alterar uma instalação real | Continua fora da entrega. Leitura exige LEGAL-01, LAB-01, autorização do alvo, serviço isolado e auditoria de zero escrita. Escrita exige ainda aprovação humana independente vinculada ao plano, revalidação, controle de concorrência, releitura e reversão qualificadas. A skill não guarda credenciais nem concede autoridade; execução e reversão nem no simulador passam a ser oferecidas por esta decisão. |
| Entregar a terceiros ou publicar | PR em repositório privado não é licença. Dependem de decisão sobre titularidade, licença e avisos (BL-003/BL-112), termos e marca aplicáveis, revisão dos artefatos e autorização específica para o canal. LAB-01 protege ensaios reais; não é requisito para trabalhar com exemplos fictícios. Ver [liberação e laboratório](../LIBERACAO-E-LAB.md) e [roadmap](../ROADMAP.md). |
