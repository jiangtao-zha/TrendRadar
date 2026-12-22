#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
dest="${1:-$HOME/Applications/TrendRadar}"
[[ "$dest" = /* && ! -e "$dest" && ! -L "$dest" ]] || { echo "请使用尚不存在的绝对路径，拒绝覆盖已有安装。" >&2; exit 2; }
command -v uv >/dev/null || { echo '请先安装 uv 并将它加入 PATH。'; exit 2; }
[[ "$(uname)" == Darwin ]] || { echo '此部署包仅支持 macOS。'; exit 2; }
mkdir -p "$(dirname "$dest")"
mkdir "$dest"
trap 'echo "安装中断，未注册调度或 MCP。检查并移走未完成目录 $dest 后重试。" >&2' ERR
mkdir -p "$dest"/{app,logs,output,.cache,panel,evening,smartwake}
cp -R trendradar mcp_server version version_configs version_mcp LICENSE "$dest/app/"
cp -R config "$dest/"
cp deployment/profile/* "$dest/config/"
cp deployment/industry_sources.py "$dest/app/"
cp deployment/panel/*.py deployment/panel/{index.html,app.js,style.css} "$dest/panel/"
cp deployment/evening/*.py deployment/evening/settings.example.json "$dest/evening/"
cp deployment/smartwake/{service.py,wake.m} "$dest/smartwake/"
cp "$dest/evening/settings.example.json" "$dest/evening/settings.json"
cp deployment/bin/* "$dest/"
cp deployment/README.md "$dest/部署说明.md"
chmod 700 "$dest"/*.command "$dest"/{collect,query-mcp}
ln -s ../config "$dest/app/config"
ln -s ../output "$dest/app/output"
export UV_CACHE_DIR="${TREND_INSTALL_CACHE:-$dest/.cache/uv}" UV_PYTHON_INSTALL_DIR="$dest/.python" UV_HTTP_TIMEOUT=180
uv venv --python 3.12 "$dest/.venv"
uv export --frozen --no-dev --no-emit-project --output-file "$dest/requirements.txt" >/dev/null
printf '\n' >> "$dest/requirements.txt"
cat deployment/extra.txt >> "$dest/requirements.txt"
uv pip install --python "$dest/.venv/bin/python" --require-hashes -r "$dest/requirements.txt"
uv pip check --python "$dest/.venv/bin/python"
"$dest/.venv/bin/python" -B "$dest/manage.py" check
echo "安装完成：${dest}。定时任务和 MCP 需按需启用。"
