#!/usr/bin/env bash
# Publish this project to its two GitHub repositories, each with the original folder layout:
#   frontend -> https://github.com/faslimpachu/everfold-frontend  (apps/web + shared package, fonts, docs)
#   backend  -> https://github.com/faslimpachu/everfold-backend   (apps/api + deploy files + shared package, fonts, docs)
#
#   bash scripts/publish-github.sh "What changed"            # both
#   bash scripts/publish-github.sh "What changed" frontend   # one
#   DRY_RUN=1 bash scripts/publish-github.sh x               # only list what each repo would contain
#
# Each repo's history lives on a local branch (split/frontend, split/backend), built from the working folder with
# a separate index, so the folder itself is never changed. .gitignore applies: .env files, databases, backups,
# node_modules and .claude/ are never included.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

MESSAGE="${1:?Give a commit message}"
ONLY="${2:-all}"
OWNER="https://github.com/faslimpachu"

COMMON=(README.md .editorconfig .gitignore .dockerignore .env.example packages/design-core assets/fonts docs
        DESIGN_SYSTEM.md DESIGN_STUDIO_ARCHITECTURE.md PRINT_SPECIFICATIONS.md PROJECT_STATUS.md
        TEMPLATE_FORMAT_SPECIFICATION.md SEO_IMPLEMENTATION.md)
FRONTEND=(package.json package-lock.json .nvmrc apps/web infrastructure/docker/web.Dockerfile)
BACKEND=(apps/api .python-version infrastructure/docker/api.Dockerfile render.yaml docker-compose.yml deploy scripts
         assets/sample-photos infrastructure/github)

publish() {
  local name="$1"; shift
  local index; index="$(git rev-parse --git-dir)/index-split-$name"
  rm -f "$index"
  export GIT_INDEX_FILE="$index"
  git read-tree --empty
  local existing=()
  for p in "$@"; do [ -e "$p" ] && existing+=("$p"); done
  git -c core.safecrlf=false add -- "${existing[@]}"
  # shell scripts are executable on the server (otherwise chmod there would block later `git pull`s)
  git ls-files -z -- '*.sh' | xargs -0 -r git update-index --chmod=+x --
  # this repo's own CI workflow and README (note + the project README)
  local ci readme
  ci=$(git hash-object -w "infrastructure/github/$name-ci.yml")
  readme=$(cat "infrastructure/github/$name-README-note.md" README.md | git hash-object -w --stdin)
  git update-index --add --cacheinfo "100644,$ci,.github/workflows/ci.yml"
  git update-index --add --cacheinfo "100644,$readme,README.md"
  local tree parent commit
  tree=$(git write-tree)
  unset GIT_INDEX_FILE
  rm -f "$index"
  if [ "${DRY_RUN:-}" = 1 ]; then git ls-tree -r --name-only "$tree" > "${TMPDIR:-/tmp}/split-$name.txt"; echo "$name: $(wc -l < "${TMPDIR:-/tmp}/split-$name.txt") files (dry run)"; return; fi
  parent=$(git rev-parse -q --verify "refs/heads/split/$name" || true)
  if [ -n "$parent" ] && [ "$(git rev-parse "$parent^{tree}")" = "$tree" ]; then
    echo "$name: no changes"
  else
    commit=$(printf '%s\n' "$MESSAGE" | git commit-tree "$tree" ${parent:+-p "$parent"})
    git update-ref "refs/heads/split/$name" "$commit"
    echo "$name: committed $(git rev-parse --short "$commit") ($(git ls-tree -r --name-only "$commit" | wc -l) files)"
  fi
  git push "$OWNER/everfold-$name.git" "refs/heads/split/$name:refs/heads/main"
}

if [ "$ONLY" = all ] || [ "$ONLY" = frontend ]; then publish frontend "${COMMON[@]}" "${FRONTEND[@]}"; fi
if [ "$ONLY" = all ] || [ "$ONLY" = backend ]; then publish backend "${COMMON[@]}" "${BACKEND[@]}"; fi
