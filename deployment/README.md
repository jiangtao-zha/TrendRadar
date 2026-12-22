# TrendRadar 产业资讯管理台｜macOS

适用于在另一台 Mac 全新部署。上游基线为 TrendRadar 6.12.0。安装时创建独立环境，复用可用的 Python 3.12 或由 uv 下载。采集和本地查询无需 Docker 或 AI 密钥。每日简报需自行开通 DeepSeek API 和 QQ 邮箱 SMTP。首次安装需要网络，建议预留 2 GB。Intel Mac 未实测，Windows 和 Linux 需要另行适配启动项与路径。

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

查看 logs/scheduled.log 的抓取结果、output/rss/YYYY-MM-DD.db 与 output/html/latest/current.html。部分网站可能受网络限制、页面改版或 30 天内未更新影响。日志若仅提示远程存储未配置，核实本地入库即可。默认只用本地存储，热榜、推送、付费 AI 和联网搜索均关闭。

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

### 5. 可选的每日简报

保持当前终端的 APP 变量。新安装默认暂停，收件人为空。安装器从 `evening/settings.example.json` 初始化 `evening/settings.json`。请先完成一次采集，检查候选内容，再按需开通发信。

1. 启用 QQ 邮箱的 SMTP 服务，准备客户端授权码和 DeepSeek API Key。在 Mac 终端执行以下命令。邮箱地址在终端输入，两项凭据在系统隐藏输入框填写，SMTP 登录验证不会发送邮件。

   ```bash
   "$APP/.venv/bin/python" "$APP/manage.py" mail
   ```

2. 打开[每日简报设置](http://127.0.0.1:18739/#daily)，在「时间与投递」填写收件人、生成时间。如需定时发送，打开自动生成，保存设置。程序创建当前用户的 `local.trendradar.evening` 任务。关闭自动生成并保存会移除本安装的简报任务。采集调度与简报调度独立。
3. 在推荐偏好调整关键词和事件权重。目标 1–30 条，最低发送条数不能高于目标。分组打开后显示行业研判。预览读取已投递的历史稿，首次投递前没有历史样例。预览不会调用模型。
4. 「重新发送今日简报」会真实投递。无稿时先生成，已有稿件时复用存档。确认日期和收件人，必要时只选一个邮箱。投递状态待确认时先核查 SMTP 与收件箱。
5. 失败信息见管理台运行日志与 `logs/briefing.jsonl`。定时任务失败会尝试通过本机通知和发件邮箱告警。网络断开时告警邮件也可能失败。

**隐私与费用**。启用简报后，候选标题、部分正文和摘要、偏好与分析指令会发往 DeepSeek，可能产生费用。各收件人独立投递。发件地址在本机 `evening/sender.txt`，凭据按安装路径隔离在登录钥匙串。迁移到其他目录时重新配置。不得将本机账户文件随源码分发。

### 6. 可选的智能唤醒

需先启用本安装的采集调度，再使用有 Xcode Command Line Tools 的 Mac。第一条仅编译并运行测试。第二条通过系统授权框安装独立服务，只有需要此功能时才运行。

```bash
"$APP/.venv/bin/python" "$APP/smartwake/service.py" test
"$APP/.venv/bin/python" "$APP/smartwake/service.py" install
pmset -g sched
```

管理台「采集调度」中可设置提前 1–15 分钟和开关。唤醒服务仅在接通电源时安排唤醒。保持用户已登录、屏盖打开且网络可用。关机、合盖或钥匙串锁定可能影响执行。服务为 `local.trendradar.wake.<uid>`，只管理自身事件。与旧版同名时不要强行替换。

### 7. 升级和卸载

先停管理台并等待采集、投递结束。将需保留的日库、简报存档和配置备份至安装目录外。在新目录完成检查后才切换任务。旧版若无 `manage.py`，使用对应版本的卸载入口。不要删除其他安装的任务或服务。

以下命令用于单独解除集成，只执行已启用的项目。使用唤醒服务时先移除它，再停用调度。

```bash
"$APP/.venv/bin/python" "$APP/smartwake/service.py" remove
"$APP/.venv/bin/python" "$APP/manage.py" stop-brief
"$APP/.venv/bin/python" "$APP/manage.py" unschedule
"$APP/.venv/bin/python" "$APP/manage.py" unregister
```

完整卸载请双击 `uninstall.command`，确认后解除集成、清理本安装的简报凭据并将目录移入废纸篓。若没有 Codex CLI，需先在使用的客户端手动取消 MCP 注册。源码仓库与安装目录可以独立保留。

### 8. 生成精简源码包

在 Git 仓库根目录执行 `bash deployment/package.sh`。脚本只打包 HEAD 提交的部署必需源码、配置模板、许可证、锁文件和说明，并输出 SHA-256。接收方用 `shasum -a 256 文件名` 校验，解压后按第 1 步安装。
