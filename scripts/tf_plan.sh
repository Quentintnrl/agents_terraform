#!/usr/bin/env bash
# terraform plan pour la CI : écrit le plan dans le résumé du job et expose
# `changes=true|false` dans GITHUB_OUTPUT. Arguments supplémentaires passés à plan.
set -uo pipefail

terraform -chdir=terraform plan -input=false -no-color -lock-timeout=5m \
  -detailed-exitcode -out=tfplan "$@" > plan.txt 2>&1
code=$?
cat plan.txt

if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
  {
    echo "### terraform plan"
    echo '```'
    tail -c 60000 plan.txt
    echo '```'
  } >> "$GITHUB_STEP_SUMMARY"
fi
rm -f plan.txt

case $code in
  0) changes=false ;;
  2) changes=true ;;
  *) exit "$code" ;;
esac
[ -n "${GITHUB_OUTPUT:-}" ] && echo "changes=$changes" >> "$GITHUB_OUTPUT"
exit 0
