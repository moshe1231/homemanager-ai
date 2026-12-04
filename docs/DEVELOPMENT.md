# Desenvolvimento local

Este guia vale para qualquer pessoa ou agente que trabalhe no repositório. Leia os limites em SECURITY, ROADMAP e PROJECT_STATUS; AGENTS protegido permanece pendente e não é exportado.

Estado: pré-release, SP01 encerrada/Gate B aprovado; SP02 não autorizada. O pacote contém apenas o núcleo (domínio, política, auditoria, contratos e simulador).
Não há broker, plugin, adaptador web nem acesso a sistemas Home Manager reais.

## 1. Requisitos

- Linux ou macOS; Python ≥ 3.11 (qualificado em 3.12 e 3.14, conforme a ADR-0013);
- `git`; `docker` opcional, usado só pelo harness de contrato com o Hermes (BL-105/BL-106);
- nenhuma instalação global: tudo fica em `.venv-*` e `.tools/`, ambos ignorados pelo Git.

## 2. Ambiente

```bash
python3.14 -m venv .venv-314                       # ou python3.12 → .venv-312
export PIP_CACHE_DIR="$PWD/.tools/pip-cache"       # cache local do projeto
.venv-314/bin/pip install --require-hashes -r requirements/dev-py314.lock
.venv-314/bin/pip install --no-deps --no-build-isolation -e .
```

Os lockfiles (`requirements/dev-py312.lock` e `requirements/dev-py314.lock`) têm hashes e são gerados com pip-tools:

```bash
.venv-314/bin/pip install pip-tools
.venv-314/bin/pip-compile --generate-hashes --allow-unsafe --extra dev --strip-extras \
    -o requirements/dev-py314.lock pyproject.toml
```

## 3. Hooks e gate de sanitização

```bash
ln -sf ../../scripts/git-hooks/pre-commit .git/hooks/pre-commit
ln -sf ../../scripts/git-hooks/commit-msg  .git/hooks/commit-msg
export HHM_PRIVATE_DENYLIST="$PWD/scripts/sanitization-ci-denylist.txt"
python3 scripts/check_sanitization.py            # arquivos staged
python3 scripts/check_sanitization.py --all      # árvore inteira (inclui não rastreados)
python3 scripts/check_sanitization.py --history  # todo blob, mensagem e identidade do histórico
```

A supressão por anotação inline foi removida na R07. Exceção para falso positivo deve vincular arquivo, linha,
regra, digest SHA-256 do match completo e justificativa exata em `scripts/sanitization-exceptions.json` (opcional);
vale para uma ocorrência, nunca linha inteira. A máscara de hashes só se aplica a opções de requisitos nos dois
lockfiles revisados; textos vizinhos continuam inspecionados. Falha de leitura/enumeração/inspeção falha fechado e
não aumenta a contagem de itens inspecionados. Diagnósticos contêm regra/contagem, não caminhos, trechos ou valores.
Binários exigem revisão por path/hash/revisor/data/motivo; UTF-8 inválido e NUL tardio também são binários.
Configuração staged vem do índice. Exceções da árvore não valem para histórico nem mensagens de commit.
Modo staged (pre-commit, SP01-R2): enumera **todas** as mudanças do índice (`git diff --cached --raw --no-renames`)
sem filtro de status. A/M/T são inspecionadas pelo objeto exato do índice (modo e id conferidos com
`git ls-files --stage`); D não tem conteúdo; qualquer outro status (U, X...) falha. Só blobs regulares 100644/100755
são inspecionáveis: link simbólico (120000), gitlink (160000), objeto ausente ou de outro tipo e entrada não
mesclada falham fechado com `inspection-error`, sem seguir links nem citar caminho. A contagem é a de objetos lidos;
"0 item(s) checked" só aparece quando o índice não tem conteúdo a inspecionar (por exemplo, só remoções).
A enumeração usa plumbing (`git diff-index --cached --ignore-submodules=none` contra HEAD ou contra a árvore vazia
somente quando `HEAD` aponta diretamente para uma branch local que o Git confirma inexistente), imune a `diff.ignoreSubmodules` e a `ignore = all` em `.gitmodules`. Todas as chamadas Git do gate usam
`GIT_NO_REPLACE_OBJECTS=1`: `refs/replace` não substitui o que é lido no índice, nos commits ou no histórico.
Mensagens são inspecionadas integralmente, incluindo linhas iniciadas por # que Git pode persistir com -F/verbatim.

No primeiro commit, o gate de desenvolvimento precisa de `git show-ref --exists` (Git 2.43+) para confirmar que
a branch ainda não existe. Sem essa opção, a inspeção para com código 2; não presume que a árvore esteja vazia.
Essa exigência não se aplica a commits com `HEAD` válido nem à instalação ou ao uso do produto pelo integrador.

AGENTS.md histórico não é exportado: atualização protegida pendente. Nenhum arquivo alternativo de instruções
foi criado para contornar a proteção. As regras normativas de segurança estão nas ADRs e nos controles qualificados.

Sem denylist o gate **falha fechado** (código 2). Fora da máquina do mantenedor, use a denylist pública
`scripts/sanitization-ci-denylist.txt`. Ela é mais fraca porque não verifica literais privados.

## 4. Ferramentas binárias fixadas

O gitleaks é um binário fixado por hash em `scripts/tools.lock` e fica em `.tools/gitleaks-<versão>/`:

```bash
read -r _ ver asset asset_sha bin_sha < <(grep '^gitleaks ' scripts/tools.lock)
mkdir -p ".tools/gitleaks-$ver"
curl -sSfL -o "$TMPDIR/gl.tgz" "https://github.com/gitleaks/gitleaks/releases/download/v$ver/$asset"
echo "$asset_sha  $TMPDIR/gl.tgz" | sha256sum -c -
tar -xzf "$TMPDIR/gl.tgz" -C ".tools/gitleaks-$ver" gitleaks && rm "$TMPDIR/gl.tgz"
echo "$bin_sha  .tools/gitleaks-$ver/gitleaks" | sha256sum -c -
```

## 5. CI local

```bash
mkdir -p .ci-artifacts/tmp
export TMPDIR="$PWD/.ci-artifacts/tmp"
CI_REQUIRE_CLEAN_HEAD=1 scripts/ci.sh  # qualificação: HEAD limpo, 3.12/3.14, instalação não editável
scripts/ci.sh --py 3.14        # uma versão
scripts/ci.sh --offline        # sem pip-audit (que consulta a base pública de vulnerabilidades)
```

Ordem dos passos:

1. sanitização em `--all` e `--history`;
2. gitleaks no histórico e na árvore versionável;
3. higiene (artefatos, caches e ferramentas fora do Git);
4. venv novo por versão a partir do lockfile;
5. ruff, `mypy --strict`, pytest com cobertura de ramos (política ≥ 95%);
6. bandit, pip-audit e licenças.

Os artefatos ficam em `.ci-artifacts/`, que é ignorado pelo Git. Não edite arquivos nem faça commits durante a CI.
O resumo registra `TESTED_HEAD` e digest do diff; alterações durante a execução fazem o job falhar. A CI compara
vetores canônicos Unicode e digests de plano/escopo/snapshot/identidade/schemas entre runtimes e verifica importação
não editável em `site-packages`. `CI_REQUIRE_CLEAN_HEAD=1` exige uma revisão comprometida no início.

O pip-audit envia ao serviço público só os nomes e as versões dos pacotes do lockfile. Nenhum conteúdo do projeto
sai da máquina. "Sem achados novos" no histórico **não** significa que o histórico está apto à publicação (BL-804).

Desde o CP22 o workflow aceita PRs e execução manual, usa o SHA exato da fonte, runner hospedado sem segredos corporativos e não envia artefatos. Para cada PR, conferir a base e comparar `headRefOid` com o SHA da execução verde. Em PRs empilhados, o check adicional `integration` exercita o resultado proposto da mesclagem, sem realizar merge. Revalidar após mudança de base; na decisão humana, conferir também o HEAD atual da base (uma base que avançou pode exigir novo run). Sem obrigatoriedade no servidor, isso é um procedimento humano, não garantia contra bypass.

No checkout do mantenedor, instalar o hook versionado `scripts/git-hooks/pre-push` em `.git/hooks/pre-push` (link relativo, sem sobrescrever hook existente). Fixar o destino validado com `git config --local homemanager.privateRepository DONO/REPO` (substituir pelo repositório privado autorizado, não inferir de um push). O hook exige `gh` no PATH e lê somente metadados do repositório. Sem confirmação positiva de privado não há push. Não instalar hooks Git nem `gh` como requisito do produto. Antes de enviar, executar scanner da árvore/histórico e Gitleaks, revisar conteúdo e abrir PR; não usar `--no-verify`, push em main, force-push ou aprovação humana simulada. Sem CODEOWNERS fictício. Sem merge automático.

## 6. Contrato com o Hermes (BL-105/BL-106)

```bash
export TMPDIR="$PWD/.ci-artifacts/tmp"
scripts/hermes_contract.sh all  # alvos: bl104, bl105, bl106, all; qualquer outro falha
```

O comando roda o Hermes Agent instalado na máquina dentro de um contêiner descartável:

- sem rede (`--network none`), com `--read-only`, `--cap-drop ALL` e `no-new-privileges`;
- com o código do Hermes e o runtime Python montados **somente leitura**;
- com um `HERMES_HOME` temporário criado e removido pelo próprio teste.

O comando nunca usa o `~/.hermes` real, profiles, bots, gateways, vault ou navegador. O modelo é um servidor
local roteirizado e as identidades e códigos são sintéticos. Cada execução gera um ID e diretório novos em
`.ci-artifacts/hermes-contract/run.*/`; o manifesto inclui os digests de todos os JSONs esperados. Ausência de resultado,
JSON inválido, proveniência antiga, arquivo inesperado ou cópia interrompida fazem falhar. `spikes/results/` é evidência
histórica, nunca entrada de um teste novo. As evidências originais são privadas; reexecute os contratos para gerar novas evidências sintéticas.

## 7. Estrutura

```
src/hermes_homemanager/
    domain/       canonical.py (JSON canônico e hash), system.py, snapshot.py, plan.py, approval.py,
                  execution.py (ledger, lease, reversão), locks.py (Lock Manager de referência), schemas.py
    policy/       catalog.py (catálogo fechado), grants.py (níveis), decide.py (decisão pura)
    audit/        log.py (append-only, encadeado, campos permitidos)
    connector/    port.py (ConnectorPort), simulator.py (simulador com contador de efeitos físicos)
    fixtures/     gerador determinístico de sistemas sintéticos
schemas/          JSON Schema v1 dos contratos (gerados; teste garante que estão atualizados)
fixtures/synthetic/  sistemas, topologias e personalizações fictícios (README descreve os erros intencionais)
tests/            unit/ contract/ security/ hermes_contract/
spikes/           harness e relatórios BL-104 e BL-106
```

## 8. Regras que os testes impõem

- Nenhum teste acessa rede ou sistema real: um fixture bloqueia sockets, exceto nos testes marcados `hermes`.
- O contador de efeitos físicos do simulador precisa terminar em zero em todo teste que o usa.
- Os arquivos em `schemas/` e `fixtures/synthetic/systems/` têm de ser idênticos aos gerados. Regenere com
  `scripts/export_schemas.py` e `scripts/export_fixtures.py`.
- Qualquer mudança no Policy Engine, na auditoria ou no hash canônico exige revisão de segurança (AGENTS.md §6).

## Hooks na exportação

Sem HHM_PRIVATE_DENYLIST, os hooks usam a lista pública revisada deste repositório. Um override
privado explícito não é substituído em caso de arquivo ausente: a execução falha fechado. Para
verificação complementar do mantenedor, exporte um caminho absoluto privado e reexecute --all/--history.
O scanner em si permanece byte-idêntico; exige fonte explícita de regras e não recebe fallback novo.
