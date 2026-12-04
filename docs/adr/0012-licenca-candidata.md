# ADR-0012 — Adoção da licença MIT para material próprio autorizado

Status: **Aceita por aprovação do usuário** — substitui a proposta anterior Apache-2.0 e a alternativa documental ainda indefinida. Criada: 2026-11-25 (SP00); proposta mantida no Gate A, 2026-11-26 (D-01); decisão atual: MIT.

## Contexto

A versão anterior deste ADR propunha Apache-2.0 para código e deixava a licença da documentação entre Apache-2.0 e CC-BY-4.0. Essa proposta não havia sido adotada. O usuário aprovou agora MIT para o código e a documentação próprios autorizados nesta árvore do repositório.

O levantamento anterior registrava Hermes (MIT), Heditor (MIT), Playwright (Apache-2.0), Pillow (MIT-CMU), fontTools (MIT), PyMuPDF (AGPL-3.0 ou comercial) e fontes Inter, Geist e JetBrains Mono (OFL-1.1). Essa relação é contexto histórico, não inventário atualizado, prova de inclusão no pacote ou nova auditoria jurídica das dependências.

## Alternativas

- **MIT:** texto simples e permissivo para código e documentação próprios autorizados; sem concessão explícita de patentes.
- **Apache-2.0:** proposta anterior, com concessão explícita de patentes; substituída pela decisão atual.
- **CC-BY-4.0 para documentação:** alternativa anterior não adotada; o material documental próprio autorizado fica sob MIT.
- **AGPL-3.0:** alternativa copyleft não adotada; suas obrigações não podem ser apagadas caso material de terceiros sob essa licença seja incorporado.

## Decisão

1. Adotar **MIT** para o código e a documentação próprios autorizados nesta árvore, incluindo a skill HomeManager AI. Esta decisão substitui a proposta anterior deste ADR; Apache-2.0 não é a licença vigente do material próprio coberto.
2. Usar o aviso `Copyright (c) 2026 HomeManager AI contributors`. O nome coletivo identifica os contribuidores, sem atribuir titularidade não comprovada a pessoa, empresa ou fabricante e sem substituir a necessidade de comprovar direitos sobre contribuições.
3. Incluir a MIT integral em `LICENSE.md` e em `skills/homemanager-ai/NOTICE.md`. O NOTICE existente acompanha a skill, sem criar novo arquivo no payload nem depender de acesso ao LICENSE da raiz.
4. Declarar a versão `0.1.0` e a licença MIT nos metadados de `pyproject.toml`, preservando a classificação de distribuição privada. A versão não comprova qualificação para produção nem autoriza release pública.
5. Manter licenças, atribuições, avisos e condições de dependências e de todo material de terceiros. Esta decisão não os relicencia, não concede direitos sobre marcas, manuais, telas, código proprietário, dados de instalações, softwares ou serviços do fabricante e não comprova afiliação, certificação ou endosso. Não copiar materiais privados nem perfis.
6. Manter o repositório privado. Publicação, push público e envio a registros públicos não estão autorizados; exigem decisão separada e revisão de conteúdo e direitos. Essa delimitação operacional da equipe e dos agentes não acrescenta restrições à MIT nem retira os direitos concedidos pela licença sobre o material coberto.
7. Preservar a ressalva anterior de manter PyMuPDF fora das dependências obrigatórias. Eventual distribuição de fontes ou outros componentes deve preservar seus próprios avisos e licenças; download na instalação não dispensa observar seus termos.

## Consequências

- O material próprio autorizado tem uma licença definida; a skill leva o texto integral da MIT no NOTICE já existente.
- Cópias ou porções substanciais do material MIT devem preservar o aviso de copyright e a permissão. O texto inclui a exclusão de garantias e responsabilidade, sem prometer ausência de direitos de terceiros.
- Permanecem os riscos de cadeia de titularidade de contribuições, compatibilidade e obrigações de terceiros, patentes e marcas. A autorização de MIT para material próprio não resolve direitos do fabricante ou termos de acesso aos seus serviços (ADR-0007).
- O levantamento de dependências e a revisão de publicação continuam necessários antes de qualquer liberação. Esta alteração não executa auditoria jurídica, não adiciona cabeçalhos SPDX aos demais arquivos e não implementa verificação de licenças no CI; eram consequências propostas, não controles comprovados.
- Referências antigas em outros documentos à proposta Apache-2.0 devem ser lidas como históricas, prevalecendo esta decisão atual. A atualização desses documentos fica fora do escopo desta alteração limitada a quatro arquivos.

## Ressalvas do Gate A

BL-112 dependia da definição de licença; a escolha MIT está agora aprovada para o material próprio autorizado. Isso não declara o backlog integralmente concluído, não altera outros gates e não autoriza publicação nem a etapa seguinte. A posição do fabricante e as demais ressalvas do ADR-0007 continuam separadas desta decisão.
