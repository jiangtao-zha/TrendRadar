# Cherry Studio 接入本机产业资讯库

先按[部署指南](deployment/README.md)安装管理台并运行一次采集。在客户端新增 MCP 服务，选择 stdio，名称填 `trendradar`。命令使用以下命令打印的完整路径，参数留空。

```bash
printf '%s\n' "$HOME/Applications/TrendRadar/query-mcp"
```

如安装到其他目录，请调整路径。启用服务后在新会话调用 `get_rss_feeds_status` 和 `search_rss`。工具范围和排查方法见 [MCP 常见问题](README-MCP-FAQ.md)。卸载前在客户端移除此项。

本分支的可移植安装器适用于 macOS。使用上游通用服务和其他系统时请参考[上游项目](https://github.com/sansan0/TrendRadar)。
