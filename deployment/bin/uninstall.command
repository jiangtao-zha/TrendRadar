#!/bin/zsh -f
set -eu
base="${0:A:h}"
[[ -f "$base/manage.py" && -x "$base/query-mcp" && -f "$base/app/industry_sources.py" ]] || exit 1
echo "请先关闭管理台及采集。输入 YES 将 $base（含数据和备份）移入废纸篓。"
read -r answer
[[ "$answer" == YES ]] || exit 0
"$base/.venv/bin/python" "$base/manage.py" stop-brief
if [[ -f "$base/smartwake/installed" ]]; then
  "$base/.venv/bin/python" "$base/smartwake/service.py" remove
fi
"$base/.venv/bin/python" "$base/manage.py" unschedule
"$base/.venv/bin/python" "$base/manage.py" unregister || { echo "请检查客户端中的 trendradar 注册。确认后用访达移除目录。"; exit 1; }
if [[ -f "$base/evening/sender.txt" ]]; then
  "$base/.venv/bin/python" "$base/evening/vault.py" delete
fi
cd "$HOME"
mv -n "$base" "$HOME/.Trash/TrendRadar-$(date +%Y%m%d-%H%M%S)"
