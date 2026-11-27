## Escopo autorizado e backlog

Indicar tarefa, sprint/gate e autorização; não ampliar SP02, sistemas reais ou publicação.

## Alterações e evidências

Separar mudanças funcionais e sanitização. Informar HEAD exato testado, RED/GREEN, CI nos dois
runtimes e efeitos físicos zero. Não anexar logs privados, valores detectados ou evidências reais.

## Revisão

Revisão independente para domínio/política/auditoria/broker/Vault/executor/gateways. Implementador
não aprova a própria alteração. Parecer de agente é evidência técnica, não aprovação humana GitHub.

## Gates

- [ ] diff completo revisado e sanitização árvore/histórico/mensagem
- [ ] testes/CI/dependências/licenças verificados
- [ ] documentação/backlog/status atualizados
- [ ] nenhum dado real, segredo ou interface não autorizada
- [ ] limites da qualificação e decisão do mantenedor explícitos
