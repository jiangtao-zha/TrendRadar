# TrendRadar · 产业资讯简报

在 Mac 上采集国内产业政策、制造业与技术进展，按事件去重、按行业阅读。可以只用本地资讯库，也可以连接 MCP 查询历史资料，或启用 DeepSeek 和 QQ 邮箱，每天自动生成简报。

**当前分支** `feature/portable-industry-radar` · [部署与卸载](deployment/README.md) · [Agent 维护指南](AGENTS.md) · [English](README-EN.md)

## 第一次运行

需要 macOS、[uv](https://docs.astral.sh/uv/) 和网络。在本分支仓库根目录执行。安装器只接受全新目录，不覆盖现有安装。

```bash
APP="$HOME/Applications/TrendRadar"
bash deployment/install.sh "$APP"
"$APP/collect"
tail -30 "$APP/logs/scheduled.log"
open "$APP/管理台.command"
```

打开[本机管理台](http://127.0.0.1:18739/)，先看运行概览和资讯库。首次安装包含 39 个栏目模板，实际可用性取决于站点和网络。默认不注册定时任务、MCP 或系统唤醒服务，也不调用付费模型或发送邮件。

| 希望使用的功能 | 入口 |
| --- | --- |
| 管理信息源、搜索、收藏、导出 | 管理台 → 信息源 / 资讯库 |
| 定时采集、只读 MCP | [可选集成](deployment/README.md#3-可选集成) |
| 关键词权重、事件偏好、手机预览、重发 | [每日简报](http://127.0.0.1:18739/#daily) |
| 配置密钥、发件邮箱、唤醒与卸载 | [部署指南](deployment/README.md) |

## 核心流程

```mermaid
flowchart TD
    A["RSS 与指定网页"] --> B["采集器"]
    B --> C["本地 SQLite 日库"]
    C --> D["浏览器管理台"]
    C --> E["只读 MCP"]
    C --> F["候选排序与历史去重"]
    F --> G["DeepSeek 选题与撰写"]
    G --> H{"通过校验的条数达标？"}
    H -->|否| I["记录失败并提醒"]
    H -->|是| J["行业分组与精选分析"]
    J --> K["HTML 与纯文本存档"]
    K --> L["QQ SMTP 逐个投递"]
```

- **采集与查询**。上游采集引擎负责抓取和存储。产业版额外解析指定网站，按日期写入 `output/rss/YYYY-MM-DD.db`。管理台和 MCP 共用这些数据。
- **选题与去重**。按偏好、事件类型和来源排序，参考最近三天已发内容。同一事件保留主稿及相关链接，有实质进展的报道可再次入选。
- **简报与研判**。目标 1–30 条，默认 20 条、最低 8 条。程序核对摘录、数字和链接。每期最多 5 条重点洞察、3 组行业研判，证据不足就略过。自动校验不能保证语义正确，重要结论请核对原文。
- **投递与恢复**。投递按收件地址独立记录。今日无稿时可以重新生成，有稿时复用存档。部分失败时补发未成功地址，状态不明时先核对。SMTP 接受不保证送达收件箱。

## 代码边界

`trendradar/` 与 `mcp_server/` 提供上游基础能力。`deployment/` 是本分支的可部署源码，包含管理台、推荐、简报、唤醒和安装脚本。源码与安装目录独立，拉取更新不会自动替换正在运行的版本。启动管理台后才可打开本机链接，定时任务由 macOS 独立运行。

本项目基于 [sansan0/TrendRadar](https://github.com/sansan0/TrendRadar) 6.12.0，保留上游通用功能及 [GPL-3.0 许可证](LICENSE)。通用 Docker、Windows 和编辑器入口不包含本分支的 macOS 集成。
