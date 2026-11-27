# Segurança e limites

O modelo não é componente de segurança. Broker isolado é a fronteira planejada principal;
nenhum segredo, sessão real ou aprovação humana definitiva é implementado nesta fundação.
Não usar o simulador ou o lease em memória como substituto do broker em produção.

## Invariantes

- leitura por padrão; operação desconhecida negada; sem ACTUATE no catálogo;
- CHAT permanentemente indisponível no escopo atual, independentemente de configuração;
- códigos secretos nunca chegam ao modelo, histórico ou logs;
- fator humano fora do processo do agente; terminal/TTY/PTY/UID não são fator de aprovação;
- concessões vinculadas à identidade completa; resolução autoritativa depende da SP02;
- auditoria não autentica origem nem anonimiza valores de baixa entropia; root permanece risco;
- dados exclusivamente sintéticos; clientes nunca são laboratório; sem operações físicas.

## Sanitização

Scanner qualificado inalterado. Fornecer HHM_PRIVATE_DENYLIST absoluto apontando para a
lista pública do projeto ou lista complementar privada do mantenedor. Sem fonte de regras,
o scanner falha fechado. Hooks locais desta exportação usam a lista pública por padrão.
Inspeção do índice lê objetos exatos; links/gitlinks/tipos desconhecidos são recusados;
refs/replace não substitui os bytes examinados; diagnósticos redigem valores e caminhos.
Mensagens são examinadas integralmente. Exceções inline genéricas não são suportadas.
Falso positivo exige escopo exato revisado; exceções da árvore não valem para histórico.
Ledger histórico vazio na fundação sanitizada. Não importar exceções do histórico privado.

Limitação LOW conhecida: o scanner trata erro ao resolver HEAD existente como branch
sem primeiro commit, comparando contra árvore vazia. Continua a inspecionar os blobs;
diagnóstico de robustez é pendência R2-O1, não defeito bloqueante reaberto da SP01.

## Divulgação responsável

Não publicar vulnerabilidades ou dados sensíveis em issues públicas. Canal privado deve
ser definido pelo mantenedor antes de release (BL-805). Secret scanning do provedor
não substitui gitleaks, revisão humana, decisões de licença ou autorização de integração.
