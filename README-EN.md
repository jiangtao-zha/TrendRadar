# TrendRadar · Industry briefing for macOS

This branch (`feature/portable-industry-radar`) collects policy and industry news in daily SQLite databases. It adds a local dashboard, a four-tool read-only MCP launcher, and optional DeepSeek briefings delivered through QQ Mail.

Install [uv](https://docs.astral.sh/uv/) and run the following commands from this branch on a Mac. The destination must be a new directory.

```bash
APP="$HOME/Applications/TrendRadar"
bash deployment/install.sh "$APP"
"$APP/collect"
open "$APP/管理台.command"
```

Inspect the [dashboard](http://127.0.0.1:18739/) and `logs/scheduled.log` under the installation directory. Collection and search work without AI credentials. Scheduled collection, client registration, mail delivery and the optional wake helper require separate setup. Enabling briefings sends selected material and editorial preferences to DeepSeek. Keep local credentials, settings and archives outside Git.

See the [Chinese README](README.md), [deployment guide](deployment/README.md) and [agent guide](AGENTS.md). Based on [TrendRadar](https://github.com/sansan0/TrendRadar) 6.12.0 under [GPL-3.0](LICENSE).
