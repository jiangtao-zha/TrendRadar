import hashlib
import json
import os
import plistlib
import shlex
import subprocess
import sys
from base64 import b64encode
from pathlib import Path

B = Path(__file__).resolve().parents[1]
uid = os.getuid()
label = f"local.trendradar.wake.{uid}"
marker = B / "smartwake/installed"
owner = hashlib.sha256(str(B).encode()).hexdigest()
root = "/Library/PrivilegedHelperTools/" + label
plist = "/Library/LaunchDaemons/" + label + ".plist"


def admin(cmd):
    subprocess.run(
        [
            "/usr/bin/osascript",
            "-e",
            "on run args",
            "-e",
            'do shell script (item 1 of args) with administrator privileges with prompt "TrendRadar 智能唤醒 · 管理仅用于定时唤醒的本机服务"',
            "-e",
            "end run",
            "set -eu; " + cmd,
        ],
        check=True,
    )


if __name__ == "__main__":
    if not uid or sys.argv[1:] not in (["install"], ["remove"], ["test"]):
        raise SystemExit("service.py install | test | remove（请用普通账户运行）")
    if sys.argv[1] == "remove":
        if not marker.exists():
            raise SystemExit("未找到本安装的唤醒标记")
        if Path(root).exists():
            if (Path(root) / "owner").read_text() != owner:
                raise SystemExit("服务归属不符")
            admin(f"""/bin/launchctl bootout system/{label} 2>/dev/null || true
{root}/wake clear
/bin/rm -f {plist} {root}/plan {root}/owner {root}/wake
/bin/rmdir {root}""")
        marker.unlink()
        sys.exit()
    src = Path(__file__).resolve().with_name("wake")
    subprocess.run(
        [
            "/usr/bin/clang",
            "-fobjc-arc",
            "-Os",
            "-framework",
            "Foundation",
            "-framework",
            "IOKit",
            f'-DWAKE_LABEL="{label}"',
            str(src.with_suffix(".m")),
            "-o",
            str(src),
        ],
        check=True,
    )
    subprocess.run([str(src), "test"], check=True)
    if sys.argv[1] == "test":
        sys.exit()
    digest = hashlib.sha256(src.read_bytes()).hexdigest()
    job = plistlib.dumps(
        dict(
            Label=label,
            ProgramArguments=[root + "/wake"],
            RunAtLoad=True,
            KeepAlive=True,
            ThrottleInterval=15,
        )
    )
    agent = plistlib.loads(
        (
            Path.home() / "Library/LaunchAgents/local.trendradar.collect.plist"
        ).read_bytes()
    )
    if agent.get("ProgramArguments") != [str(B / "collect")]:
        raise SystemExit("请先注册本安装的采集任务")
    times = agent["StartCalendarInterval"]
    mins = {t["Hour"] * 60 + t["Minute"] for t in times}
    v = json.loads((B / "evening/settings.json").read_text())
    if v["enabled"]:
        h, m = map(int, v["time"].split(":"))
        mins.add(60 * h + m)
    if not mins or not all(type(m) == int and 0 <= m < 1440 for m in mins):
        raise ValueError("无效采集时间")
    plan = "5 " + " ".join(map(str, sorted(mins)))
    admin(f'''test ! -e {plist}
/bin/mkdir -m 755 {root}
trap '/bin/rm -f {root}/wake {root}/plan {root}/owner {plist}; /bin/rmdir {root}' EXIT
/usr/bin/install -o root -g wheel -m 755 {shlex.quote(str(src))} {root}/wake
test "$(/usr/bin/shasum -a 256 {root}/wake | /usr/bin/cut -d " " -f1)" = "{digest}"
echo '{b64encode(job).decode()}' | /usr/bin/base64 -D > {plist}
/bin/chmod 644 {plist}
printf '%s' '{plan}' > {root}/plan
printf '%s' '{owner}' > {root}/owner
/bin/chmod 644 {root}/owner
/usr/sbin/chown {uid}:staff {root}/plan
/bin/chmod 600 {root}/plan
/bin/launchctl bootstrap system {plist}
trap - EXIT''')
    marker.write_text(owner)
