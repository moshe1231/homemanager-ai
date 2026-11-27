# Decisões de reaproveitamento — CP22

Não se transfere a skill operacional para o produto. Esta tabela registra a decisão por componente, não o conteúdo de origem, evidência de campo ou autorização de distribuição. Classes podem coexistir: DIR — reutilização direta do contrato, critério ou recurso já autorizado; GEN — generalização; REF — refatoração; SEG — adaptação de segurança; NOV — implementação nova em relação à origem; ND — original não distribuível; DES — acoplamento desnecessário.

| Ref. | Componente | Classes |
| --- | --- | --- |
| C01 | Orientação de domínio | DES, GEN, ND |
| C02 | Continuidade de acesso | GEN, SEG |
| C03 | Inventário de HomePads | GEN |
| C04 | Reserva cooperativa | DIR, REF, SEG |
| C05 | Inicialização de navegador | REF, SEG |
| C06 | Contratos dos adaptadores | DES, REF |
| C07 | Serviço local específico | DES, ND |
| C08 | Semântica de eventos | GEN, ND |
| C09 | Executor e retomada | REF, SEG |
| C10 | Definição de operações | DIR, REF |
| C11 | Snapshots de entradas | DIR, REF |
| C12 | Observação passiva | DIR |
| C13 | Backup | ND, REF, SEG |
| C14 | Matriz física e lógica | GEN, ND |
| C15 | Transformação de dados | DES, GEN |
| C16 | Ligações paralelas | GEN |
| C17 | Modelo de relatório | GEN, REF |
| C18 | Regras editoriais | DIR |
| C19 | Verificação de PDF | GEN |
| C20 | Documentos e imagens reais | ND |
| C21 | Heditor | DES, DIR |
| C22 | Publicação em serviços externos | DES, ND |
| C23 | Armazenamento de segredos | DIR, SEG |
| C24 | Admissão em canais | DIR, SEG |
| C25 | Hooks de agentes | DIR, SEG |
| C26 | Cadastro IR | GEN |
| C27 | Política e auditoria | DIR, NOV |
| C28 | Porta de conexão | NOV, SEG |
| C29 | Simulador e dados de teste | DIR, NOV |
| C30 | Interfaces do produto | DES, NOV |

Na V0: usar os contratos qualificados sem alterá-los; traduzir a metodologia em uma só skill e verificar a ligação tecla → entrada → evento → ação contra o inventário. Produzir diferenças **previstas** e registrar pendências, nunca declarar resultado de campo. Planos são dados; nenhuma execução está autorizada. Distribuição de ativos de terceiros, documentação de interface proprietária, catálogos do fabricante e adaptadores reais requer avaliação própria. Não incluir plantas, dados de clientes, capturas, receitas de sessão, scripts de obras ou logs.
