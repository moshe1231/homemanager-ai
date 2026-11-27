# Roadmap e gates

SP01 encerrada; Gate B aprovado com baseline PARTIAL aceita, sem ampliar inspeção.
520 testes por runtime Python 3.12/3.14 +23 Hermes =543 casos distintos; scanner96.
Python3.11 não qualificado. Nenhuma autorização automática para sprint seguinte.

| Etapa | Escopo | Dependência / gate | Estado |
| --- | --- | --- | --- |
| SP00 | Arquitetura e decisões | Gate A | encerrada |
| SP01 | Domínio, política, auditoria, simulador, CI e harness | Gate B | encerrada/aprovada |
| BL-009 | Preparação local de exportação e histórico independente | Autorização de primeiro push separada | sem remoto/origin/push |
| SP02 | Broker, identidades, credenciais, sessões, fator humano, aprovação e persistência | Gate B + autorização expressa | não autorizada |
| SP03 | Conector de leitura, snapshot/diff | Gate C; real depende LEGAL-01/LAB-01 | futura |
| SP04 | Planejamento, execução, reversão e evidências | Gate D; real depende LEGAL-01/LAB-01 | futura |
| SP05 | Plugin, CLI, gateway de teste, documentação mínima | Gate E → Gate F | futura, MVP-S no simulador |
| SP06 | Administração L3, MCP, gateways adicionais | Gate F → Gate G | futura |
| SP07 | Documentação completa, temas, PDF opcional | Gate G → Gate H | futura |
| SP08 | Revisão humana, licença, SBOM, assinatura e release | Gate H → Gate R | futura |

Todos os 78 itens numerados e critérios individuais estão em BACKLOG.md. BL-112 (licença)
permanece transferida para SP02 e não concluída; BL-113 fica futura na SP05. LEGAL-01
bloqueia atividades reais dependentes e distribuição não esclarecida; LAB-01 exige
laboratório específico e nunca cliente. R2-O1/BL-010 é melhoria futura de diagnóstico.

MVP-S é simulador; MVP-I exige integração real autorizada; MVP-P exige Gate R e publicação
expressa. Um GitHub privado não converte nenhum desses estados em autorização open source.
ADRs 0001/2/3/5/8/9/11/13 aceitas; 0004/7/10 aceitas em princípio com qualificação pendente;
0006 substituída parcialmente por 0014 aceita; 0012 continua Proposta. Central web/passkeys
é evolução BL-610, sem implementação autorizada. Nenhuma decisão arquitetural mudou nesta exportação.
