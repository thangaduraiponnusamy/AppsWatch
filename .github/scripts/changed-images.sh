#!/usr/bin/env bash
# Decides which images a push needs: the server (appswatch), the probe (appswatch-probe) or both.
# Used by .github/workflows/docker.yml. Writes `matrix` and `any` to $GITHUB_OUTPUT (stdout when unset).
# Input (env): BEFORE (commit before the push), GITHUB_SHA, GITHUB_REF, GITHUB_EVENT_NAME.
set -euo pipefail

APP='{"image":"","file":"Dockerfile"}'
PROBE='{"image":"-probe","file":"Dockerfile.probe"}'
app=false
probe=false

before="${BEFORE:-}"
if [[ "${GITHUB_EVENT_NAME:-}" != "push" || "${GITHUB_REF:-}" != refs/heads/* || -z "${before//0/}" ]] \
   || ! git cat-file -e "${before}^{commit}" 2>/dev/null; then
  # Tags, manual runs, new branches and rewritten history: build both
  app=true
  probe=true
else
  while IFS= read -r file; do
    case "$file" in
      .github/workflows/docker.yml | .github/scripts/changed-images.sh) app=true; probe=true ;;
      # The probe image copies these from the server code
      backend/app/__init__.py | backend/app/checks.py | backend/app/timeutil.py) app=true; probe=true ;;
      # Not part of any image
      backend/tests/* | backend/requirements-dev.txt | probe/windows/*) ;;
      Dockerfile.probe | probe/*) probe=true ;;
      Dockerfile | .dockerignore | backend/* | frontend/*) app=true ;;
    esac
  done < <(git diff --name-only "$before" "${GITHUB_SHA:-HEAD}")
fi

items=()
[[ $app == true ]] && items+=("$APP")
[[ $probe == true ]] && items+=("$PROBE")
joined=$(IFS=,; echo "${items[*]:-}")
any=false
[[ ${#items[@]} -gt 0 ]] && any=true

echo "Images to build: app=$app probe=$probe" >&2
{
  echo "matrix={\"include\":[${joined}]}"
  echo "any=$any"
} >> "${GITHUB_OUTPUT:-/dev/stdout}"
