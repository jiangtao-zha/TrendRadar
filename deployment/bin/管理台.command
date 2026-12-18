#!/bin/zsh -f
set -eu
base="${0:A:h}"
cd "$base"
export PYTHONNOUSERSITE=1 XDG_CACHE_HOME="$base/.cache" LITELLM_LOCAL_MODEL_COST_MAP=True
unset PYTHONHOME PYTHONPATH
exec "$base/.venv/bin/python" -B "$base/panel/server.py"
