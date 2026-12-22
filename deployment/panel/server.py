import gzip
import io
import ipaddress
import json
import os
import plistlib
import re
import secrets
import shutil
import socket
import sqlite3
import subprocess
import sys
import threading
import urllib.parse as url
from contextlib import closing
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import briefing  # Sets the sibling evening/ module path before resend and sample.
import feedparser
import requests
import resend
import sample
import smart
import yaml

P = Path(__file__).resolve().parent
B = P.parent
sys.path.insert(0, str(B / "app"))
import industry_sources
import xlsxwriter

os.umask(0o077)
C = B / "config/config.yaml"
O = B / "output"
D = O / "rss"
A = B / "panel-data"
A.mkdir(exist_ok=True)
L = "local.trendradar.collect"
T = "gui/" + str(os.getuid())
F = Path.home() / "Library/LaunchAgents" / (L + ".plist")
token = secrets.token_urlsafe(24)
lock = threading.RLock()
groups = {
    "政策与数据": "gov miit miitnotice ndrc ndrcp ndrcjd stats statsjd mof most mosttz",
    "科研前沿": "cas mit nature arxiv arxivai ieee",
    "国内资讯": "chn-politics chn-finance chn-live yicai ithome tmt solidot ifan leiphone",
    "国际资讯": "chn-world ftcn bbc-world bbc-business bbc-tech tech",
    "产业与技术": "nvidia openai deepmind hug battery pv ee",
}


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def write(p, data):
    t = p.with_name("." + p.name + ".pending")
    t.write_bytes(data if isinstance(data, bytes) else data.encode())
    t.replace(p)


def read(p, default):
    return json.loads(p.read_text()) if p.exists() else default


def save(p, o):
    write(p, json.dumps(o, ensure_ascii=False))


def cfg():
    return yaml.safe_load(C.read_text())


def feeds():
    cats = read(A / "groups.json", {})
    return [
        dict(
            id=f["id"],
            name=f["name"],
            url=f["url"],
            active=f.get("enabled", True),
            custom=f["id"] in industry_sources.pages,
            group=cats.get(
                f["id"],
                next((k for k, v in groups.items() if f["id"] in v.split()), "其他"),
            ),
        )
        for f in cfg()["rss"]["feeds"]
    ]


def change(fs=None, days=None):
    s = C.read_text()
    if fs is not None:
        start = s.index("\n", s.index("  feeds:", s.index("\nrss:"))) + 1
        end = s.index("    # 自定义源示例", start)
        s = (
            s[:start]
            + "".join(
                "    " + x + "\n"
                for x in yaml.safe_dump(
                    fs, allow_unicode=True, sort_keys=False, width=1000
                ).splitlines()
            )
            + "\n"
            + s[end:]
        )
    if days is not None:
        check(0 <= days <= 3650, "保留期应为 0 至 3650 天")
        s = re.sub(
            r"(?m)^(    retention_days: )\d+", lambda m: m[1] + str(days), s, count=1
        )
    v = yaml.safe_load(s)
    check(
        v["rss"]["feeds"] == (fs if fs is not None else cfg()["rss"]["feeds"]),
        "配置校验未通过",
    )
    if days is not None:
        check(v["storage"]["local"]["retention_days"] == days, "保留期写入失败")
    shutil.copy2(C, A / "config.previous.yaml")
    write(C, s)


def run(*args):
    return subprocess.run(
        ["launchctl", *args], capture_output=True, text=True, timeout=12
    )


manual = None


def owned():
    return (
        F.exists()
        and not F.is_symlink()
        and plistlib.loads(F.read_bytes()).get("ProgramArguments")
        == [str(B / "collect")]
    )


def status():
    if manual and manual.poll() is None:
        return False, True
    if not owned():
        return False, False
    r = run("print", T + "/" + L)
    return r.returncode == 0 and str(
        B / "collect"
    ) in r.stdout, "state = running" in r.stdout or "state = xpcproxy" in r.stdout


def schedule(times):
    check(
        0 < len(times) <= 12
        and all(re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", t) for t in times),
        "请输入有效的时间",
    )
    check(owned(), "请先用 manage.py schedule 启用本安装的调度")
    old = F.read_bytes()
    p = plistlib.loads(old)
    check(p["Label"] == L, "任务名称不符")
    p["StartCalendarInterval"] = [
        dict(Hour=int(t[:2]), Minute=int(t[3:])) for t in sorted(set(times))
    ]
    if status()[0]:
        check(run("bootout", T + "/" + L).returncode == 0, "无法暂停原任务")
    try:
        write(F, plistlib.dumps(p))
        check(run("bootstrap", T, str(F)).returncode == 0, "更新调度失败，已尝试恢复")
    except Exception:
        write(F, old)
        run("bootstrap", T, str(F))
        raise


def db(p):
    return sqlite3.connect(p.resolve().as_uri() + "?mode=ro", uri=True, timeout=3)


def dbs():
    return sorted(D.glob("????-??-??.db"), reverse=True)


def size(d):
    return sum(p.stat().st_size for p in d.rglob("*") if p.is_file())


def records():
    runs = []
    items = {}
    latest = {}
    cnt = {}
    days = []
    for p in dbs():
        with closing(db(p)) as c:
            for i, t, n, created in c.execute(
                "select * from rss_crawl_records order by id desc"
            ):
                errors = []
                ok = 0
                for k, s, e in c.execute(
                    "select feed_id,status,error_message from rss_crawl_status where crawl_record_id=?",
                    (i,),
                ):
                    latest.setdefault(k, [s, created])
                    if s == "success":
                        ok += 1
                    else:
                        errors.append(k + " " + (e or "采集失败"))
                runs.append(dict(time=created, n=n, ok=ok, errors=errors))
            n = 0
            for k, title, u, d, s, name in c.execute(
                "select i.feed_id,title,i.url,published_at,summary,f.name from rss_items i left join rss_feeds f on i.feed_id=f.id order by i.id desc"
            ):
                n += 1
                if u in items:
                    continue
                cnt[k] = cnt.get(k, 0) + 1
                items[u] = [
                    k,
                    title,
                    u,
                    (d or "")[:10],
                    re.sub("<[^>]*>", "", s or "")[:360],
                    name or k,
                    p.stem,
                ]
            days.append([p.stem, n, p.stat().st_size])
    return runs, list(items.values()), latest, cnt, days


def state():
    runs, items, latest, cnt, days = records()
    fs = feeds()
    for f in fs:
        k = f["id"]
        f.update(count=cnt.get(k, 0), last=latest.get(k, ["unknown", ""]))
    times = plistlib.loads(F.read_bytes())["StartCalendarInterval"] if owned() else []
    return dict(
        feeds=fs,
        runs=runs,
        items=items,
        days=days,
        stars=read(A / "stars.json", []),
        times=sorted("%02d:%02d" % (t["Hour"], t["Minute"]) for t in times),
        job=status(),
        retention=cfg()["storage"]["local"]["retention_days"],
        sizes=[size(D), size(O / "html"), size(O), size(A / "backups")],
        backups=[
            p.name
            for p in sorted((A / "backups").glob("20*"), reverse=True)
            if (p / "complete").exists()
        ],
    )


def backup():
    root = A / "backups" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    root.mkdir(parents=True)
    for p in dbs():
        with closing(db(p)) as src, closing(sqlite3.connect(root / p.name)) as dst:
            src.backup(dst)
    for f in ["stars.json", "groups.json"]:
        shutil.copy2(A / f, root / f) if (A / f).exists() else None
    shutil.copy2(C, root / C.name)
    (root / "complete").touch()
    return root


def restore(name):
    check(re.fullmatch(r"20\d{6}-\d{6}-\d{6}", name), "备份名无效")
    root = A / "backups" / name
    check((root / "complete").exists(), "备份不完整")
    backup()
    for p in root.glob("????-??-??.db"):
        with closing(db(p)) as c:
            check(c.execute("pragma quick_check").fetchone()[0] == "ok", "数据库损坏")
        shutil.copy2(p, D / (p.name + ".restore"))
        (D / (p.name + ".restore")).replace(D / p.name)


def test(f):
    u = f["url"]
    for i in range(4):
        a = url.urlsplit(u)
        check(
            a.scheme == "https"
            and a.hostname
            and not a.username
            and a.port in (None, 443),
            "仅支持公开 HTTPS 地址",
        )
        check(
            all(
                ipaddress.ip_address(x[4][0]).is_global
                for x in socket.getaddrinfo(a.hostname, 443)
            ),
            "不支持内部地址",
        )
        with requests.get(
            u,
            timeout=10,
            allow_redirects=False,
            stream=True,
            headers={
                "User-Agent": "TrendRadar/2.0 RSS Reader (https://github.com/trendradar)"
            },
        ) as r:
            if r.is_redirect:
                u = url.urljoin(u, r.headers["location"])
                continue
            r.raise_for_status()
            raw = b""
            for data in r.iter_content(65536):
                raw += data
                check(len(raw) < 8000000, "订阅体积超过限制")
            n = (
                len(industry_sources.parse(f["id"], raw.decode("utf-8-sig"), u))
                if f["id"] in industry_sources.pages
                else len(feedparser.parse(raw).entries)
            )
            check(n, "未提取到条目，请检查订阅地址")
            return f"连接成功，解析到 {n} 条"
    raise ValueError("重定向次数过多")


def sync_wake(settings=None):
    try:
        smart.apply(state()["times"], briefing.info(), settings)
    except Exception as exc:
        if settings is None:
            raise ValueError(
                "调度已保存，但唤醒同步失败，请到采集调度重新保存智能唤醒"
            ) from exc
        raise


def panel_state():
    result = state()
    result["brief"] = briefing.info()
    try:
        result["wake"] = smart.info(result["times"], result["brief"])
    except Exception:
        result["wake"] = None
    return result


def action(o):
    cmd = o["cmd"]
    key = o.get("id", "")
    if cmd == "wake":
        sync_wake(o)
        return "唤醒设置已保存，系统将在约 20 秒内同步"
    if cmd == "briefing":
        briefing.update(o)
        sync_wake()
        return "已保存简报偏好及调度"
    if cmd == "resend":
        check(re.fullmatch(r"20[0-9]{2}-[0-9]{2}-[0-9]{2}", key), "日期错误")
        folder = B / "evening/issues" / key
        info = resend.snapshot(folder)
        check(info["targets"] and briefing.configured(), "请先配置发件邮箱和收件人")
        check(info["ready"] or key == date.today().isoformat(), "仅可重新生成今日简报")
        check(
            info["token"] == o.get("token") and not info["pending"],
            "状态已变或投递待确认，请刷新并核对",
        )
        choice = o.get("choice", "all")
        check(
            choice == "all" or choice in map(str, range(len(info["targets"]))),
            "无效的收件地址",
        )
        with (B / "logs/evening.log").open("a") as f:
            proc = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(B / "evening/resend.py"),
                    key,
                    info["token"],
                    choice,
                ],
                stdout=f,
                stderr=f,
            )
        check(proc.returncode == 0, "未全部确认，请查看运行日志和投递状态")
        return f"邮件服务器已接受本次 {len(info['targets']) if choice == 'all' else 1} 封邮件"
    if cmd == "issue":
        check(re.fullmatch(r"20[0-9]{2}-[0-9]{2}-[0-9]{2}", key), "日期错误")
        folder = B / "evening/issues" / key
        subprocess.run(
            [
                "/usr/bin/open",
                str(
                    folder
                    / ("简报.html" if (folder / "简报.html").exists() else "晚读.html")
                ),
            ],
            check=True,
        )
        return "已打开简报"
    if cmd == "star":
        v = set(read(A / "stars.json", []))
        v.symmetric_difference_update([o["url"]])
        save(A / "stars.json", sorted(v))
        return "收藏已更新"
    if cmd == "open":
        path = {
            "report": O / "html/latest/current.html",
            "db": D,
            "backup": A / "backups",
            "config": C.parent,
            "log": B / "logs/scheduled.log",
        }[key]
        if key == "backup":
            path.mkdir(exist_ok=True)
        check(path.exists(), "暂无文件")
        subprocess.run(["/usr/bin/open", str(path)], check=True)
        return "已打开"
    loaded, busy = status()
    check(not busy, "采集正在运行，请稍后再试")
    if cmd == "run":
        global manual
        if loaded:
            check(run("kickstart", T + "/" + L).returncode == 0, "启动失败")
        else:
            manual = subprocess.Popen([str(B / "collect")], cwd=B)
        return "已开始采集"
    if cmd == "schedule":
        schedule(o["times"])
        sync_wake()
    elif cmd == "backup":
        backup()
    elif cmd == "restore":
        restore(key)
    elif cmd == "retention":
        change(days=int(o["days"]))
    elif cmd == "clean":
        cutoff = date.fromisoformat(o["before"])
        check(cutoff <= date.today(), "不可清理今天的数据")
        paths = [p for p in dbs() if p.stem < str(cutoff)]
        check(paths, "没有符合条件的数据库")
        backup()
        for p in paths:
            p.unlink()
        return "已备份并清理 " + str(len(paths)) + " 个日库"
    elif cmd in ("feed", "toggle", "delete"):
        fs = cfg()["rss"]["feeds"]
        f = next((a for a in fs if a["id"] == key), None)
        if cmd == "feed":
            if not key:
                key = "custom-" + secrets.token_hex(5)
                f = {"id": key}
                fs.append(f)
            check(f is not None and 0 < len(o["name"].strip()) <= 65, "请填写名称")
            f["name"] = o["name"].strip()
            if key not in industry_sources.pages and f.get("url") != o["url"]:
                f["url"] = o["url"].strip()
                test(f)
            g = read(A / "groups.json", {})
            g[key] = o["group"][:24]
            save(A / "groups.json", g)
        elif cmd == "toggle":
            f["enabled"] = not f.get("enabled", True)
        else:
            fs.remove(f)
        check(any(a.get("enabled", True) for a in fs), "请至少保留一个启用的来源")
        change(fs)
    else:
        raise ValueError("未知操作")
    return "已保存"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, data, kind="application/json", code=200):
        if kind == "application/json":
            data = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'",
        )
        if len(data) > 8000 and "gzip" in self.headers.get("Accept-Encoding", ""):
            data = gzip.compress(data, compresslevel=2)
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.headers.get("Host") != host:
            return self.send_error(403)
        if self.path in ("/app.js", "/style.css"):
            kind = "application/javascript" if self.path == "/app.js" else "text/css"
            return self.send((P / self.path[1:]).read_bytes(), kind + "; charset=utf-8")
        if self.path == "/":
            return self.send(
                (P / "index.html").read_bytes().replace(b"__TOKEN__", token.encode()),
                "text/html; charset=utf-8",
            )
        if self.path.startswith("/sample-photo/"):
            for _, _, pic in sample.archive():
                if (
                    pic
                    and self.path == "/sample-photo/" + pic.parent.name + "/" + pic.name
                ):
                    return self.send(pic.read_bytes(), "image/jpeg")
            return self.send_error(404)
        if self.path == "/health":
            return self.send({"app": "trendradar-panel"})
        self.send_error(404)

    def do_POST(self):
        if (
            self.headers.get("Host") != host
            or self.headers.get("X-Panel") != token
            or self.headers.get("Origin") not in (None, "http://" + host)
        ):
            return self.send_error(403)
        try:
            n = int(self.headers["Content-Length"])
            check(0 < n <= 12_000_000, "请求过大")
            o = json.loads(self.rfile.read(n))
            if o["cmd"] == "sample":
                return self.send(sample.preview(o["settings"]))
            if o["cmd"] == "stop":
                self.send({"msg": "管理台已停止"})
                self.wfile.flush()
                self.server.shutdown()
                return
            if o["cmd"] == "xlsx":
                b = io.BytesIO()
                with xlsxwriter.Workbook(
                    b,
                    {
                        "in_memory": True,
                        "strings_to_formulas": False,
                        "strings_to_urls": False,
                    },
                ) as w:
                    sh = w.add_worksheet("资讯")
                    sh.freeze_panes(1, 0)
                    for j, width in enumerate([17, 22, 70, 85, 70]):
                        sh.set_column(j, j, width)
                    sh.write_row(
                        0,
                        0,
                        ["发布日期", "来源", "标题", "摘要", "链接"],
                        w.add_format(
                            {"bold": 1, "bg_color": "#19304D", "font_color": "white"}
                        ),
                    )
                    for i, row in enumerate(o["rows"], 1):
                        sh.write_row(i, 0, row)
                return self.send(
                    b.getvalue(),
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            if o["cmd"] == "test":
                return self.send(
                    dict(msg=test(next(a for a in feeds() if a["id"] == o["id"])))
                )
            if o["cmd"] == "resend":
                return self.send(dict(msg=action(o)))
            with lock:
                if o["cmd"] == "state":
                    issues = []
                    for path in sorted(
                        (B / "evening/issues").glob("20*/*.html"), reverse=True
                    )[:30]:
                        r = read(path.parent / "sent.json", {})
                        delivery = read(path.parent / "delivery.json", {})
                        issues.append(
                            [
                                path.parent.name,
                                r.get("at", ""),
                                r.get("subject", "预览稿"),
                                list(delivery.values()),
                                resend.snapshot(path.parent),
                            ]
                        )
                    events = []
                    try:
                        with (B / "logs/briefing.jsonl").open("rb") as f:
                            f.seek(max(0, os.fstat(f.fileno()).st_size - 65536))
                            for line in f.readlines()[-80:][::-1]:
                                try:
                                    events.append(json.loads(line))
                                except ValueError:
                                    continue
                    except OSError:
                        pass
                    return self.send(
                        dict(
                            panel_state(),
                            issues=issues,
                            events=events,
                            todayIssue=resend.snapshot(
                                B / "evening/issues" / date.today().isoformat()
                            ),
                        )
                    )
                if o["cmd"] == "progress":
                    log = B / "logs/scheduled.log"
                    return self.send(
                        dict(
                            job=status(),
                            log=log.read_text(errors="replace")[-4500:]
                            if log.exists()
                            else "",
                        )
                    )
                self.send(dict(msg=action(o)))
        except Exception as e:
            self.send({"error": str(e)[:270]}, code=400)


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 18739
    host = "127.0.0.1:" + str(port)
    target = "http://" + host + "/"
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    except OSError:
        if len(sys.argv) > 1:
            raise
        local = requests.Session()
        local.trust_env = False
        if (
            local.get(target + "health", timeout=2).json().get("app")
            == "trendradar-panel"
        ):
            subprocess.run(["open", target])
            sys.exit()
        raise
    print(
        "TrendRadar 管理台  "
        + target
        + "    按 Control+C 停止管理台，定时任务不受影响。",
        flush=True,
    )
    if len(sys.argv) == 1:
        subprocess.Popen(["open", target])
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
