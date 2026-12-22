# Agent 维护指南

## 先确认工作对象

1. 用 `git status -sb`、`git remote -v`、`git log -1 --oneline` 确认仓库和分支。产业版位于 `feature/portable-industry-radar`。修改部署源码请从 `deployment/` 开始。
2. 阅读 [部署指南](deployment/README.md)。区分仓库、安装目录和用户数据。默认安装目录为 `$HOME/Applications/TrendRadar`。已安装的旧版可能没有 `manage.py`，不要就地执行全新安装脚本。
3. 用户只要求改代码时，在临时目录验证。安装、系统注册和真实投递有独立副作用。不要用真实用户的简报、邮箱、密钥或数据库作为测试夹具。

## 从需求定位代码

| 需求 | 源码入口 | 关键约束 |
| --- | --- | --- |
| 安装与打包 | `deployment/install.sh`、`package.sh`、`bin/manage.py` | 安装器覆盖配置模板，创建独立环境。打包读取 Git HEAD |
| 信息源 | `deployment/profile/config.yaml`、`industry_sources.py` | 站点解析依赖 feed ID，普通 RSS 走上游解析器 |
| 管理台 | `deployment/panel/{server.py,index.html,app.js,style.css}` | 仅监听回环地址，保留 Host、Origin 和会话令牌检查 |
| 设置与调度 | `panel/briefing.py`、`evening/preferences.py`、`settings.example.json` | 新字段需同步默认值、规范化、页面、保存回显、预览和测试 |
| 推荐、去重、研判 | `evening/editor.py`、`events.py`、`checks.py` | 原文摘录、数字、同事件跨日和新进展都要覆盖 |
| 生成与投递 | `evening/daily.py`、`resend.py`、`vault.py` | 保留运行锁、收件人隔离、状态指纹和不确定投递保护 |
| 预览 | `panel/sample.py` | 仅读取本地已发档案，不触发模型、采集或投递 |
| MCP | `deployment/bin/query-mcp`、`mcp_server/` | 只读由启动器白名单保证，直接运行上游服务可能暴露更多工具 |
| 唤醒 | `panel/smart.py`、`smartwake/service.py`、`wake.m` | 服务按用户区分，检查安装归属，只管理自身事件 |

表中省略前缀的路径相对于 `deployment/`。`evening` 是沿用的目录名，生成时间由用户设置。

## 运行链与故障定位

- 采集由 `collect → start.command → app/industry_sources.py → trendradar` 执行。检查 `logs/scheduled.log` 中成功和失败的来源，再核对日库记录。退出码无法证明各来源全部成功。
- 定时简报由 `local.trendradar.evening` 启动。先看 `logs/briefing.jsonl` 的阶段，再看 `logs/evening.log` 与 `logs/evening-error.log`。检查采集新鲜度后才会选题。趋势失败不应阻断合格事实稿。
- 按 `evening/issues/YYYY-MM-DD/` 排查。原料在 `evidence.json`，合格稿在 `stories.json`，可选分析在 `trends.json`。HTML 与纯文本用于重发。`delivery.json` 按地址记录结果，`sent.json` 也可能是部分成功。不要删除 `pending` 或覆盖成功记录来强制重发。
- 安装目录的 `config/`、`evening/settings.json`、`sender.txt`、`panel-data/`、`output/`、日志和钥匙串均属于本机。不要复制到源码。不要在聊天或命令行传递授权码。

## 验证顺序

在仓库根目录运行。下面的 APP 只用于临时验证，路径可以带空格。无需启用定时任务或配置邮箱。

```bash
APP="$(mktemp -d)/Radar Test"
bash deployment/install.sh "$APP"
PY="$APP/.venv/bin/python"
"$PY" -B -m unittest discover -s deployment/tests -v
"$PY" -B "$APP/check-panel.py"
"$PY" -B "$APP/smartwake/service.py" test
```

最后一条需要 Xcode Command Line Tools。完整回归可在临时环境安装 pytest 后执行 `"$PY" -m pytest -q tests deployment/tests`。改动页面时运行 `node --check deployment/panel/app.js`，用独立端口测试空库、保存偏好和窄屏。模型、SMTP、钥匙串和 launchctl 用替身测试。用户授权实机部署后再按部署指南验证实际采集、客户端和投递。

提交前看 `git diff --cached --stat` 和 `git diff --cached --check`，排除本机路径、个人地址、密钥、生成报告、安装包和二进制缓存。确认提交后的压缩包包含新增运行文件。推送应核对目标分支和远端提交号。
