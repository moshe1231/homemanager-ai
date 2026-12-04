# Distribuição e separação de evidências

Antes do CP20, a exportação não tinha autorização para push. O primeiro push privado foi autorizado e verificado no CP20; o mesmo repositório foi renomeado no CP21, sem novo envio.
Preparação não concede licença nem autoriza publicar como open source. Apache-2.0 é candidata;
BL-112, LEGAL-01, LAB-01 e os gates futuros permanecem abertos conforme o roadmap.
Não há adaptador real, interface interna do fabricante, dados de clientes ou código de
terceiros incorporado. Dependências não são vendorizadas; auditoria de licenças é por lockfile.
Não é parecer jurídico sobre autoria ou termos do fabricante.

## Seleção

Incluem-se núcleo, testes, harness sintético, schemas, fixtures, lockfiles, scripts públicos,
workflow manual e documentação de continuidade revisada. Os arquivos estão enumerados no
manifesto de exportação mantido privadamente. Não há importação do .git original.
Excluem-se descoberta/piloto, relatórios internos, histórico de revisão identificável, resultados
antigos, backups, denylists privadas e ledger histórico privado, caches, venvs, ferramentas,
artefatos CI, sessões, Vault e credenciais. A correspondência entre históricos fica só privada.
AGENTS.md desatualizado não é exportado; sua atualização aguarda aprovação protegida.
Não existe arquivo alternativo de instruções para contornar essa pendência.

## Dados sintéticos

Somente identidades fictícias, domínios reservados example.com/example.org/.invalid e
endereços de documentação. Strings de ataque em testes são sintéticas e exigidas para provar
as recusas. Nenhuma autorização de laboratório decorre da existência de credenciais.

## Controles

Lista pública em scripts/sanitization-ci-denylist.txt e regras genéricas do scanner são
obrigatórias; o mantenedor pode executar novamente com denylist privada absoluta. Os hooks
e a CI independem da lista corporativa. Ausência de configuração do scanner não é aprovada.
Revisão humana de conteúdo continua necessária antes de cada distribuição.
