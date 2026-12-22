import fcntl
import os
import subprocess
from pathlib import Path

label = f"local.trendradar.wake.{os.getuid()}"
marker = Path(__file__).resolve().parents[1] / "smartwake/installed"
plan = Path("/Library/PrivilegedHelperTools") / label / "plan"


def read():
    if not marker.exists() or not plan.exists():
        return []
    with plan.open() as f:
        fcntl.flock(f, fcntl.LOCK_SH)
        return list(map(int, f.read().split()))


def encode(times, brief, lead):
    minutes = set()
    for value in list(times) + ([brief["time"]] if brief["enabled"] else []):
        h, m = map(int, value.split(":"))
        if not (0 <= h < 24 and 0 <= m < 60):
            raise ValueError("任务时间无效")
        minutes.add(h * 60 + m)
    if not 1 <= lead <= 15 or len(minutes) > 13:
        raise ValueError("提前时间应为 1 到 15 分钟")
    return [lead, *sorted(minutes)]


def apply(times, brief, settings=None):
    old = read()
    if settings is None and not old:
        return
    if not marker.exists() or not plan.exists():
        raise ValueError("请先安装智能唤醒服务")
    values = (
        encode(times, brief, old[0] if settings is None else int(settings["lead"]))
        if settings is None or settings["enabled"]
        else []
    )
    if old == values:
        return
    with plan.open("r+b", buffering=0) as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        data = " ".join(map(str, values)).encode()
        if f.write(data) != len(data):
            raise IOError("未完整写入唤醒计划")
        f.truncate(len(data))
        os.fsync(f.fileno())


def info(times, brief):
    if not marker.exists():
        return dict(installed=False, enabled=False)
    raw = read()

    def output(*args):
        return subprocess.run(args, capture_output=True, text=True, timeout=4).stdout

    ac = "AC Power" in output("/usr/bin/pmset", "-g", "batt").split("\n")[0]
    events = [
        line.split("wake at ")[1].split(" by ")[0]
        for line in output("/usr/bin/pmset", "-g", "sched").splitlines()
        if label in line and "wake at " in line
    ]
    active = "state = running" in output("/bin/launchctl", "print", "system/" + label)
    lead = raw[0] if raw else 5
    expected = encode(times, brief, lead)
    targets = sorted((x - lead) % 1440 for x in expected[1:])
    return dict(
        installed=plan.exists(),
        enabled=bool(raw),
        lead=lead,
        active=active,
        ac=ac,
        events=events,
        matched=raw == expected,
        times=["%02d:%02d" % divmod(m, 60) for m in targets],
    )
