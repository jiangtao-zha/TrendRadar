#!/bin/zsh -f
set -eu
umask 077
base="${0:A:h}"
cd "$base/app"
export XDG_CACHE_HOME="$base/.cache" PYTHONNOUSERSITE=1 LITELLM_LOCAL_MODEL_COST_MAP=True
export HOME="$base/.cache" TMPDIR="$base/.cache/"
unset PYTHONPATH PYTHONHOME
set -o pipefail
"$base/.venv/bin/python" -u -m industry_sources 2>&1 | tee "$base/logs/latest.log"
