# 产业版 MCP 常见问题

## 能查什么？

通过安装目录的 `query-mcp` 启动，客户端只看到四个工具。

| 工具 | 用途 |
| --- | --- |
| `get_rss_feeds_status` | 查看各来源采集状态 |
| `get_latest_rss` | 读取最近入库的资讯 |
| `search_rss` | 检索本地订阅资讯 |
| `resolve_date_range` | 解析时间范围 |

它查询已采集的数据。网页正文是否可用取决于来源。简报生成和发送由独立的本机任务负责。

## 为什么客户端没有工具？

按[部署指南](deployment/README.md)运行 `manage.py check`，确认本地 stdio 进程能启动。再核对客户端登记的绝对路径，重新建立会话。运行 `manage.py mcp` 仅配置 Codex；其他客户端需单独设置。

## 为什么查不到新闻？

先查看管理台的运行记录和来源状态，检查 `output/rss/` 日库及查询日期。新入库数据可能受缓存影响。只有明确需要更新数据时再执行采集。

通用上游服务的工具范围不同，请使用[上游文档](https://github.com/sansan0/TrendRadar)了解其他模式。
