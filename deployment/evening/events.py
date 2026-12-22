"""Event matching and stable section order for the digest and local preview."""

import json
import re
import unicodedata
from datetime import timedelta
from difflib import SequenceMatcher
from functools import lru_cache
from urllib.parse import parse_qsl, urlencode, urlsplit

TOPICS = {
    "半导体与显示": "芯片|半导体|光刻|晶圆|封装|显存|基板|显示面板|oled|gpu|chip|semiconductor|nvidia",
    "机器人与智能制造": "机器人|具身|机械臂|物理AI|物理人工智能|工业AI|工业人工智能|智能制造|工业互联网|robot",
    "能源与低碳": "电池|零碳|用电量|核电|电网|光伏|储能|油气|碳排放|氢能|绿电|电站|能源|排放|battery|solar|energy",
    "通信与数据基础设施": "[56]G|通信|数据中心|算力设施|数据基础设施|数据出境|出境监管|数据跨境|卫星互联网|电信",
    "人工智能与算力": "人工智能|AI|智能体|智能枢纽|大模型|算力|GPT|智源|机器学习|Anthropic|agent",
    "交通与重大工程": "盾构|隧道|联运|铁路|汽车|无人驾驶|港口|高铁|交通|航空|大飞机|[cC]919|船舶|航天|深水|robotaxi",
    "经济与贸易": "经济|贸易|外贸|进出口|自贸|财政|预算|债务|利率|央行|统计|GDP|LPR|制造业增加值|消费|金融",
    "先进制造与材料": "材料|合金|金属|工业|制造|机床|装备|产线|医疗|光子CT|磁材|稀土|设备",
    "政策与产业治理": "标准|国务院|印发|政策|管理办法|实施意见|改革|试点|监管|规划|征求意见",
}
OTHER = "其他产业动态"


def section(x, story=None):
    if x.get("topic") in TOPICS:
        return x["topic"]
    if re.search("新材料|硬质合金|稀有金属", x["title"]):
        return "先进制造与材料"
    for title in [(story or {}).get("title", ""), x["title"]]:
        for topic, rx in TOPICS.items():
            if re.search(rx, title, re.I):
                return topic
    return OTHER


def urlkey(url):
    a = urlsplit(url)
    q = sorted(
        (k, v)
        for k, v in parse_qsl(a.query)
        if not k.lower().startswith(("utm_", "spm", "fbclid", "gclid", "at_", "share_"))
    )
    return (a.hostname, a.path.rstrip("/"), urlencode(q))


@lru_cache(5000)
def norm(t):
    t = unicodedata.normalize("NFKC", t).lower()
    for a, b in [
        ("人工智能", "ai"),
        ("ai chip", "ai芯片"),
        ("export restrictions", "出口限制"),
        ("出口管制", "出口限制"),
        ("生产线", "产线"),
        ("amoled", "oled"),
        ("正式", ""),
        ("投入实体化运行", "实体化运行"),
        ("北京市", "北京"),
        ("湖北武汉", "武汉"),
        ("场景技术试验", "试验"),
        ("技术试验", "试验"),
        ("宣布", ""),
        ("启动了", "启动"),
    ]:
        t = t.replace(a, b)
    return re.sub(r"[^a-z0-9一-鿿.]", "", t)


def contains(a, b):
    if min(len(a), len(b)) < 8:
        return False
    if a in b or b in a:
        return True
    m = SequenceMatcher(None, a, b, autojunk=False)
    return m.ratio() >= 0.81 or (
        min(len(a), len(b)) >= 10
        and sum(k.size for k in m.get_matching_blocks()) >= 0.92 * min(len(a), len(b))
        and m.ratio() >= 0.55
    )


def conflict(a, b):
    for rx in (
        r"\d{4}年",
        r"\d{1,2}月",
        r"第[一二三四五六七八九十\d]+阶段",
        r"\d+(?:\.\d+)?代",
        r"\d+(?:\.\d+)?(?:mw|gw|兆瓦|亿元|万吨)",
        r"[456]g",
    ):
        l = set(re.findall(rx, a))
        r = set(re.findall(rx, b))
        if l and r and l.isdisjoint(r):
            return True
    steps = [
        "征求意见|草案",
        "正式实施|施行|生效",
        "试验启动|启动试验|启动测试",
        "点亮",
        "量产|投产",
        "开工|动工",
        "并网",
        "交付",
        "获批|批准",
        "签约",
        "第二阶段|下一阶段",
    ]

    def step(t):
        return {i for i, rx in enumerate(steps) if re.search(rx, t)}

    left, right = step(a), step(b)
    return bool(left and right and not left & right)


def item(x, story=None):
    titles = [norm(x["title"])]
    if story:
        titles.append(norm(story["title"]))
    raw = (story or {}).get("fact") or x.get("summary") or ""
    body = norm(re.split("欢迎关注|微信公众号|扫码关注|更多精彩内容", raw)[0])[:190]
    return (urlkey(x["url"]), titles, body, norm(x.get("event_key", "")))


@lru_cache(4000)
def grams(text):
    return frozenset(text[i : i + 2] for i in range(len(text) - 1))


def same(a, b):
    if a[0] == b[0]:
        return True
    left, right = a[1][0], b[1][0]
    if conflict(left, right):
        return False
    if len(a[3]) >= 8 and a[3] == b[3]:
        return True
    if not any(grams(t) & grams(u) for t in a[1] for u in b[1]):
        return False
    for rx in [
        r"在([一-鿿]{2,6})(?:启动|开园|投产|开工)",
        r"(\d+(?:\.\d+)?)(?:兆瓦|亿元|万吨)",
    ]:
        l = re.search(rx, left)
        r = re.search(rx, right)
        if l and r and l[1] != r[1] and l[1] not in r[1] and r[1] not in l[1]:
            return False
    if any(contains(t, u) for t in a[1] for u in b[1]):
        return True
    if len(a[1]) > 1 and len(b[1]) > 1 and conflict(a[1][-1], b[1][-1]):
        return False
    if (
        min(len(a[2]), len(b[2])) >= 45
        and len(grams(a[2]) & grams(b[2])) >= 24
        and SequenceMatcher(None, a[2], b[2]).ratio() > 0.86
    ):
        return True
    for t in a[1]:
        for u in b[1]:
            if "试验" in t and "试验" in u and "启动" in t and "启动" in u:
                if set(re.findall(r"[456]g[一-鿿]{2,6}试验", t)) & set(
                    re.findall(r"[456]g[一-鿿]{2,6}试验", u)
                ):
                    return True
            common = SequenceMatcher(None, t, u, autojunk=False).find_longest_match()
            phrase = t[common.a : common.a + common.size]
            if len(phrase) >= 6 and re.search(
                "点亮|开园|实体化运行|首飞|并网|揭牌|试验启动|出口限制法案", phrase
            ):
                if len(phrase) >= 9 or (
                    len(phrase) >= 6 and len(phrase) / min(len(t), len(u)) > 0.6
                ):
                    return True
            if len(phrase) >= 7 and re.search("合作组织|产业园|产线|试验", phrase):
                if any(
                    k in t and k in u for k in ["实体化运行", "开园", "点亮", "启动"]
                ):
                    return True
    return False


def history(root, today):
    result = []
    for days in range(1, 4):
        folder = root / str(today - timedelta(days=days))
        if not (folder / "sent.json").is_file():
            continue
        try:
            by = {v["id"]: v for v in json.loads((folder / "stories.json").read_text())}
            for x in json.loads((folder / "evidence.json").read_text()):
                if x["id"] in by:
                    result.append((item(x, by[x["id"]]), by[x["id"]]["title"]))
        except (KeyError, OSError, ValueError):
            continue
    return result


def collapse(rows, previous=(), limit=None):
    kept = []
    keys = []
    dropped = []
    for source, story in rows:
        if limit and len(kept) >= limit:
            break
        x = dict(source)
        x["also"] = list(x.get("also", []))
        key = item(x, story)
        if any(same(key, k) for k, _ in previous):
            dropped.append((x["id"], "往期"))
            continue
        idx = next((i for i, k in enumerate(keys) if same(key, k)), None)
        if idx is None:
            x["section"] = section(x, story)
            keys.append(key)
            kept.append((x, story))
        else:
            main = kept[idx][0]
            dropped.append((x["id"], main["id"]))
            if (
                x["url"].startswith("https://")
                and urlkey(x["url"]) != urlkey(main["url"])
                and x["source"] != main["source"]
                and x["url"] not in [a["url"] for a in main["also"]]
            ):
                main["also"].append({k: x[k] for k in ["url", "source", "title"]})
    return kept, dropped


def grouped(rows):
    groups = {}
    for x, v in rows:
        groups.setdefault(x["section"], []).append((x, v))
    return [r for key in sorted(groups, key=lambda k: k == OTHER) for r in groups[key]]
