#!/usr/bin/env bash
# Local CI for hermes-homemanager (BL-102, ROADMAP §5.6).
#
#   scripts/ci.sh                 # Python 3.12 and 3.14, fresh venvs
#   scripts/ci.sh --py 3.14       # one version
#   scripts/ci.sh --offline       # skip steps that query public package indexes (pip-audit)
#
# Every Python step runs in a throw-away venv created under $TMPDIR from the hashed lockfile;
# the package is installed non-editable (what users get). Nothing is installed globally:
# pip uses a project-local cache (.tools/pip-cache) and gitleaks is a pinned binary in .tools/.
# The Hermes contract job is separate: scripts/hermes_contract.sh.
#
# Sanitization uses the private denylist when HHM_PRIVATE_DENYLIST points to it; otherwise the
# public CI denylist (weaker; reported as such). "No new findings" is NOT a certification that
# the history is fit for publication (BL-804).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PYS=("3.12" "3.14")
OFFLINE=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --py) PYS=("$2"); shift 2 ;;
    --offline) OFFLINE=1; shift ;;
    -h|--help) sed -n '2,16p' "$0"; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done

export PIP_CACHE_DIR="$ROOT/.tools/pip-cache"
export PIP_DISABLE_PIP_VERSION_CHECK=1
export PYTHONDONTWRITEBYTECODE=1
ART="$ROOT/.ci-artifacts"
mkdir -p "$ART" "$PIP_CACHE_DIR"
SUMMARY="$ART/summary.txt"
: > "$SUMMARY"

step() { printf '\n==> %s\n' "$*"; }
ok() { printf 'PASS  %s\n' "$*" | tee -a "$SUMMARY"; }
skip() { printf 'SKIP  %s\n' "$*" | tee -a "$SUMMARY"; }
fail() { printf 'FAIL  %s\n' "$*" | tee -a "$SUMMARY"; exit 1; }

find_python() {
  local v="$1" c
  for c in "python$v" "$HOME/.local/bin/python$v" "/usr/bin/python$v"; do
    if command -v "$c" >/dev/null 2>&1; then command -v "$c"; return 0; fi
  done
  return 1
}

# Bind every result to an exact revision/tree; the caller must stop editing before this job.
TESTED_HEAD="$(git rev-parse HEAD)"
TESTED_TREE="$(git diff --binary HEAD | sha256sum | cut -d' ' -f1)"
printf 'TESTED_HEAD=%s\nTRACKED_DIFF_SHA256=%s\n' "$TESTED_HEAD" "$TESTED_TREE" | tee -a "$SUMMARY"
if [[ "${CI_REQUIRE_CLEAN_HEAD:-0}" == 1 && -n "$(git status --porcelain)" ]]; then
  fail "qualification requires a clean committed HEAD"
fi

# ---- 1. sanitization ---------------------------------------------------------------------
step "1. sanitization gate (--all, --history)"
if [[ -n "${HHM_PRIVATE_DENYLIST:-}" ]]; then
  [[ -f "$HHM_PRIVATE_DENYLIST" && -r "$HHM_PRIVATE_DENYLIST" ]] || fail "explicit private denylist unavailable"
  # The private dictionary is complementary, not a superset of the public rules.
  HHM_PRIVATE_DENYLIST="$ROOT/scripts/sanitization-ci-denylist.txt" python3 scripts/check_sanitization.py --all || fail "public tree sanitization"
  HHM_PRIVATE_DENYLIST="$ROOT/scripts/sanitization-ci-denylist.txt" python3 scripts/check_sanitization.py --history || fail "public history sanitization"
  DENY_MODE="private + ci-public"
else
  export HHM_PRIVATE_DENYLIST="$ROOT/scripts/sanitization-ci-denylist.txt"
  DENY_MODE="ci-public (weaker: private literals NOT checked)"
fi
echo "denylist mode: $DENY_MODE"
python3 scripts/check_sanitization.py --all || fail "sanitization --all"
python3 scripts/check_sanitization.py --history | tail -n 3 || fail "sanitization --history"
python3 scripts/check_sanitization.py --history >/dev/null || fail "sanitization --history"
ok "sanitization --all/--history (denylist: $DENY_MODE; no new findings != fit for publication)"

# ---- 2. gitleaks ---------------------------------------------------------------------------
step "2. gitleaks (pinned binary, full history + versionable tree)"
read -r _ GL_VER _ _ GL_BIN_SHA < <(grep '^gitleaks ' scripts/tools.lock)
GL="$ROOT/.tools/gitleaks-$GL_VER/gitleaks"
if [[ ! -x "$GL" ]]; then
  fail "gitleaks $GL_VER missing at $GL (see docs/DEVELOPMENT.md to fetch and verify it)"
fi
echo "$GL_BIN_SHA  $GL" | sha256sum -c --quiet - || fail "gitleaks binary hash mismatch"
"$GL" git --no-banner --redact=100 --log-opts="--all" -f json -r "$ART/gitleaks-history.json" . \
  || fail "gitleaks history"
TREE="$(mktemp -d)"
trap 'rm -rf "$TREE"' EXIT
git ls-files -co --exclude-standard -z | while IFS= read -r -d '' f; do
  [[ -f "$f" ]] || continue
  mkdir -p "$TREE/$(dirname "$f")" && cp -p "$f" "$TREE/$f"
done
"$GL" dir --no-banner --redact=100 -f json -r "$ART/gitleaks-tree.json" "$TREE" || fail "gitleaks tree"
ok "gitleaks $GL_VER: history and versionable tree without leaks"

# ---- 3. repository hygiene -------------------------------------------------------------------
step "3. repository hygiene (no test artefacts, caches or tools versioned)"
if git ls-files -co --exclude-standard | grep -E '(^|/)(__pycache__|\.pytest_cache|\.mypy_cache|\.ruff_cache|\.hypothesis|\.venv[^/]*|\.tools|\.ci-artifacts)(/|$)|\.pyc$|^\.coverage|coverage\.xml$'; then
  fail "test artefacts or caches would be versioned"
fi
git status --porcelain --ignored | grep '^!!' > "$ART/ignored.txt" || true
ok "hygiene: $(wc -l < "$ART/ignored.txt") ignored path(s), none versionable (list in .ci-artifacts/ignored.txt)"

# ---- 4..6 per Python version ---------------------------------------------------------------
for V in "${PYS[@]}"; do
  PY="$(find_python "$V")" || fail "python$V not found"
  TAG="py${V/./}"
  LOCK="requirements/dev-$TAG.lock"
  [[ -f "$LOCK" ]] || fail "lockfile $LOCK missing"
  VENV="$(mktemp -d)/venv-$TAG"
  step "4. [$TAG] fresh venv ($("$PY" --version)) from $LOCK"
  "$PY" -m venv "$VENV"
  "$VENV/bin/python" -m pip install -q --require-hashes -r "$LOCK"
  "$VENV/bin/python" -m pip install -q --no-deps --no-build-isolation "$ROOT"
  VP="$VENV/bin"

  step "5. [$TAG] lint, types, tests"
  WHEELS="${PREVIEW_TEST_WHEELHOUSE:-$ART/wheels-$TAG}"
  if [[ -z "${PREVIEW_TEST_WHEELHOUSE:-}" ]]; then
    mkdir -p "$WHEELS"
    "$VP/python" -IB scripts/install_preview.py requirements > "$ART/preview-pins-$TAG.txt"
    "$VP/python" -m pip download --only-binary=:all: --require-hashes -r "$ART/preview-pins-$TAG.txt" -d "$WHEELS"
  fi
  LINT=(src tests spikes scripts/install_preview.py scripts/install_skill.py skills/homemanager-ai/scripts/field_report.py scripts/export_fixtures.py scripts/export_schemas.py scripts/contract_vectors.py)
  "$VP/ruff" check "${LINT[@]}" || fail "[$TAG] ruff check"
  "$VP/ruff" format --check "${LINT[@]}" || fail "[$TAG] ruff format"
  "$VP/mypy" || fail "[$TAG] mypy --strict"
  rm -f "$ART/.coverage-$TAG"
  PREVIEW_TEST_WHEELHOUSE="$WHEELS" COVERAGE_FILE="$ART/.coverage-$TAG" "$VP/python" -m pytest -q -p no:cacheprovider -m "not hermes" \
    --cov=hermes_homemanager --cov-branch --cov-report= --junitxml="$ART/pytest-$TAG.xml" || fail "[$TAG] pytest"
  COVERAGE_FILE="$ART/.coverage-$TAG" "$VP/coverage" report --include='*/hermes_homemanager/policy/*' \
    --fail-under=95 | tee "$ART/coverage-policy-$TAG.txt" || fail "[$TAG] policy branch coverage < 95%"
  COVERAGE_FILE="$ART/.coverage-$TAG" "$VP/coverage" report > "$ART/coverage-$TAG.txt"
  COVERAGE_FILE="$ART/.coverage-$TAG" "$VP/coverage" json -o "$ART/coverage-$TAG.json"
  "$VP/python" scripts/contract_vectors.py > "$ART/contract-vectors-$TAG.json"
  "$VP/python" -c 'import hermes_homemanager as h,sys; assert "site-packages" in h.__file__, h.__file__; print(sys.version)' \
    > "$ART/runtime-$TAG.txt"
  ok "[$TAG] ruff, mypy --strict, pytest; policy coverage $(tail -n1 "$ART/coverage-policy-$TAG.txt" | awk '{print $NF}'); total $(tail -n1 "$ART/coverage-$TAG.txt" | awk '{print $NF}')"

  step "6. [$TAG] static security, vulnerabilities, licenses"
  "$VP/bandit" -q -r src -c pyproject.toml -f txt -o "$ART/bandit-$TAG.txt" || { cat "$ART/bandit-$TAG.txt"; fail "[$TAG] bandit"; }
  grep -rn "nosec" src > "$ART/nosec-$TAG.txt" || true
  ok "[$TAG] bandit: no issues ($(wc -l < "$ART/nosec-$TAG.txt") justified line-level nosec, listed in .ci-artifacts)"
  if [[ "$OFFLINE" == 1 ]]; then
    skip "[$TAG] pip-audit (--offline)"
  else
    # Sends only package names and versions from the lockfile to the public advisory service.
    "$VP/pip-audit" -r "$LOCK" --require-hashes --disable-pip --progress-spinner off \
      > "$ART/pip-audit-$TAG.txt" 2>&1 || { cat "$ART/pip-audit-$TAG.txt"; fail "[$TAG] pip-audit"; }
    ok "[$TAG] pip-audit: no known vulnerabilities in $LOCK"
  fi
  "$VP/pip-licenses" --from=mixed --format=plain-vertical --with-system > "$ART/licenses-$TAG.txt"
  "$VP/pip-licenses" --from=mixed --partial-match --fail-on="GPL;AGPL;SSPL;Commons Clause" \
    --ignore-packages hermes-homemanager > /dev/null || fail "[$TAG] copyleft license in dependencies"
  ok "[$TAG] licenses: no GPL/AGPL/SSPL in the dependency set"
  rm -rf "$(dirname "$VENV")"
done

if [[ ${#PYS[@]} -gt 1 ]]; then
  cmp "$ART/contract-vectors-py312.json" "$ART/contract-vectors-py314.json" || fail "cross-runtime contract vectors differ"
  ok "cross-runtime Unicode, plan, scope, snapshot, identity and schemas identical"
fi
[[ "$(git rev-parse HEAD)" == "$TESTED_HEAD" ]] || fail "HEAD changed during CI"
[[ "$(git diff --binary HEAD | sha256sum | cut -d' ' -f1)" == "$TESTED_TREE" ]] || fail "tracked files changed during CI"
printf '\nCI OK\n' | tee -a "$SUMMARY"
