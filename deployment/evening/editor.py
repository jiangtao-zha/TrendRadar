import html
import math
import re
from collections import Counter
from difflib import SequenceMatcher
from urllib.parse import urlsplit

from checks import numbers
from preferences import TOPICS

PATTERNS = [
    "政策|条例|指南|标准|意见|通知|规划|监管|regulation",
    "突破|首次|首创|研发|攻克|breakthrough",
    "投产|量产|下线|投运|交付|production",
    "数据|同比|环比|统计|增长|增速|growth",
    "并购|融资|收购|投资轮|funding",
    "新品|发布会|发布新|推出|launch",
    "展会|论坛|大会|座谈|调研|峰会|summit",
]


def rank(x, s, today, ai=None):
    t = x["title"]
    summary = x.get("summary", "")
    matches = [
        (n * (1 if k.casefold() in t.casefold() else 0.45), k)
        for k, n in s["weights"].items()
        if k.casefold() in (t + " " + summary).casefold()
    ]
    strength, key = max(matches, default=(0, ""))
    topics = [k for k in s["topics"] if re.search(TOPICS[k], t, re.I)]
    event = next(
        (k for k, p in zip(s["events"], PATTERNS) if re.search(p, t, re.I)), None
    )
    official = (
        x["feed"]
        in "gov miit miitnotice ndrc ndrcp stats statsjd mof most mosttz".split()
    )
    science = x["feed"] in "cas mit nature ieee arxiv".split()
    quality = 15 if official else 12 if science else 9 if summary else 6
    preference = min(
        25,
        3 * strength
        + min(10, 7 * len(topics))
        + (
            3
            if (official and s["source"] == "官方优先")
            or (science and s["source"] == "科研优先")
            else 0
        ),
    )
    impact = 10
    fresh = 6 if x["date"] == str(today) else 3
    importance = 15
    if ai:

        def value(k, default):
            z = ai.get(k)
            return z if type(z) == int and 0 <= z <= 5 else default

        importance = value("importance", 3) * 5
        impact = value("impact", 2) * 4
        fresh = min(10, fresh + value("increment", 2))
    weight = s["events"].get(event, 3)
    score = round(3 * weight + importance * 0.6 + preference + impact + quality + fresh)
    reason = (
        " · ".join(
            filter(
                None,
                [
                    event,
                    key or next(iter(topics), ""),
                    "官方原文" if official else "科研来源" if science else "",
                ],
            )
        )
        or "综合选题"
    )
    return dict(score=score, reason=reason, event=event or "其他")


def tier(i, n):
    if i <= max(1, round(n * 0.25)):
        return "今日必读"
    if i <= max(2, round(n * 0.58)):
        return "重点关注"
    return "行业动态"


LENSES = {
    "产业链": "沿上下游分析成本、订单与议价权如何变化。指出可能受益的环节和最先遇到的瓶颈。",
    "政策落地": "区分征求意见、指导性文件和强制要求。分析适用对象、执行条件与下一份值得关注的文件。",
    "技术路线": "对比现有技术路径，区分论文、样机、量产和商业化，解释成本、良率或可靠性瓶颈。",
    "市场供需": "区分意向订单与实际交付，分析供需错配可能如何影响产能利用、库存和价格。",
}


def instruction(s):
    size = "80–150" if s["analysis"] == "深入" else "45–80"
    return "\n".join(
        [
            s["horizon"] + " · " + s["lens"] + "。" + LENSES[s["lens"]],
            "以专业产业编辑的口吻写短评。整期最多五条重点洞察、三组行业研判，允许都不写。每段"
            + size
            + "字，不加小标题。",
            "重点洞察仅限标记 eligible 的重点资讯。必须结合 related 中另一来源的具体新增事实，说明它改变了对原新闻的哪项判断。转载和同一事实不算新增证据。",
            "行业研判只比较同一个非空 section 中至少两个独立事件，点出两者如何相互印证或形成张力，推导一条任何单篇都给不出的结论。同一大类但没有直接联系的不要写。",
            "把必要事实自然融入推理。明确受影响对象、原因、时间和结论成立的前提。不要重复正文、产业影响或其他短评。禁止写事实依据段、跟踪指标、反向信号、材料局限说明、空洞套话或行动建议。",
            ("用户补充要求：" + s["question"].strip()) if s["question"].strip() else "",
            "仅使用输入材料，不补造数字、来源或确定性。依据不足直接跳过，不解释为什么跳过。",
        ]
    ).strip()


def terms(text):
    words = set(re.findall("[a-z][a-z0-9-]{2,}", text.lower()))
    for run in re.findall("[一-鿿]+", text):
        words.update(run[i : i + 2] for i in range(len(run) - 1))
        words.update(run[i : i + 3] for i in range(len(run) - 2))
    return words - {
        "中国",
        "我国",
        "发展",
        "产业",
        "企业",
        "推动",
        "行业",
        "实现",
        "扩大",
        "公司",
        "提升",
        "发布",
        "加快",
        "建设",
        "技术",
        "市场",
        "创新",
        "经济",
        "生产",
        "推进",
        "全球",
        "增长",
        "同比",
        "第一",
        "项目",
        "全国",
        "国内",
        "记者",
        "报道",
        "今年",
        "产品",
        "大会",
        "投资",
        "智能",
        "国际",
        "合作",
        "相关",
        "科技",
    }


SPECIFIC = set(
    "机器人 具身智能 盾构 芯片 半导体 工业互联网 航空制造 无人驾驶 自动驾驶 量子 光伏 储能 电池 人形机器人 工业软件 oled 预算 财政 央行 算力 大模型 光刻机 深海 稀土".lower().split()
)


def related(stories, selected, pool):
    corpus = {
        x["url"]: x
        for x in [*pool, *selected]
        if x.get("url", "").startswith("https://")
    }
    meta = {x["id"]: x for x in selected}
    docs = []
    freq = Counter()
    for x in corpus.values():
        text = (x.get("body") or x.get("summary") or "")[:480]
        if len(text) < 16:
            continue
        head = terms(x["title"])
        tokens = head | terms(text)
        docs.append((x, head, tokens, text))
        freq.update(tokens)
    out = {}
    for v in stories:
        key = v["id"]
        primary = meta[key]
        focus = terms(v["title"] + " " + primary["title"])
        allwords = focus | terms(v["fact"])
        subject = (v["title"] + " " + primary["title"]).lower()
        anchors = {k for k in SPECIFIC if k in subject}
        hits = []
        for x, head, tokens, text in docs:
            if x["url"] == primary["url"] or x["source"] == primary["source"]:
                continue
            overlap = tokens & allwords
            same = focus & head
            anchor = any(k in (x["title"] + " " + text).lower() for k in anchors)
            specific = {
                t for t in same if len(t) >= 3 and freq[t] <= max(3, len(docs) * 0.03)
            }
            if anchors and not anchor:
                continue
            if not anchors and not (len(specific) >= 2 and len(same) >= 4):
                continue
            if len(overlap) < 2 and not (anchor and same):
                continue
            score = (
                40 * len(specific)
                + 20 * anchor
                + sum(
                    (1 + (t in head) + (t in focus)) * math.log(1 + len(docs) / freq[t])
                    for t in overlap
                )
            )
            hits.append((score, x, text))
        group = []
        names = set()
        hosts = set()
        titles = []
        texts = []
        for x, text in [
            (primary, primary.get("body") or primary.get("summary") or "")
        ] + [(x, t) for _, x, t in sorted(hits, key=lambda a: -a[0])]:
            host = urlsplit(x["url"]).hostname
            if host in hosts or x["source"] in names:
                continue
            if any(SequenceMatcher(None, x["title"], t).ratio() > 0.76 for t in titles):
                continue
            if text and any(
                SequenceMatcher(None, text[:150], t[:150]).ratio() > 0.78 for t in texts
            ):
                continue
            if names:
                group.append(
                    dict(
                        source=x["source"],
                        date=x["date"],
                        title=x["title"],
                        url=x["url"],
                        text=text,
                    )
                )
            names.add(x["source"])
            hosts.add(host)
            titles.append(x["title"])
            texts.append(text)
            if len(group) == 4:
                break
        out[key] = group
    return out


def similar(a, b):
    a, b = (re.sub(r"[^一-鿿a-z0-9]", "", x.casefold()) for x in (a, b))
    if min(len(a), len(b)) < 10:
        return False
    if a in b or b in a:
        return True
    return SequenceMatcher(None, a, b, autojunk=False).ratio() > 0.66


def domain(url):
    host = urlsplit(url).hostname or ""
    return host.lower().removeprefix("www.")


def evidence(row, source):
    refs = row.get("refs")
    if not isinstance(refs, list) or not 1 <= len(refs) <= 2:
        return []
    used = {}
    for r in refs:
        if not isinstance(r, dict):
            return []
        i = r.get("index")
        quote = r.get("quote")
        if type(i) != int or not 1 <= i <= len(source["related"]) or i in used:
            return []
        ref = source["related"][i - 1]
        if (
            not isinstance(quote, str)
            or not 8 <= len(quote.strip()) <= 180
            or quote not in ref["text"]
        ):
            return []
        if quote in source["fact"] + source["evidence"] or similar(
            quote, source["evidence"]
        ):
            return []
        if ref["source"] == source["source"] or domain(ref["url"]) == domain(
            source["url"]
        ):
            return []
        used[i] = {k: ref[k] for k in ("url", "source", "title", "date")} | {
            "quote": quote
        }
    return list(used.values())


def valid_text(text, s, inputs, refs, accepted):
    if not isinstance(text, str) or not 20 <= len(text) <= (
        150 if s["analysis"] == "深入" else 80
    ):
        return False
    if re.search(
        "事实依据|反向信号|跟踪指标|暂无|无法判断|不足以|材料不足|材料有限|值得关注|持续关注|有待观察|提供的材料|所附材料|未提供|不予引用|https?://",
        text,
    ):
        return False
    phrases = [v[k] for v in inputs for k in ("fact", "impact", "title")]
    if any(similar(text, p) for p in phrases + accepted):
        return False
    source = (
        " ".join(v[k] for v in inputs for k in ("fact", "title", "evidence"))
        + " "
        + " ".join(x.get("quote", "") for x in refs)
    )
    return not (numbers(text) - numbers(source))


def analyze(stories, s, model, log, selected, pool):
    if not s["trend"] or not stories:
        return []
    import events

    meta = {x["id"]: x for x in selected}
    ranked = sorted(stories, key=lambda v: meta[v["id"]].get("score", 0), reverse=True)
    top = ranked[: min(5, max(1, math.ceil(len(stories) / 4)))]
    urls = {events.urlkey(x["url"]) for x in selected}
    try:
        links = related(top, selected, pool)
    except Exception as err:
        log("警告", "关联检索失败 · " + type(err).__name__)
        links = {}
    data = {}
    for v in stories:
        x = meta[v["id"]]
        candidates = [
            r
            for r in links.get(v["id"], [])
            if events.urlkey(r["url"]) not in urls
            and not events.same(events.item(x, v), events.item(r))
        ]
        group = x.get("section") if s["tiers"] else ""
        if group == events.OTHER:
            group = ""
        data[v["id"]] = {
            k: v[k] for k in ("id", "title", "fact", "impact", "evidence")
        } | dict(
            source=x["source"],
            url=x["url"],
            section=group,
            eligible=bool(candidates),
            related=candidates[:3],
        )
    if not any(x["eligible"] for x in data.values()) and not any(
        k and n >= 2 for k, n in Counter(x["section"] for x in data.values()).items()
    ):
        return []
    prompt = (
        instruction(s)
        + """
仅返回 JSON {"items":[{"id":整数,"text":"单段洞察","refs":[{"index":整数,"quote":"逐字摘录"}]}],"groups":[{"ids":[整数,整数],"text":"单段研判"}]}。
items 每项需引用自身 related 数组中一到两条材料，index 从 1 开始，quote 须为 text 中 8–180 字连续原文，不要在洞察正文里重复摘录。groups 仅依据 ids 中两至四篇正文的事实。两类都按重要性降序。"""
    )
    try:
        answer = model(prompt, list(data.values()), 4600)
        if not isinstance(answer, dict):
            raise ValueError("格式错误")
    except Exception as err:
        log("警告", "趋势分析请求异常，保留简报 · " + type(err).__name__)
        return []
    results = []
    accepted = []
    groups = set()
    items = set()
    for kind in ("groups", "items"):
        rows = answer.get(kind, [])
        if not isinstance(rows, list):
            continue
        for row in rows:
            if not isinstance(row, dict):
                continue
            ids = row.get("ids") if kind == "groups" else [row.get("id")]
            if not isinstance(ids, list) or not all(
                type(i) == int and i in data for i in ids
            ):
                continue
            inputs = [data[i] for i in ids]
            if kind == "groups":
                if (
                    not 2 <= len(ids) <= 4
                    or len(set(ids)) != len(ids)
                    or len(groups) >= 3
                ):
                    continue
                group = inputs[0]["section"]
                if (
                    not group
                    or group in groups
                    or any(x["section"] != group for x in inputs)
                ):
                    continue
                if len({events.urlkey(x["url"]) for x in inputs}) < 2:
                    continue
                refs = [
                    {k: meta[i][k] for k in ("source", "url", "title", "date")}
                    for i in ids
                ]
                entry = dict(kind="group", section=group, ids=ids)
            else:
                x = inputs[0]
                if not x["eligible"] or x["id"] in items or len(items) >= 5:
                    continue
                refs = evidence(row, x)
                if not refs:
                    continue
                entry = dict(kind="item", id=x["id"])
            text = row.get("text")
            if not valid_text(text, s, inputs, refs, accepted):
                continue
            if kind == "groups":
                groups.add(group)
            else:
                items.add(x["id"])
            accepted.append(text)
            results.append(entry | dict(text=text, refs=refs))
    log("通过", f"重点洞察 {len(items)} 条，行业研判 {len(groups)} 组")
    return results


def inline(v, s):
    if not s["trend"] or not v or not v.get("text"):
        return "", ""
    group = v.get("kind") == "group"
    if group and not s["tiers"]:
        return "", ""
    title = (v["section"] + " · 行业研判") if group else "重点洞察"
    title += " · " + s["lens"] + " · " + s["horizon"]
    bg, fg, accent = (
        ("#153946", "#f4faf9", "#97dfcb")
        if group
        else ("#e7f1ec", "#143d35", "#116d58")
    )
    out = (
        f'<div class="trendItem" style="background:{bg};padding:14px 16px;margin:12px 0 16px;color:{fg};font-size:15px;line-height:1.75;border-left:3px solid #167462"><strong style="font-size:13px;color:{accent}">'
        + html.escape(title)
        + '</strong><div style="margin-top:5px">'
        + html.escape(v["text"])
        + "</div>"
    )
    plain = title + "\n" + v["text"]
    for i, r in enumerate(v.get("refs", []), 1):
        if not r["url"].startswith("https://"):
            continue
        name = f"{i} · {r['source']}"
        out += (
            f'<a style="display:inline-block;margin:6px 12px 0 0;font-size:12px;color:{accent}" href="'
            + html.escape(r["url"])
            + '">'
            + html.escape(name)
            + " ↗</a>"
        )
        plain += "\n" + name + " " + r["url"]
    return out + "</div>", plain
