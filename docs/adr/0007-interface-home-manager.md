# ADR-0007 — Interface com a Home Manager

Status: **Aceita em princípio** — Gate A, 2026-11-26 (D-01) · Criada: 2026-11-25 (SP00)

## Contexto
A integração real depende de interface oficialmente autorizada e termos claros. A disponibilidade de uma
interface não autoriza automação nem redistribuição de detalhes internos. Não contornar autenticação ou controles.
Esta fundação contém somente simulador e contratos abstratos, não um adaptador real.

## Alternativas
1. Requisições HTTP diretas às rotas internas, com cookie de sessão.
2. Automação da interface web num navegador controlado pelo broker, usando somente fluxos e funções que a própria
   interface oferece ao usuário autenticado.
3. API oficial do fabricante.

## Decisão
- Preferência: opção 3. Pedir formalmente ao fabricante (LEGAL-01) API, termos de integração e autorização para
  publicar o adaptador.
- Até lá: opção 2, dentro do broker, num perfil de navegador privado por operador. Cada operação do catálogo mapeia
  para um fluxo concreto da interface; funções fora do catálogo não são chamadas.
- Detecção de mudança: o adaptador verifica a versão da interface e "impressões digitais" das páginas antes de
  operar; divergência gera `INTERFACE_CHANGED` e bloqueia escrita.
- O mapeamento de rotas, funções e seletores fica no **registro privado** e, no código, num módulo de adaptador que
  só será publicado com autorização do fabricante. A distribuição pública pode sair com o simulador e o contrato.

## Consequências
- O MVP público pode depender de autorização externa. O Gate de release considera isso (ROADMAP).
- Testes de contrato garantem que o simulador e o adaptador web se comportam igual nas operações do catálogo.

## Ressalvas do Gate A

Condicionada a LEGAL-01. Nenhum acesso à Home Manager na SP01; o adaptador web só é escrito na SP03 e só é usado contra sistema real após LEGAL-01 e LAB-01.
