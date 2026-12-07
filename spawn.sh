#!/usr/bin/env bash
set -euo pipefail
export MSYS_NO_PATHCONV=1 MSYS2_ARG_CONV_EXCL="*" PYTHONUTF8=1
dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
for python in python3 python; do
  if command -v "$python" >/dev/null 2>&1; then
    exec "$python" "$dir/spawn.py" "$@"
  fi
done
echo "找不到 python3" >&2
exit 2
