# Read-only MCP on macOS

Use the installed `query-mcp` executable as an stdio server with no arguments. The launcher exposes `get_rss_feeds_status`, `get_latest_rss`, `search_rss` and `resolve_date_range`. It searches local feed data. Scheduled collection and mail delivery run separately.

If the client shows no tools, run `manage.py check` with the installed Python, verify the registered absolute path and start a new session. For missing results, check the collection log, database dates and cache. See [installation](README-EN.md) and the [deployment guide](deployment/README.md).
