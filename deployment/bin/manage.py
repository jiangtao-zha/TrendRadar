"""macOS per-user services. Always check ownership before changing shared names."""

import asyncio
import json
import os
import plistlib
import shutil
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
LABEL = "local.trendradar.collect"
DOMAIN = f"gui/{os.getuid()}"
AGENT = Path.home() / "Library/LaunchAgents" / (LABEL + ".plist")
CMD = str(BASE / "collect")
MCP = str(BASE / "query-mcp")
CLI = (
    shutil.which("codex")
    or "/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex"
)


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def job():
    return subprocess.run(
        ["launchctl", "print", DOMAIN + "/" + LABEL], text=True, capture_output=True
    )


def owned():
    return AGENT.exists() and plistlib.loads(AGENT.read_bytes()).get(
        "ProgramArguments"
    ) == [CMD]


def schedule(enable=True):
    existing = job()
    if not enable and not owned():
        return
    require(
        not AGENT.is_symlink() and (not AGENT.exists() or owned()),
        "同名调度属于其他安装，已保留。",
    )
    if not existing.returncode:
        require(owned() and CMD in existing.stdout, "已有其他安装使用同名任务。")
        if enable:
            return
        subprocess.run(["launchctl", "bootout", DOMAIN + "/" + LABEL], check=True)
    if not enable:
        AGENT.unlink()
        return
    AGENT.parent.mkdir(exist_ok=True, parents=True)
    if not AGENT.exists():
        with AGENT.open("xb") as fd:
            plistlib.dump(
                dict(
                    Label=LABEL,
                    ProgramArguments=[CMD],
                    WorkingDirectory=str(BASE),
                    ProcessType="Background",
                    StartCalendarInterval=[dict(Hour=h, Minute=0) for h in (8, 20)],
                ),
                fd,
            )
    subprocess.run(["launchctl", "bootstrap", DOMAIN, str(AGENT)], check=True)


def register(enable=True):
    require(
        Path(CLI).is_file(),
        "找不到 Codex CLI。请使用客户端的 stdio 配置，或手动移除本安装的 MCP。",
    )
    servers = json.loads(subprocess.check_output([CLI, "mcp", "list", "--json"]))
    found = next((s for s in servers if s["name"] == "trendradar"), None)
    if found:
        if found.get("transport", {}).get("command") != MCP:
            require(not enable, "同名 MCP 指向其他安装，已保留。")
            return
        if not enable:
            subprocess.run([CLI, "mcp", "remove", "trendradar"], check=True)
    elif enable:
        subprocess.run([CLI, "mcp", "add", "trendradar", "--", MCP], check=True)


async def smoke():
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    async with stdio_client(StdioServerParameters(command=MCP)) as (r, w):
        async with ClientSession(r, w) as client:
            await client.initialize()
            tools = {t.name for t in (await client.list_tools()).tools}
            require(
                tools
                == {
                    "search_rss",
                    "get_latest_rss",
                    "get_rss_feeds_status",
                    "resolve_date_range",
                },
                "MCP 工具不符",
            )
            response = await client.call_tool("get_rss_feeds_status", {})
            require(not response.isError, "MCP 调用失败")
            print("MCP OK", sorted(tools))


def check():
    sys.path[:0] = [str(BASE / "app"), str(BASE / "panel")]
    import server

    feeds = server.feeds()
    require(len(feeds) == len({f["id"] for f in feeds}) > 0, "信息源为空或 ID 重复")
    require(
        (BASE / "app/config").resolve() == BASE / "config"
        and (BASE / "app/output").resolve() == BASE / "output",
        "路径异常",
    )
    print(
        f"{len(feeds)} feeds; {len(server.dbs())} daily databases; schedule owned: {owned()}"
    )
    asyncio.run(asyncio.wait_for(smoke(), 60))


def mail():
    subprocess.run([sys.executable, "-B", str(BASE / "evening/vault.py")], check=True)


def stop_brief():
    sys.path.insert(0, str(BASE / "panel"))
    import briefing

    v = json.loads(briefing.config.read_text())
    v["enabled"] = False
    briefing.update(v)


if __name__ == "__main__":
    os.umask(0o077)
    actions = {
        "check": check,
        "mail": mail,
        "stop-brief": stop_brief,
        "schedule": schedule,
        "mcp": register,
        "unschedule": lambda: schedule(False),
        "unregister": lambda: register(False),
    }
    require(
        len(sys.argv) == 2 and sys.argv[1] in actions, "manage.py " + "|".join(actions)
    )
    actions[sys.argv[1]]()
