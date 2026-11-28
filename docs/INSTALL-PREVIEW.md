# Instalar a prévia V0 sem tocar nos perfis de agentes

A CLI `homemanager-ai` funciona **sem agente, conta ou LLM**. A instalação cria um único ambiente Python no prefixo escolhido. Codex, Claude Code e Hermes recebem apenas um caminho de descoberta para os mesmos bytes de `skills/homemanager-ai/SKILL.md`. Não instala agentes, não roda seus binários, não procura credenciais e não edita `PATH`, inicialização do shell nem configuração de usuário. Os exemplos usam somente o projeto sintético `system-a`.

## Linux limpo: da prévia ao primeiro relatório

Pré-requisitos: checkout confiável e completo (incluindo a skill e o entry point no `pyproject.toml`), Linux, usuário **não root**, CPython 3.12 ou 3.14 com `venv` e `ensurepip`, filesystem local com `flock`, links simbólicos e rename atômico. Para obter as dependências, use PyPI **ou** um diretório local de wheels compatíveis (abaixo). Não é preciso instalar pytest, Docker ou um compilador. Não use `sudo` nem prefixo compartilhado. Escolha um diretório pai particular e um caminho cujos ancestrais não possam ser renomeados por pessoas não confiáveis. O instalador valida a cadeia física inteira, não apenas o pai imediato: donos aceitos são o usuário e root; escrita de grupo **também é compartilhada**. Acima do pai particular admite diretório sticky de root (como `/tmp`) com o próximo componente já existente e de dono confiável. Não siga links no caminho do prefixo. ACLs padrão herdáveis nos diretórios onde o instalador cria filhos também são recusadas; no macOS experimental, a única exceção para ACL estendida é uma entrada explícita `group:everyone deny delete`, sem outros direitos, entradas ou herança, no pai validado ou em um ancestral. Ela impede apagar o próprio diretório; não concede escrita e não substitui os controles de dono, modo ou links. Nos descendentes gerenciados, inclusive nas releases, ACLs estendidas continuam recusadas. Se a listagem não puder ser verificada, o instalador para; não remova ACLs para contornar a recusa. O destino não pode sobrepor um perfil configurado nem o destino físico de um alias de perfil. A verificação usa metadados dos diretórios, não o conteúdo dos perfis. Mantenha o interpretador base instalado: o venv é criado com seu executável resolvido, mesmo quando a chamada usa um apelido curto.

No Bash, a partir da raiz do checkout, use uma sessão descartável. Para testar 3.14, troque apenas `python3.12` por `python3.14` e comece com outro `LAB`.

```bash
set -eu
umask 077
REPO=$(pwd -P)
PY=$(command -v python3.12)
test -f "$REPO/skills/homemanager-ai/SKILL.md"
# Para este laboratório o checkout inteiro deve ter ancestrais seguros.
# Em um checkout compartilhado, use outro pai particular seguro para LAB.
mkdir -p "$REPO/.ci-artifacts"
LAB=$(mktemp -d "$REPO/.ci-artifacts/preview.XXXXXXXX")
P="$LAB/install"
mkdir -m 700 "$LAB/home" "$LAB/tmp"
clean() { env -i HOME="$LAB/home" TMPDIR="$LAB/tmp" PATH="$PATH" PIP_CONFIG_FILE=/dev/null PIP_NO_INPUT=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 "$@"; }
installer() { clean "$PY" -IB "$REPO/scripts/install_preview.py" "$@"; }
installer detect
agents=(--agent codex --agent claude --agent hermes)
installer install --prefix "$P" "${agents[@]}" --dry-run
test ! -e "$P"
installer install --prefix "$P" "${agents[@]}" --apply
clean "$P/current/bin/homemanager-ai" doctor --json
clean "$P/current/bin/homemanager-ai" report --json
```

Espere `ok: true` e `physical_effects: 0` nos objetos JSON. Em uso normal, escolha um prefixo novo sob um diretório particular seu, em vez do prefixo descartável. Use o executável absoluto ou adicione `"$P/current/bin"` ao `PATH` **apenas da sessão**. Não mova um prefixo instalado. A detecção verifica somente nomes executáveis nos diretórios absolutos de `PATH`; não executa nem mesmo `--version`. Binário detectado não significa agente autenticado, compatível ou selecionado. Não há seleção automática.

### Selecionar e verificar os adaptadores isolados

| Seleção (repetível) | Caminho criado sob `$P` | Onde trabalhar |
|---|---|---|
| `--agent standalone` | `current/bin/homemanager-ai`, sem skill de agente | qualquer diretório |
| `--agent codex` | `workspace/.agents/skills/homemanager-ai/SKILL.md` | workspace dedicado `$P/workspace` |
| `--agent claude` | `workspace/.claude/skills/homemanager-ai/SKILL.md` | o mesmo workspace de projeto |
| `--agent hermes` | `hermes-home/skills/homemanager-ai/SKILL.md` | **`HERMES_HOME=$P/hermes-home`**, não o perfil ativo |

O link em cada adaptador é **o diretório `homemanager-ai`**, não o arquivo `SKILL.md`: ele aponta para `current/skills/homemanager-ai`, que contém somente o `SKILL.md` regular da geração. Assim o scanner não recebe o venv nem o restante da release. A revisão com Codex 0.172 distinguiu esse layout do link de arquivo, que não foi descoberto. O instalador não substitui diretórios de skills existentes nem mexe nas skills vizinhas.

Na primeira instalação, omitir `--agent` instala só a CLI. Depois, omitir preserva a seleção; fornecer `--agent` define o **conjunto completo** pretendido. Exemplo para trocar de três agentes para Codex + Hermes sem reconstruir o núcleo:

```bash
installer update --prefix "$P" --agent codex --agent hermes --dry-run
# Acrescente --apply no lugar de --dry-run somente se quiser fazer essa troca.
```

Para qualificar os três caminhos sem abrir um cliente, obter token ou enviar prompt, ainda com a seleção inicial:

```bash
(
  cd "$P/workspace"
  export PATH="$P/current/bin:$PATH" HOME="$LAB/home"
  export CODEX_HOME="$LAB/codex-home" CLAUDE_CONFIG_DIR="$LAB/claude-config" HERMES_HOME="$P/hermes-home"
  cmp "$REPO/skills/homemanager-ai/SKILL.md" .agents/skills/homemanager-ai/SKILL.md
  cmp "$REPO/skills/homemanager-ai/SKILL.md" .claude/skills/homemanager-ai/SKILL.md
  cmp "$REPO/skills/homemanager-ai/SKILL.md" "$HERMES_HOME/skills/homemanager-ai/SKILL.md"
  homemanager-ai report --json
)
```

Isso verifica o **layout instalado**, não a descoberta por uma versão específica do cliente nem o comportamento de um modelo. Para homologar um cliente futuramente, use conta de SO descartável, sem chaveiros ou sessões existentes, nesse workspace e com esses homes. Anote a versão, verifique a descoberta nativa da skill e a chamada à CLI sintética; pare se pedir login, autorização de provedor ou importação de perfil. Um workspace ou `HERMES_HOME` separado **não** é uma sandbox do agente.

## Wheels verificadas; instalação offline

Apenas a obtenção inicial das wheels requer rede. No computador de preparo, com o mesmo SO, arquitetura, ABI e versão de Python do destino, use o bloco de preparação acima até a definição de `installer`. Não copie o venv de outra máquina.

```bash
installer requirements > "$LAB/preview-pins.txt"
clean "$PY" -IB -m venv "$LAB/fetch"
mkdir "$LAB/wheels"
clean "$LAB/fetch/bin/python" -IB -m pip download --index-url https://pypi.org/simple \
  --only-binary=:all: --require-hashes -r "$LAB/preview-pins.txt" -d "$LAB/wheels"
# No destino: checkout íntegro + wheels previamente obtidas; nenhum índice alternativo.
P="$LAB/offline"
agents=(--agent codex --agent claude --agent hermes)
installer install --prefix "$P" --wheelhouse "$LAB/wheels" "${agents[@]}" --dry-run
installer install --prefix "$P" --wheelhouse "$LAB/wheels" "${agents[@]}" --apply
clean "$P/current/bin/homemanager-ai" doctor --json
```

Prepare um diretório físico dedicado por runtime: exatamente uma wheel regular compatível por pin, sem links, subdiretórios, HTML ou wheels extras (não use o cache `dev` inteiro). Até no dry-run, o instalador confere nome, versão e SHA-256 de cada arquivo. O pip recebe URIs `file:` de cópias privadas dos bytes verificados, com `--no-index --no-deps --require-hashes`; ele não recebe `--find-links` nem resolve dependências transitivas. `pip check` verifica a completude. Wheel incompatível é erro, não motivo para tentar outro índice.

Os pins são extraídos do lock do repositório para o Python escolhido (`requirements/dev-py312.lock` ou `dev-py314.lock`), sem instalar o extra `dev`. O builder temporário instala Hatchling e suas dependências; o venv final fica com o wheel não editável do checkout, Pydantic e suas dependências, sem pip nem backend de build. O bootstrap usa o pip de `ensurepip` do interpretador. `--wheelhouse` não recorre à rede quando falta wheel ou o hash falha. Sem essa opção, só as wheels fixadas são obtidas do PyPI; o build do projeto e a CLI não precisam de índice. Nenhum desses passos usa configuração pip, `.netrc` ou cache do usuário.

## Atualizar, recuperar e desinstalar

Feche os clientes e termine chamadas à CLI antes de alterar a instalação. Faça a atualização a partir da revisão confiável pretendida. O pré-voo confere o recibo, tipo e destino dos links, e o conteúdo/modos da geração instalada. Mudanças nos insumos do pacote, da skill, do instalador ou do interpretador constroem nova geração privada antes da troca de `current`. Um prefixo/link alheio não é adotado mesmo que aponte para o lugar esperado. Use `--dry-run` (padrão) antes de cada `--apply`.

```bash
installer update --prefix "$P" --wheelhouse "$LAB/wheels" --dry-run
installer update --prefix "$P" --wheelhouse "$LAB/wheels" --apply
# Sem mudança: "No changes.". Após interrupção de publicação:
installer recover --prefix "$P" --dry-run
installer recover --prefix "$P" --apply
clean "$P/current/bin/homemanager-ai" doctor --json
installer uninstall --prefix "$P" --dry-run
installer uninstall --prefix "$P" --apply
installer uninstall --prefix "$P" --apply  # nada a remover
```

**Sem primeiro recibo válido:** se o prefixo estiver ausente ou vazio, repita `install`. Se a criação do recibo deixou um temporário ou qualquer outro conteúdo, `recover` recusa o prefixo não vazio; não há prova de propriedade. Não renomeie o temporário para recibo nem apague a pasta. Deixe-a intacta, escolha `P="$LAB/install-novo"` (nome ainda inexistente) e faça `install --dry-run` e depois `--apply` com as opções originais.

**Prévia anterior (link de arquivo):** o recibo sem versão de layout é recusado inclusive por `recover` e `uninstall`. Não edite o recibo e não converta os links à mão. Preserve o prefixo anterior; instale nesta revisão em outro prefixo vazio, confira a CLI e a skill e passe a usar o novo workspace. Não é necessário remover a prévia antiga.

No caminho online, omita `--wheelhouse`. Uma interrupção durante o **build** não troca a geração ativa: repita `install` ou `update`. Uma interrupção durante a **publicação** deixa o par antes/depois no recibo: `recover` completa a publicação localmente sem rebuild. Enquanto houver transação pendente, não use os adaptadores. Diretórios de build nunca publicados, restos já destacados (`.retired-*`) ou links temporários de uma interrupção não são adotados nem apagados por varredura. Inspecione-os manualmente. Recuperação de processo interrompido não é garantia contra corrupção de disco ou perda de energia.

A desinstalação remove os links registrados e a geração verificada, **não** os relatórios, as configurações, o workspace, o home de Hermes nem seus diretórios. Se encontrou edição/colisão, ela para: preserve o arquivo, mova-o manualmente para local seguro e restaure o item esperado, ou use um prefixo novo; não há `--force`. Para reinstalar após uma desinstalação que deixou diretórios ou dados, use prefixo novo. O pacote é construído de uma lista explícita de arquivos revisados; o instalador não percorre `src/` em busca de insumos. O recibo e o checkout são confiáveis sob o mesmo UID; não há defesa contra outro processo malicioso do próprio usuário que possa alterá-los. Não compartilhe o prefixo com escritores concorrentes.

## Qualificação automatizada em checkout descartável

Repita para cada Python. Com `REPO`, `PY`, `LAB`, `clean`, ambiente `fetch` e `wheels` preparados como acima, o runner de **testes** usa o lock de desenvolvimento (não é o venv do produto):

```bash
TAG=$(clean "$PY" -IB -c 'import sys; print(f"py3{sys.version_info.minor}")')
clean "$LAB/fetch/bin/python" -IB -m pip install --index-url https://pypi.org/simple \
  --require-hashes -r "$REPO/requirements/dev-$TAG.lock"
clean "$LAB/fetch/bin/python" -IB -m pip install --no-deps --no-build-isolation --no-index "$REPO"
clean env PREVIEW_TEST_WHEELHOUSE="$LAB/wheels" "$LAB/fetch/bin/python" -B -m pytest \
  -q -p no:cacheprovider tests/test_preview_install*.py
clean "$LAB/fetch/bin/ruff" check --no-cache scripts/install_preview.py tests/test_preview_install*.py
clean "$LAB/fetch/bin/ruff" format --check --no-cache scripts/install_preview.py tests/test_preview_install*.py
```

Se o checkout ficar sob um ancestral gravável pelo grupo, a recusa **fora** de um ambiente isolado é o resultado esperado. Para a prova positiva em Linux, monte o checkout privado em um namespace de montagem com ancestrais privados, os interpretadores confiáveis somente para leitura, `HOME`/`TMPDIR` descartáveis e rede desabilitada (`bwrap --unshare-net`); execute o mesmo pytest ali. Não altere permissões do host, não simule `stat` nem desative a checagem. O runner requer Git para a cópia de teste; o instalador não depende de Git.

Exemplo para Linux x86-64 com `/usr` unificado e bwrap disponível, a partir da raiz física do checkout. `VTEST` é o venv de testes e `WHEELS` contém **somente** os pins do instalador para essa ABI. Os dois podem já estar preparados. O único bind gravável é `.ci-artifacts`.

```bash
VTEST="$LAB/fetch"; WHEELS="$LAB/wheels"
BASE=$("$VTEST/bin/python" -IB -c 'from pathlib import Path; import sys; print(Path(sys._base_executable).resolve())')
LIB=$("$VTEST/bin/python" -IB -c 'from pathlib import Path; import sys; print(Path(sys.base_prefix).resolve())')
bwrap --die-with-parent --unshare-net --ro-bind /usr /usr --symlink usr/bin /bin \
  --symlink usr/lib /lib --symlink usr/lib64 /lib64 --dev /dev --proc /proc \
  --ro-bind "$LIB" "$LIB" --ro-bind "$REPO" "$REPO" --bind "$REPO/.ci-artifacts" "$REPO/.ci-artifacts" \
  --ro-bind "$VTEST" /runner --tmpfs /runner/bin --symlink "$BASE" /runner/bin/python --chdir "$REPO" \
  -- env -i HOME="$LAB/home" TMPDIR="$LAB/tmp" PATH=/usr/bin:/bin PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 \
  PREVIEW_TEST_WHEELHOUSE="$WHEELS" /runner/bin/python -B -m pytest -q -p no:cacheprovider tests/test_preview_install.py
```

Sem `PREVIEW_TEST_WHEELHOUSE`, o teste de empacotamento real é pulado; isso **não** qualifica a instalação offline. Os demais exercitam o filesystem real em diretórios descartáveis de `.ci-artifacts`, com substituição apenas do build dispendioso. O teste offline constrói o wheel do pacote em checkout de teste, executa `doctor` e `report`, muda a fonte da skill **na cópia**, atualiza e desinstala. Não inicia agentes.

O workflow [`macos-preview.yml`](../.github/workflows/macos-preview.yml) testa essa exceção em uma VM Darwin arm64 efêmera. O job cria duas ACLs reais em diretórios novos e privados: o `deny delete` deve permitir o ciclo com wheels locais; um `allow add_file` deve impedir até a criação do prefixo. Não requer acesso ao Mac do proprietário. Os testes de listagem executados em Linux cobrem a política, não substituem o resultado desse job.

## Mac M5: roteiro manual futuro, não homologado

Não usar a máquina ou conta pessoal para a primeira prova. Em uma conta de teste nova no Mac M5, sem iCloud/chaveiro importado, agent homes ou credenciais, registrar `sw_vers`, `uname -m`, `sysctl -n machdep.cpu.brand_string`, `python3.12 -VV` (ou 3.14) e revisão do checkout. Exigir `arm64` nativo; não misturar Rosetta/wheels x86. Repetir **no Mac**, em Bash e com caminho físico (`pwd -P`), os blocos Linux de preparo, aquisição de wheels, instalação offline, seleção, `cmp`, `doctor`, `report`, atualização/recuperação/desinstalação e suíte automatizada. Repetir a instalação com prefixos novos para `standalone`, `codex`, `claude` e `hermes`. Para a prova offline, desabilitar a rede após obter as dependências. Registrar falta de wheel compatível, diferenças de permissões, `flock`, links ou descoberta como falhas/pendências: não afrouxar as guardas, não usar `sudo` nem perfis existentes. Homologação por versão de agente exige a prova nativa separada acima. Este roteiro não constitui evidência de execução no macOS.

### Primeira passagem standalone no M5

Na conta descartável acima, abra `/bin/bash` na raiz de uma cópia privada confiável da revisão indicada em `PROJECT_STATUS.md`. O bloco usa Python 3.12 arm64; não instala Python nem um agente. Se qualquer verificação falhar, guarde a mensagem e pare. Não altere ACLs do Mac para fazer o teste passar.

```bash
set -euo pipefail
umask 077
REPO=$(pwd -P)
PY=$(command -v python3.12)
sw_vers; uname -m; sysctl -n machdep.cpu.brand_string; "$PY" -VV
test "$(uname -m)" = arm64
"$PY" -IB -c 'import platform, sys; assert platform.machine() == "arm64" and sys.version_info[:2] == (3, 12)'
LAB=$(mktemp -d "$HOME/hm-v0-m5.XXXXXXXX")
P="$LAB/install"
mkdir -m 700 "$LAB/home" "$LAB/tmp" "$LAB/wheels"
clean() { env -i HOME="$LAB/home" TMPDIR="$LAB/tmp" PATH="$PATH" PIP_CONFIG_FILE=/dev/null PIP_NO_INPUT=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 "$@"; }
installer() { clean "$PY" -IB "$REPO/scripts/install_preview.py" "$@"; }
installer detect
installer requirements > "$LAB/pins.txt"
clean "$PY" -IB -m venv "$LAB/fetch"
clean "$LAB/fetch/bin/python" -IB -m pip download --index-url https://pypi.org/simple --only-binary=:all: --require-hashes -r "$LAB/pins.txt" -d "$LAB/wheels"
```

Desative agora a rede da conta/máquina de teste. No mesmo Bash:

```bash
installer install --prefix "$P" --agent standalone --wheelhouse "$LAB/wheels" --dry-run
test ! -e "$P"
installer install --prefix "$P" --agent standalone --wheelhouse "$LAB/wheels" --apply
CLI="$P/current/bin/homemanager-ai"
clean "$CLI" doctor --json
clean "$CLI" inventory --project system-a --json > "$LAB/inventory.json"
clean "$CLI" analyze; clean "$CLI" plan; clean "$CLI" diff; clean "$CLI" hash
clean "$CLI" export | clean "$CLI" validate --plan - --json
clean "$CLI" report
installer update --prefix "$P" --wheelhouse "$LAB/wheels" --apply
installer recover --prefix "$P" --dry-run
installer uninstall --prefix "$P" --dry-run
installer uninstall --prefix "$P" --apply
test ! -e "$CLI"
```

Conferir `SIMULADOR`, `valid: true` na revalidação, 2 operações previstas, 64 eventos preservados, zero efeitos físicos e o mesmo hash da demonstração Linux. Um resultado diferente é uma divergência a investigar, não motivo para alterar a fixture. Mesmo se tudo passar, isso demonstra apenas a CLI nesse Mac e runtime. Para verificar descoberta dos adaptadores, use novos prefixos e as instruções da seção de seleção, sem importar perfis nem abrir uma sessão de modelo.
