# V0: decisão de licença, consulta ao fabricante e autorização de laboratório

**Resultado em 2026-11-28:** a composição da V0 foi conferida em duas instalações. Há uma minuta de consulta pronta para revisão e uma ficha de autorização pronta para o titular do laboratório. **Não há licença do projeto escolhida, consulta enviada, termos do fabricante examinados, laboratório autorizado nem liberação para publicar.** O uso atual continua restrito à prévia sintética privada.

| Item do [backlog](BACKLOG.md) | Parte entregue pela engenharia | Evidência que ainda fecha o item formal |
| --- | --- | --- |
| BL-112 / BL-003 | Inventário por canal, opções de licença, ficha de decisão e critérios de implementação | Decisão do titular/mantenedor na [ADR-0012](adr/0012-licenca-candidata.md); depois, `LICENSE`, metadados, cabeçalhos e verificação no CI coerentes com a decisão |
| LEGAL-01 | Minuta abaixo e roteiro para registrar a resposta por finalidade | Leitura especificamente autorizada dos termos aplicáveis, registro privado, envio humano autorizado e resposta ou disposição documentada do mantenedor. Uma decisão interna de **excluir** o adaptador não é permissão de uso |
| LAB-01 | Ficha de escopo, limites, evidências e aceite para leitura; aditivo distinto para escrita e reversão | Laboratório de demonstração, titular competente e autorização específica por escrito. A ficha assinada habilita apenas a avaliação dos demais pré-requisitos; não qualifica BL-307 ou BL-409 |

## 1. Decisão que cabe ao mantenedor

A decisão tem **dois eixos independentes**: (a) o que o titular pode licenciar e em quais termos; (b) o que pode ser usado ou distribuído segundo os termos da plataforma e de cada terceiro. Escolher uma licença para código próprio não resolve (b). Este é um roteiro de decisão, não parecer jurídico.

| Opção a avaliar, não selecionada | Pergunta para decidir | Consequência a preparar se escolhida |
| --- | --- | --- |
| Manter privado / adiar | A cadeia de direitos ou o canal de entrega ainda é incerto? | Não declarar licença aberta, não promover release nem entregar pacote a terceiros. Registrar o que falta e reavaliar sobre outro SHA |
| Apache-2.0 para código (candidata da ADR) | O titular aceita os termos de patentes da §3 e as condições de redistribuição da §4?[1] | Fornecer licença, tratar arquivos modificados e avisos aplicáveis, inclusive eventual `NOTICE` recebido. A §6 não dá uma licença geral de marcas.[1] |
| MIT para código | O titular prefere o texto permissivo curto, sem a cláusula expressa de patentes da alternativa Apache?[1][3] | Preservar o aviso de copyright e o de permissão nas cópias ou partes substanciais.[3] |
| AGPL-3.0, alternativa histórica, não dependência da V0 | O modelo pretendido de modificação/operação em rede comporta a §13? Ela trata de quem modifica o programa e de usuários que interagem remotamente com essa versão; não é uma ordem genérica de abrir todo o serviço.[2] | Avaliar o fornecimento do código-fonte correspondente e a compatibilidade do conjunto antes de decidir; especificar a variante SPDX exata se aprovada.[2] |
| Documentação sob a mesma licença ou CC-BY-4.0 | Quem detém os direitos do texto, exemplos e imagens? Convém separar documentação de trechos de código reutilizáveis? | Se CC-BY-4.0 for aprovada, mapear atribuição, indicação da licença e de modificações (§3); delimitar os arquivos abrangidos. Não estender a marca, dados ou materiais de terceiros.[4] |

**Ficha de decisão — copiar para o registro de revisão.** Preencher explicitamente cada linha; deixar «pendente» onde faltar autoridade. Não preencher os campos usando o nome de autor genérico do `pyproject.toml`.

| Campo | Preenchimento pelo responsável |
| --- | --- |
| Revisão e canal pretendido | SHA: ___; fonte / wheel próprio / wheelhouse offline / documentação / outro: ___; destinatários: ___ |
| Titularidade | Titular e autoridade do signatário: ___; cadeia de contribuições, cessões/permissões e restrições profissionais/contratuais verificadas em: ___ (referência privada) |
| Cobertura dos ativos | Código/testes/scripts: ___; docs e exemplos: ___; skill: ___; schemas/dados/fixtures: ___; traduções: ___; exclusões expressas e mapa arquivo → licença: ___ |
| Decisão | Adiar / aceitar / substituir a ADR: ___; texto/identificador/versão por classe: ___; justificativa e alternativas rejeitadas: ___ |
| Terceiros e identidade | Inventário desta revisão conferido: ___; origem e atribuições: ___; permissões/remoções relativas a nome, logotipo e outros ativos: ___; destino do adaptador: ___ |
| Aprovação | Titular/mantenedor: ___; revisão jurídica quando necessária: ___; data e referência do aceite: ___; condições de revisão: ___ |

**Execução de BL-112, somente depois da decisão:** (1) aprovar ou substituir a ADR e fechar BL-003; (2) colocar os textos efetivamente aprovados e a cobertura por diretório no checkout; (3) aplicar o identificador correto nos arquivos próprios, após shebang quando houver; usar mapa/sidecar para formatos sem comentário e exceção justificada para gerados/terceiros, sem sobrescrever seus avisos; (4) alinhar README, metadados do projeto, `LICENSE` e avisos aplicáveis (`NOTICE`/atribuições, BL-806); (5) **alterar e testar também o manifesto do instalador**: hoje `source()` não lê `LICENSE` nem `NOTICE`. A presença desses arquivos na raiz não prova sua presença no wheel; (6) fazer o CI falhar por cabeçalho ausente/indevido, texto faltante ou divergência entre o checkout, wheel, sdist se oferecido, skill e pacote offline pretendido. Guardar os resultados por SHA, ABI e canal. Conferir história, SBOM, assinatura, segurança e aceite humano de release nos gates BL-803–BL-809; não são subprodutos deste levantamento.

Ponto de partida medido no Git da revisão abaixo: 73 arquivos `*.py`, `*.sh` ou hooks em `scripts/git-hooks/` (28 em `src/`, 28 em `tests/`, 10 em `scripts/`, 7 em `spikes/`); nenhum contém `SPDX-License-Identifier:`. Não havia arquivo `LICENSE` ou `NOTICE`. Esse denominador explicita o recorte, não dispensa classificar YAML, docs e dados na decisão. O CI existente lista licenças no ambiente de desenvolvimento e recusa determinados nomes; ele não verifica a concessão do projeto, titularidade, nem todos os avisos que acompanham o produto.

## 2. LEGAL-01 — minuta para revisão humana, não enviada

**Assunto:** Solicitação de termos e limites para integração independente e laboratório de demonstração

> À equipe responsável por integrações e licenciamento,
>
> Estamos avaliando uma ferramenta independente para integradores. A prévia atual funciona apenas com dados sintéticos: não acessa sistemas da plataforma, não inclui adaptador real e não aciona equipamentos. Solicitamos orientação por escrito para decidir se é possível desenvolver e qualificar uma integração futura. Não solicitamos credenciais, dados de clientes nem acesso a uma instalação em operação.
>
> 1. Quais termos vigentes regem uso por integradores, automação, documentação e redistribuição? Poderiam indicar a versão/data, o canal oficial de acesso aos termos e a autoridade que pode autorizar exceções?
> 2. Existe API/SDK oficial ou programa para integradores? Quais são os requisitos de adesão, autenticação, limites de requisições e regras de suporte/versionamento? Se não houver API, a automação da interface oficial é permitida? Sob quais limites e sem contornar controles?
> 3. Em laboratório dedicado, são permitidos **separadamente** (a) inventário/leitura e comparação com uma referência e (b) programação restrita de eventos, com autorização do titular e reversão auditada? Quais dados podem ser retidos, por quanto tempo e sob quais restrições? Há ambiente de demonstração oferecido ou homologado? Não pedimos a ativação de nenhum acesso.
> 4. É permitido desenvolver para uso interno, entregar privadamente a integradores e/ou publicar como código aberto um adaptador? Favor distinguir código próprio, SDK/dependências, documentação, exemplos sintéticos, capturas de tela e detalhes de interface. O que deve ser excluído, licenciado em separado ou submetido a revisão prévia?
> 5. Quais usos nominativos de “Home Manager”, do nome do projeto, de logotipo, ícones e material gráfico são admitidos? Há texto de não afiliação exigido ou designação alternativa? Não reivindicamos parceria, certificação ou endosso.
> 6. Para cada resposta, favor indicar permissões, proibições, condições, prazo, política de alteração/revogação e canal para revalidar o escopo. Uma permissão para leitura ou laboratório não será entendida como permissão para escrita ou publicação.
>
> Atenciosamente, [responsável autorizado pelo projeto]

**Tratamento da consulta.** Só o responsável humano, após autorização específica, escolhe um canal oficial e decide se envia a minuta. Não anexar repositório, telas, relatórios, logs, segredos ou qualquer dado de instalação. Se a leitura dos termos exigir sessão autenticada, solicitar autorização **para essa leitura**; não reutilizar uma sessão existente. Nenhum contato ou leitura de termos da plataforma fez parte deste trabalho.

No registro privado, guardar `data / origem oficial / versão dos termos / seção e excerto mínimo / pergunta / resposta literal ou referência / abrangência e validade / responsável pela interpretação / decisão`. Uma linha por assunto: API, automação da interface, leitura, escrita/reversão, laboratório, uso interno, entrega privada, publicação do adaptador, documentação e marca. Usar «permitido com condições», «vedado» ou «não esclarecido»; registrar condições e a evidência que as satisfaz. Resposta parcial só vale para a linha respondida. **Silêncio, credencial existente ou capacidade técnica não são anuência.** Se vedado ou inconclusivo, manter a capacidade real fora do produto e excluir ativos não liberados; a alternativa núcleo + contrato + simulador ainda depende de seus próprios gates de distribuição. Ver [ADR-0007](adr/0007-interface-home-manager.md) e [OPEN-SOURCE](OPEN-SOURCE.md).

## 3. LAB-01 — ficha de autorização escrita (não concedida)

**Preencher e assinar fora do repositório.** Um projeto de cliente, mesmo desocupado, não é laboratório. A homologação da CLI em notebook com fixtures não é homologação da plataforma. O titular disponibiliza **somente** uma bancada/demonstração separada; a equipe local pode interromper o ensaio. Não iniciar se faltar algum campo obrigatório, se houver ligação com produção ou se o escopo de LEGAL-01 não permitir a finalidade.

| Campo obrigatório | Registro privado a preencher |
| --- | --- |
| Termo e alvo | ID do termo ___; titular e prova de autoridade sobre a bancada ___; identificador inequívoco do único alvo ___; versão da interface ___; prova de segregação, ausência de dados de cliente e de cargas físicas ativas ___ |
| Pessoas e janela | Responsável técnico ___; operador designado ___; equipe presencial e pessoa com autoridade de parada ___; início, fim e fuso ___; canal humano para interrupção/revogação ___ |
| Escopo **de leitura** | Objetos/campos mínimos autorizados (por exemplo, identificadores sintéticos de módulos/entradas e eventos configurados) ___; consultas e volume máximos ___; referência manual de comparação ___; exclusões explícitas ___ |
| Acesso e evidência | Método de acesso permitido ___; identidade isolada e permissões mínimas verificadas ___; referência a LEGAL-01 e testes do broker ___; destino privado, responsáveis pelo acesso, retenção e descarte ___ |
| Aceite | «Autorizo exclusivamente as leituras listadas, neste alvo e nesta janela. Não autorizo escrita, reversão, acionamento nem transferência de dados a modelos externos.» Titular ___; operador ciente ___; data/assinaturas ou referência verificável ___ |

**Primeiro ensaio futuro — BL-307 / Gate D.** Exigir conector e isolamento já qualificados em simulador, escopo jurídico compatível, alvo e janela confirmados antes de abrir sessão. Conferir inventário/snapshot contra a referência manual; preservar revisão, escopo, horário e trilha de auditoria que permita verificar **zero escritas**. Reprovar em caso de efeito inesperado ou falta de evidência; não preencher lacunas com uma repetição fora da janela. Não coletar páginas integrais, segredos ou dados de terceiros. No relatório versionável, apenas referência opaca, resumo sanitizado, limites e veredito; assinaturas, identificadores e evidência bruta ficam privados.

**Aditivo separado — somente se vier a ser necessário para BL-409 / Gate E.** Nunca assinar por inferência a partir da ficha de leitura. Registrar: autorização específica do titular **para a escrita** ___ e **para a reversão** ___; operador e equipe presentes ___; janela/fuso própria para execução **e** reversão ___; alvo, parâmetros e lista positiva de eventos ___; snapshot íntegro de partida ___; plano canônico, hash e limite de operações ___; plano de reversão, responsável, prazo e critério de equivalência com o estado anterior ___; assinatura/data/validade/revogação ___. Sem tempo ou autoridade para reversão segura, **não iniciar a escrita**.

Condições adicionais: aceite do ensaio de leitura; gates técnicos de escrita e isolamento, incluindo aprovação humana fora do chat para cada plano, precondições, lock com fencing, ledger persistente, releitura e comparação dentro e fora do escopo ([ADR-0014](adr/0014-aprovacao-fora-do-chat.md), [ADR-0015](adr/0015-nucleo-compartilhado-local-first.md)). O critério de BL-409 é leitura + execução autorizada de pelo menos 10 operações + reversão completa, com comparação ao snapshot e evidência privada ([PRODUCT §6.4, item 5](PRODUCT.md)). **Não ampliar um termo menor para atingir essa contagem.** O aditivo administrativo não substitui a aprovação técnica do plano de execução nem a do plano de reversão. Não há executor real na V0.

**Parar** se houver alvo/versão divergente, dado não previsto, efeito físico, alteração fora do escopo, perda de auditoria, revogação, fim da janela, ausência da equipe ou impossibilidade de verificar/restabelecer estado. Suspender novas operações, preservar evidência mínima, comunicar ao responsável pelo canal humano pactuado; reversão só dentro de seu próprio plano e autorização válidos. Nunca improvisar restauração, reset ou teste de acionamento. Fechamento: registrar comparação final, zero efeitos físicos ou divergência, resultado por etapa, revogação do acesso e descarte no prazo acordado. Nenhuma etapa real foi executada.

## 4. O que efetivamente compõe a V0

**Base:** Git `b40dffbeb88deb5cf6c8cacbd11e0bdc422933c8`, pacote `hermes-homemanager` `0.0.1.dev0`. Os insumos do instalador eram idênticos aos do candidato `6876f9afa338a7aa4388fa1c23c3187097745fb1`. Em Linux x86-64, a partir dos arquivos do Git, o instalador do produto foi executado com as wheels locais, **sem rede**, em dois prefixos descartáveis. As tabelas descrevem os bytes dessas instalações, não distribuições em outras ABIs ou mudanças posteriores da branch.

| Superfície | O que o destinatário recebe ou usa | Limite da inferência |
| --- | --- | --- |
| Checkout privado | Código, skill em Markdown, docs, fixtures sintéticas JSON/CSV, schemas, instalador, harness/testes e referências a ferramentas/locks. 137 caminhos rastreados na revisão; nenhuma wheel, fonte tipográfica, imagem ou PDF como arquivo | O Git não embute o ambiente Python nem os agentes. Sanitização e histórico privado de push não provam titularidade ou permissão de redistribuição |
| Wheel próprio, construído localmente | Pacote `hermes_homemanager/`: **28 `.py`, `py.typed`, `preview_data/system-a-keypads.json` e `preview_data/system-a-topology.csv`**; metadados do projeto incluindo descrição derivada do README e entry point `homemanager-ai` | Os 31 arquivos instalados sob o pacote bateram byte a byte com a lista `PACKAGE_FILES` e o Git. Skill, docs separadas, testes, schemas exportados e wheels de terceiros não são módulos vendorizados no wheel. `License`, `License-Expression` e `License-File` do projeto ausentes nas duas instalações |
| Prefixo instalado | Wrapper da CLI, venv com cópia do executável do Python base, wheel próprio instalado + **5** distribuições de runtime, uma cópia da skill na geração e links de diretório opcionais para Codex/Claude/Hermes. Mesmo SHA-256 da skill nas duas instalações e em todos os links: `9b73a6d237ada67500761cbdb9534088d6108bcb4ef5fae293ba831242ae15c1` | Nem cliente de agente, modelo, navegador, broker real, `pip` ou backend de build foram instalados como pacotes de runtime. O prefixo depende do Python base e contém recibo/metadados locais: **não é tarball portátil para redistribuir** |
| Instalação por checkout + download | Operador fornece CPython com `venv`/`ensurepip`; instalador obtém as wheels fixadas e constrói o pacote | Baixar para a própria instalação não equivale a o projeto redistribuir os binários. O pip de bootstrap vem do interpretador, não do pin de CI |
| Entrega hipotética de wheelhouse offline | Uma wheel por pin e ABI: **5 de runtime + 6 de build**, não apenas o que sobra no prefixo. `pydantic-core` é binária e difere por ABI | Se o projeto passar a fornecer o conjunto, avaliar **as 11 wheels** e componentes nelas embutidos, avisos/textos e eventual oferta de fontes antes do envio. Se oferecer imagem, prefixo ou Python, inventariar também SO, interpretador, bootstrap e conteúdo dessa imagem. Nenhum desses canais foi liberado |
| Desenvolvimento/CI | Cada lock tem 54 pins: 11 utilizados pelo instalador e **43 somente no lock de desenvolvimento em relação à seleção do instalador**, incluindo `pip==26.3`. `pytest`, `pytest-cov`, Hypothesis, Ruff, mypy, Bandit, pip-audit e pip-licenses não são necessários ao usuário da V0. Gitleaks 8.28.0, Actions e harness Hermes são ferramentas externas à geração instalada | Versões, hashes e fechamentos completos: [lock 3.12](../requirements/dev-py312.lock), [lock 3.14](../requirements/dev-py314.lock), [tools.lock](../scripts/tools.lock), [CI](../scripts/ci.sh) e [workflow](../.github/workflows/ci.yml). `pip-licenses` do venv de CI não é inventário do produto final |

### Amostra auditada: todas as wheels usadas pelo instalador, não apenas os requisitos diretos

Mesmas versões nos dois locks. Origem: `METADATA` e arquivos em `*.dist-info/licenses/` **dentro das wheels**; nomes normalizados como no instalador. A coluna SHA-256 identifica o arquivo completo Linux x86-64, conferido contra o pin do respectivo lock. Um único digest significa que os bytes eram iguais nas duas wheelhouses. «Licença declarada» não é conclusão de que o projeto pode redistribuir o conjunto.

| Destino | Distribuição e versão | Licença declarada e arquivo observado | SHA-256 da wheel |
| --- | --- | --- | --- |
| runtime (direta) | `pydantic==2.14.4` | MIT; `LICENSE` | `653a2ad9f6d8858529c77c72717d0ea991d6c6837fe683246b2f4b2bbfc3fadc` |
| runtime | `annotated-types==0.8.0` | MIT; `LICENSE` | `f072f4d804ea359e4eaf198b1af7a8b0943881a87f31bb764f8bf219bb9419e0` |
| runtime | `pydantic-core==2.50.5` | MIT; `LICENSE` | cp312: `470bbc2495367f60d3ca849a8039e4c164701d10637e7743f4427d92651bdb6d`; cp314: `88b543705849d0c59343f97c38296dbf59eb7b3c9565bd4fe1ed638ba38da5ed` |
| runtime | `typing-extensions==4.16.0` | PSF-2.0; `LICENSE` (texto histórico composto; preservar integralmente) | `481caa481374e813c1b176ada14e97f1f67a4539ce9cfeb3f350d78d6370c2e8` |
| runtime | `typing-inspection==0.4.5` | MIT; `LICENSE` | `bc210535442b39e1bf2805e0c7a17dfd6a4ace760c84c7f7d16245d23a6b1c39` |
| build | `hatchling==1.33.0` | MIT; `LICENSE.txt` | `415290b84f464d2884303fca8974d38e7b85579069fab02a15db0828fbb1446d` |
| build | `packaging==26.4` | Apache-2.0 OR BSD-2-Clause; `LICENSE`, `LICENSE.APACHE`, `LICENSE.BSD` | `81383611a09c1bc0b08b76e0fd5829d7c6824c65b27a6aee339da133f4233ea2` |
| build | `pathspec==1.1.1` | MPL-2.0 (classificador e título do texto); `LICENSE` | `a00ce642f577bf7f473932318056212bc4f8bfdf53128c78bbd5af0b9b20b189` |
| build | `pluggy==1.7.0` | MIT (campo `License` e texto); `LICENSE` | `7dd7b0d8832ba3cb632c306926ded123429211b83641b35dc5c41ad2d34f9bec` |
| build | `tomlkit==0.15.3` | MIT; `LICENSE` | `a83ce6de3b648e68dd9b50aabadad749ba823eb58b1d026f3c0a283c4767a9c1` |
| build | `trove-classifiers==2026.9.21.13` | Apache-2.0 (classificador Apache, versão confirmada no texto); `LICENSE` | `8b1ff4f9c191b1040b71c37f1e445ab99732911e3cd91de52838453a854d7a17` |

O backend é temporário. Os cinco `LICENSE` de runtime estavam nos respectivos `dist-info/licenses/` instalados. CPython 3.12.15 e 3.14.7 trouxeram, respectivamente, pip 26.2.2 e 26.2.1 via `ensurepip`; o venv final mostrou **seis** distribuições em cada runtime (produto + cinco). Não extrapolar os hashes Linux para macOS. Em particular, metadados de `pydantic-core` não inventariam por si sós bibliotecas ligadas ao binário; antes de oferecer wheels, obter composição/proveniência de cada binário e verificar os avisos necessários. Para entrega offline, revisar também a MPL-2.0 de `pathspec`, as alternativas de `packaging` e os textos incluídos nas demais wheels. A presença de uma licença no builder não a torna a licença do produto.

### Ativos que ficam fora

A [ADR-0012](adr/0012-licenca-candidata.md) cita Heditor, Hermes, Playwright, Pillow, fontTools, PyMuPDF e as fontes Inter, Geist e JetBrains Mono no contexto de arquitetura. **Não integram o runtime ou o builder desta V0.** Detecção/link de uma skill não incorpora o agente. Também não há na seleção um SDK do fabricante nem adaptador web real. Não transformar a lista histórica de candidatos em um `NOTICE` fictício.

Para qualquer inclusão futura, distinguir criação própria comprovável, generalização técnica e cópia do original ([matriz de reuso](REUSO-CP22.md)). Exigir procedência, autor/titular, licença e permissão específica para a forma de entrega dos ícones, fontes, manuais, screenshots, catálogos, exemplos, diagramas e textos; se incertos, remover ou substituir por material próprio com origem documentada. Não portar skill operacional, arquivos de obra, capturas ou nomes de clientes. Para marca/nome, inclusive no README e nos metadados, pedir condições de uso nominativo; «independente» não é autorização de logotipo ou endosso. Se houver renderizador PDF futuro, rever sua cadeia separadamente, inclusive a alternativa AGPL/comercial de PyMuPDF citada na ADR. Não usar ausência de arquivo de fonte ou de ícone como prova da origem de todo o conteúdo textual.

### Como repetir e detectar desvio

Usar um checkout **confiável da revisão declarada**, não a árvore de trabalho em movimento. Da raiz do repositório, `git ls-tree -r --name-only b40dffbeb88deb5cf6c8cacbd11e0bdc422933c8` enumera a seleção Git; o [pyproject](../pyproject.toml) define wheel e sdist e o [instalador](../scripts/install_preview.py) define a seleção realmente usada (`PACKAGE_FILES`, `RUNTIME`, `BACKEND`, `source`, `build`). O sdist está configurado para `src/hermes_homemanager`, `README.md` e `pyproject.toml`; **não foi oferecido nem auditado como binário de release**. Rodar a [instalação offline](INSTALL-PREVIEW.md) em ambiente descartável para cada ABI, com as wheels correspondentes. Não abrir agente ou perfil existente. O ensaio desta ficha usou os três links opcionais e namespace Linux sem rede.

Após `install --apply`, na raiz do checkout congelado, `P` é o prefixo e `W` o diretório físico absoluto que foi passado a `--wheelhouse`. O bloco não instala nada: lê apenas os insumos do checkout confiável, os arquivos empacotados e as distribuições desse venv. Repetir para 3.12 e 3.14 e confrontar as linhas com a tabela, não apenas o código de saída.

```bash
"$P/current/venv/bin/python" -IB - "$W" <<'PY'
import hashlib, io, runpy, sys, zipfile
from email import message_from_bytes
from importlib.metadata import distributions
from pathlib import Path

recipe = runpy.run_path('scripts/install_preview.py')
runtime = recipe['RUNTIME']
wheels = recipe['local_wheels'](Path(sys.argv[1]), recipe['locked_requirements']())
installed = {d.metadata['Name'].lower().replace('_', '-'): d for d in distributions()}
assert set(installed) == runtime | {'hermes-homemanager'}, sorted(installed)
for name, (filename, raw) in sorted(wheels.items()):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        meta, = (n for n in z.namelist() if n.endswith('.dist-info/METADATA'))
        m = message_from_bytes(z.read(meta))
        licenses = [meta.rsplit('/', 1)[0] + '/licenses/' + f for f in m.get_all('License-File', [])]
        assert licenses and all(f in z.namelist() for f in licenses), filename
        if name in runtime:
            assert installed[name].version == m['Version']
            assert all(installed[name].locate_file(f).read_bytes() == z.read(f) for f in licenses)
        label = m['License-Expression'] or m['License'] or [v for v in m.get_all('Classifier', []) if v.startswith('License ::')]
        print('runtime' if name in runtime else 'build', filename, hashlib.sha256(raw).hexdigest(), label, licenses)
project = installed['hermes-homemanager']
pkg = project.locate_file('hermes_homemanager')
files = set(recipe['PACKAGE_FILES'])
assert files == {str(p.relative_to(pkg)) for p in pkg.rglob('*') if p.is_file()}
assert all((pkg/f).read_bytes() == (Path('src/hermes_homemanager')/f).read_bytes() for f in files)
print(project.version, len(files), {k: project.metadata.get(k) for k in ('License', 'License-Expression', 'License-File')})
PY
```

Ao mudar SHA, dependência, manifesto, plataforma, ativo ou canal de entrega, repetir o inventário, revisar os novos bytes e vincular a nova evidência à decisão. Nem este teste nem `pip check` substituem revisão de titularidade, SBOM de release e autorização de distribuição.

## Sources

[1] https://www.apache.org/licenses/LICENSE-2.0.txt — apache
[2] https://www.gnu.org/licenses/agpl-3.0.en.html — agpl
[3] https://spdx.org/licenses/MIT.json — MIT
[4] https://spdx.org/licenses/CC-BY-4.0.json — CC-BY-4.0
