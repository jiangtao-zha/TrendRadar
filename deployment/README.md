# TrendRadar 产业资讯管理台｜macOS

适用于在另一台 Mac 全新部署。上游基线为 TrendRadar 6.12.0。安装时创建独立环境，复用可用的 Python 3.12 或由 uv 下载。无需 Docker，无需 AI 密钥。首次安装需要网络，建议预留 2 GB。Intel Mac 未实测，Windows 和 Linux 需要另行适配启动项与路径。

### 给 Agent 的指令

> 请从 https://github.com/jiangtao-zha/TrendRadar 的 feature/portable-industry-radar 分支部署本地产业资讯管理台。先读 AGENTS.md 和 deployment/README.md。检查现有安装，使用独立目录，启用每天 08:00、20:00 的采集及当前 Codex 客户端的本地只读 MCP。不要覆盖同名服务或已有数据。执行采集，验证管理台、MCP 和实际入库，列出失败来源、运行入口和卸载方式。不要上传本机资料。

### 1. 获取与安装

在登录的 macOS 用户终端中运行。先安装 [uv](https://docs.astral.sh/uv/getting-started/installation/)，确保 `uv --version` 可执行。已有源码 ZIP 或精简 tar.gz 时，解压后进入含 deployment 的目录，跳过 clone。

```bash
git clone --depth 1 --branch feature/portable-industry-radar https://github.com/jiangtao-zha/TrendRadar.git TrendRadar-source
cd TrendRadar-source
APP="$HOME/Applications/TrendRadar"
bash deployment/install.sh "$APP"
```

可把 APP 改为其他全新绝对路径，后续命令保持相同值。安装器拒绝覆盖现有目录。安装期间不写入调度或客户端配置。不要复制旧机器的 .venv、.python 或缓存。依赖从 uv.lock 导出，附加的 XlsxWriter 使用固定哈希。源码包不包含本机数据或离线依赖。

### 2. 采集与查看

```bash
"$APP/collect"
tail -30 "$APP/logs/scheduled.log"
"$APP/.venv/bin/python" "$APP/manage.py" check
"$APP/.venv/bin/python" "$APP/check-panel.py"
open "$APP/管理台.command"
curl --noproxy 127.0.0.1 -fsS http://127.0.0.1:18739/health
```

管理台只监听本机 127.0.0.1:18739。等待浏览器打开后再检查 health。日常双击 管理台.command 可启动或打开管理台，start.command 采集并打开报告，collect 静默执行。未启用定时任务时也可点击立即采集。若端口已占用，先核对正在运行的实例，不要强制终止其他进程。

查看 logs/scheduled.log 的抓取结果、output/rss/YYYY-MM-DD.db 与 output/html/latest/current.html。部分网站可能受网络限制、页面改版或 30 天内未更新影响。日志若仅提示远程存储未配置，核实本地入库即可。默认只用本地存储，关闭热榜、推送、付费 AI 和联网搜索。

### 3. 可选集成

在新 Mac 上按需执行。脚本拒绝覆盖其他目录的同名注册。

```bash
"$APP/.venv/bin/python" "$APP/manage.py" schedule
launchctl print "gui/$(id -u)/local.trendradar.collect"
"$APP/.venv/bin/python" "$APP/manage.py" mcp
```

调度使用当前用户的 ~/Library/LaunchAgents/local.trendradar.collect.plist，默认本地时间 08:00、20:00，可在管理台修改。Mac 须登录且可联网。应用数据时间默认 Asia/Shanghai，如需改变请改 config/config.yaml 的 app.timezone。

MCP 注册优先使用 PATH 内的 codex，再尝试 ChatGPT.app 内置 CLI。其他客户端手动选择 stdio，命令为安装目录中 query-mcp 的绝对路径，无参数。新建工作对话，提问「调用 trendradar 的 get_rss_feeds_status，报告今天有数据的栏目，再用 search_rss 搜索芯片」。check 只验证本地协议，客户端是否加载须另行核实。数据库无数据时先采集，重复查询可能有 15 分钟缓存。

### 4. 信息源与数据

- deployment/profile 为安装模板，实际编辑安装目录中的 config/config.yaml、config/frequency_words.txt。39 个栏目包括 13 个专用页面栏目和 26 个常规订阅。专用栏目解析在 app/industry_sources.py，依赖稳定的栏目 ID，日期可能来自链接。只存标题、来源、链接与可用摘要，不保证全文。
- 管理台支持栏目测试、启停、检索、收藏、Excel 与 Markdown 导出。浏览器只连接本机，测试和采集会访问指定网站。仅添加可信公开 HTTPS 订阅。不要将管理端口转发到公网。
- 数据库和报告默认保留 30 天。备份在 panel-data/backups，恢复按钮仅恢复同日数据库。迁移时先停采集，复制需要的日库与收藏、分组文件，并在恢复前备份目标目录。旧配置可能含私密信息，请勿提交。
- 升级时先在新目录验证，再从旧目录执行下面的解绑步骤。不要同时运行两个默认端口的管理台。

### 5. 解除集成或卸载

```bash
"$APP/.venv/bin/python" "$APP/manage.py" unschedule
"$APP/.venv/bin/python" "$APP/manage.py" unregister
```

完整卸载请先将要保留的备份复制到安装目录外，停止管理台和采集，双击 uninstall.command 并确认。若没有 Codex CLI，请在客户端手动移除对应的 MCP，确认调度已取消后将安装目录移入废纸篓。源码目录可独立保留或删除。

### 6. 生成精简源码包

在 Git 仓库根目录执行 `bash deployment/package.sh`。脚本只打包 HEAD 提交的部署必需源码、配置模板、许可证、锁文件和说明，并输出 SHA-256。接收方用 `shasum -a 256 文件名` 校验，解压后按第 1 步安装。
