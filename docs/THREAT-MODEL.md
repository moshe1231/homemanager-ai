# Ameaças e riscos residuais

Somente o núcleo da SP01 foi qualificado. Nenhum componente planejado deve ser usado como
controle implantado em produção. O modelo e o processo do agente não são fronteira de segurança.

- T-04: credenciais compartilhadas não fornecem identidade individual; registro de operador
  e store isolado futuros, nenhuma credencial real nesta base.
- T-05: operador pode aprovar plano ruim; resumo determinístico, escopo e revisão humana são necessários.
- T-10: corrida entre leitura e gravação; precondição e releitura/diff detectam divergências,
  fencing não controla alterações externas que não passam pelo broker.
- T-25: root ou terminal humano comprometido podem vencer o isolamento; risco não eliminado.
- T-30: hooks do agente não são fronteira completa; terminal pode contorná-los, diretivas
  malformadas/despachante podem falhar aberto. Broker isolado planejado permanece principal.
- Prompt injection, identidade declarada falsa, replay, sessão expirada e ampliação de escopo:
  modelos estritos e política são testados; resolução autoritativa/consumo persistente são SP02.
- Segredos e conteúdo identificável no Git: seleção explícita, histórico novo, regras públicas,
  denylist privada complementar e revisão humana; automação não certifica direito de distribuição.

R2-O1 LOW permanece no backlog: distinguir HEAD realmente sem referência inicial de referência
existente com objeto ausente. A sonda independente verificou inspeção dos blobs em ambos os casos.
