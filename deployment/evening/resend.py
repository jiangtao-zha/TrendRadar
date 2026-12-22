import base64
import fcntl
import hashlib
import json
import re
import sys
from datetime import date, datetime
from email.message import EmailMessage
from email.utils import formatdate
from pathlib import Path

from preferences import normalize

E = Path(__file__).resolve().parent


def archive(folder):
    return next(p for p in (folder / "简报.html", folder / "晚读.html") if p.is_file())


def snapshot(folder):
    recipients = normalize(json.loads((E / "settings.json").read_text()))["recipients"]
    digest = hashlib.sha256(json.dumps(recipients).encode())
    for p in [
        folder / "简报.html",
        folder / "晚读.html",
        E / "settings.json",
        *[
            folder / name
            for name in (
                "stories.json",
                "evidence.json",
                "正文.txt",
                "sent.json",
                "delivery.json",
                "pending",
            )
        ],
    ]:
        if p.is_file():
            digest.update(p.name.encode())
            digest.update(p.read_bytes())
            digest.update(str(p.stat().st_mtime_ns).encode())
    manifest = folder / "delivery.json"
    states = json.loads(manifest.read_text()) if manifest.exists() else {}
    pending = (folder / "pending").exists() or "pending" in states.values()
    ready = any((folder / f).is_file() for f in ("简报.html", "晚读.html")) and all(
        (folder / f).is_file() for f in ("stories.json", "evidence.json")
    )
    if not ready and ((folder / "sent.json").exists() or "accepted" in states.values()):
        pending = True
    digest.update(folder.name.encode())
    remaining = [a for a in recipients if states.get(a) != "accepted"]
    partial = bool(remaining and states)
    return dict(
        ready=ready,
        day=folder.name,
        sent=(folder / "sent.json").exists(),
        token=digest.hexdigest(),
        targets=remaining if partial else recipients,
        pending=pending,
        partial=partial,
    )


def message(d):
    stories = d.load(d.dest / "stories.json")
    refs = {x["id"]: x for x in d.load(d.dest / "evidence.json")}
    d.require(
        1 <= len(stories) <= 30 and len({x["id"] for x in stories}) == len(stories),
        "数量异常",
    )
    for x in stories:
        ref = refs[x["id"]]
        if not (d.dest / "sent.json").exists():
            d.require(not d.problem(ref, x), "原文校验失败")
    body = archive(d.dest).read_text()
    pictures = []

    def cid(m):
        key = f"resend{len(pictures)}@trendradar.local"
        pictures.append((key, base64.b64decode(m[1], validate=True)))
        return "cid:" + key

    body = re.sub(r"data:image/jpeg;base64,([A-Za-z0-9+/=]+)", cid, body)
    msg = EmailMessage()
    msg["From"] = msg["To"] = d.sender
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = ""
    msg["Subject"] = (
        f"每日简报｜{d.today:%m月%d日} · {len(stories)}条｜{stories[0]['title']}"
    )
    msg.set_content(
        (d.dest / "正文.txt").read_text()
        if (d.dest / "正文.txt").is_file()
        else "\n\n".join(
            x["title"] + "\n" + x["fact"] + "\n" + refs[x["id"]]["url"] for x in stories
        )
    )
    msg.add_alternative(body, subtype="html")
    for key, data in pictures:
        msg.get_payload()[-1].add_related(
            data,
            maintype="image",
            subtype="jpeg",
            cid="<" + key + ">",
            disposition="inline",
        )
    return msg


def execute(d, day, token, choice="all"):
    d.today = date.fromisoformat(day)
    d.dest = E / "issues" / d.today.isoformat()
    d.dest.mkdir(parents=True, exist_ok=True)
    d.stage = "手动重发 " + day
    with (E / "run.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        info = snapshot(d.dest)
        d.require(info["token"] == token and not info["pending"], "状态变化")
        d.settings = normalize(d.load(E / "settings.json"))
        if choice != "all":
            d.require(
                choice.isdecimal() and int(choice) < len(info["targets"]),
                "地址选择错误",
            )
            info["targets"] = [info["targets"][int(choice)]]
        if info["ready"]:
            msg = message(d)
        else:
            d.require(d.today == date.today(), "仅可重新生成今日简报")
            d.log_event("开始", "今日未成稿，按已保存偏好重新生成")
            d.prepare()
            msg = d.render()
            d.require(
                d.settings == normalize(d.load(E / "settings.json"))
                and d.today == date.today(),
                "设置或日期变化，未投递",
            )
            d.stage = "手动补发 " + day
        d.settings["recipients"] = info["targets"]
        manifest = d.dest / "delivery.json"
        if manifest.exists() or (d.dest / "sent.json").exists():
            history = d.dest / "history"
            history.mkdir(exist_ok=True)
            d.save(
                history / (datetime.now().strftime("%Y%m%d-%H%M%S-%f") + ".json"),
                {
                    p.name: d.load(p)
                    for p in (manifest, d.dest / "sent.json")
                    if p.exists()
                },
            )
        d.log_event("开始", f"手动提交 {len(info['targets'])} 个邮箱")
        d.send(msg, manual=True, reset=not info["partial"])
        d.log_event("完成", f"本次提交 {len(info['targets'])} 个邮箱")


if __name__ == "__main__":
    import daily as d

    try:
        execute(d, *sys.argv[1:])
    except Exception as exc:
        d.log_event("失败", d.reason(exc))
        sys.exit(1)
