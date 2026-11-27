# Testes da fundação

520 testes sem marcador Hermes por runtime qualificado (Python 3.12 e 3.14), incluindo
96 casos do scanner e 11 de precedência de sessão. Mais 23 contratos Hermes; 543 distintos.
Python 3.11 não qualificado. Executar scripts/ci.sh em HEAD congelado e ambientes novos.

## Escopo

- Domínio/canonicalização: Unicode, inteiros seguros, versões estritas, hashes e schemas.
- Política: negação por padrão, identidades completas, plano/aprovação coerentes, CHAT negado.
- Auditoria: envelope estrito, correlações calculadas, adulteração, reabertura e diagnósticos.
- Simulador: snapshot, precondição, fencing e sessão antes da mutação; perda legítima de resposta.
- Sanitização: objetos exatos do índice; links/gitlinks/conflitos/objetos inválidos; worktree
  divergente; objetos substitutos; mensagens completas; binários e histórico.
- Lease: instância/thread, identidade integral ativa; persistência é futura.
- Harness real Hermes: autorização efetiva, guarda sob YOLO e quatro estados da sessão.
  Resultado negativo da interceptação é preservado e justifica bloquear CHAT.

Nenhum teste depende de dado ou sistema real. Sockets são bloqueados na suíte do núcleo.
Harness roda sem rede, estado temporário e runtimes ro; não monta estado operacional.
Resultados antigos não são entrada dos testes; cada execução gera ID/manifesto próprios.
Fixtures e schemas devem ser byte-idênticos aos geradores; CI compara vetores entre runtimes.
