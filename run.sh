#!/bin/sh
set -eu

root=$(cd "$(dirname "$0")" && pwd)
python=${PYTHON:-python3}
if [ -z "${PYTHON:-}" ] && [ -x "$root/.venv/bin/python" ]; then
  python="$root/.venv/bin/python"
fi

if [ "${1:-}" = findings ]; then
  exec "$python" "$root/python/main.py" "$@"
fi

if ! command -v cabal >/dev/null 2>&1; then
  echo "cabal is not installed, see the setup section of README.md" >&2
  exit 1
fi

[ $# -gt 0 ] || set -- strategy
"$python" "$root/python/main.py" "$@"
cd "$root/haskell"
if [ "$1" = research ] || [ "$1" = markets ] || [ "$1" = slow ]; then
  cabal build -v0 validator
  validator=$(cabal list-bin -v0 validator)
  checked=0
  for trades in "$root"/python/data/research/*/*.csv; do
    if ! problems=$("$validator" "$trades" 2>&1); then
      echo "${trades#"$root"/python/data/research/}"
      echo "$problems"
      exit 1
    fi
    checked=$((checked + 1))
  done
  echo "the validator accepted every trade in $checked files"
  exit
fi
cabal run -v1 validator -- "$root/python/data/strategy_trades.csv" "$root/python/data/validation.csv"
echo "open the dashboard with: cd typescript && npm run dev"
