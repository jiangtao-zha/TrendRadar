import fcntl
import json
import os
import plistlib
import subprocess
import sys
from pathlib import Path

B = Path(__file__).resolve().parent.parent
E = B / "evening"
sys.path.insert(0, str(E))
from preferences import TOPICS, normalize

label = "local.trendradar.evening"
file = Path.home() / "Library/LaunchAgents" / (label + ".plist")
domain = "gui/" + str(os.getuid())
config = E / "settings.json"


def atomic(path, data):
    temp = path.with_name("." + path.name + ".new")
    temp.write_bytes(data)
    temp.chmod(0o600)
    temp.replace(path)


def ctl(*args):
    return (
        subprocess.run(
            ["/bin/launchctl", *args], capture_output=True, timeout=15
        ).returncode
        == 0
    )


def configured():
    return (E / "sender.txt").is_file()


def ours():
    if not file.is_file() or file.is_symlink():
        return False
    obj = plistlib.loads(file.read_bytes())
    return obj.get("Label") == label and obj.get("ProgramArguments", [])[-1:] == [
        str(E / "daily.py")
    ]


def running():
    result = subprocess.run(
        ["/bin/launchctl", "print", domain + "/" + label],
        capture_output=True,
        text=True,
        timeout=15,
    )
    if result.returncode:
        return False
    if not ours() or str(E / "daily.py") not in result.stdout:
        raise ValueError("简报调度属于其他安装，未修改")
    return True


def update(raw):
    v = normalize(raw)
    if v["enabled"] and not configured():
        raise ValueError("先运行 manage.py mail 配置发件账户")
    with (E / "run.lock").open("a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError("简报正在生成，请在本期完成后修改")
        data = json.dumps(v, ensure_ascii=False, indent=2).encode()
        if not v["enabled"] and not ours():
            atomic(config, data)
            return
        if file.is_symlink() or (file.exists() and not ours()):
            raise ValueError("同名任务属于其他安装")
        prior = config.read_bytes()
        original = file.read_bytes() if file.exists() else None
        loaded = running()
        hour, minute = map(int, v["time"].split(":"))
        job = dict(
            Label=label,
            ProgramArguments=[
                str(B / ".venv/bin/python"),
                "-B",
                "-u",
                str(E / "daily.py"),
            ],
            StartCalendarInterval=dict(Hour=hour, Minute=minute),
            WorkingDirectory=str(E),
            StandardOutPath=str(B / "logs/evening.log"),
            StandardErrorPath=str(B / "logs/evening-error.log"),
        )
        if loaded and v["enabled"] and plistlib.loads(original) == job:
            atomic(config, data)
            return
        if loaded and not ctl("bootout", domain + "/" + label):
            raise ValueError("原调度无法暂停")
        try:
            atomic(config, data)
            if v["enabled"]:
                file.parent.mkdir(exist_ok=True, parents=True)
                atomic(file, plistlib.dumps(job))
                if not ctl("bootstrap", domain, str(file)):
                    raise ValueError("简报调度加载失败")
            elif original:
                file.unlink()
        except Exception:
            atomic(config, prior)
            if original:
                atomic(file, original)
            elif ours():
                file.unlink()
            if loaded and not ctl("bootstrap", domain, str(file)):
                raise ValueError("原调度未能恢复，请检查")
            raise


def info():
    v = normalize(json.loads(config.read_text()))
    v.update(choices=list(TOPICS), loaded=ours() and running(), configured=configured())
    return v
