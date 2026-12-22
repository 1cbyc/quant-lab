#!/bin/sh
set -eu

root=$(cd "$(dirname "$0")" && pwd)
python=${PYTHON:-python3}
if [ -z "${PYTHON:-}" ] && [ -x "$root/.venv/bin/python" ]; then
  python="$root/.venv/bin/python"
fi

if ! command -v cabal >/dev/null 2>&1; then
  echo "cabal is not installed, see the setup section of README.md" >&2
  exit 1
fi

[ $# -gt 0 ] || set -- strategy
"$python" "$root/python/main.py" "$@"
cd "$root/haskell"
if [ "$1" = research ] || [ "$1" = markets ] || [ "$1" = slow ]; then
  for trades in "$root"/python/data/research/*/*.csv; do
    echo "checking ${trades#"$root"/python/data/research/}"
    cabal run -v0 validator -- "$trades"
  done
  exit
fi
cabal run -v1 validator -- "$root/python/data/strategy_trades.csv" "$root/python/data/validation.csv"
echo "open the dashboard with: cd typescript && npm run dev"
