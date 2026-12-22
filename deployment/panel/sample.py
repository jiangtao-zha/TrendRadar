import html
import json
from pathlib import Path

import events
from preferences import normalize, tokens

from editor import inline, instruction, rank

E = Path(__file__).resolve().parents[1] / "evening"


def archive():
    rows = []
    for folder in sorted((E / "issues").glob("20*"), reverse=True)[:30]:
        try:
            if not (folder / "sent.json").exists():
                continue
            refs = {
                x["id"]: x for x in json.loads((folder / "evidence.json").read_text())
            }
            trends = folder / "trends.json"
            insights = json.loads(trends.read_text()) if trends.exists() else []
            singles = {i["id"]: i for i in insights if i.get("kind") == "item"}
            groups = {i["section"]: i for i in insights if i.get("kind") == "group"}
            for v in json.loads((folder / "stories.json").read_text()):
                x = refs[v["id"]]
                x["_single"] = singles.get(v["id"])
                x["_group"] = groups.get(x.get("section"))
                x["_day"] = folder.name
                photo = folder / f"photo-{v['id']}.jpg"
                rows.append((x, v, photo if photo.is_file() else None))
        except (ValueError, OSError, KeyError):
            continue
    return rows


def preview(raw):
    s = normalize({**json.loads((E / "settings.json").read_text()), **raw})
    esc = html.escape
    n = s["count"]
    excluded = [k.casefold() for k in tokens(s["exclude"])]
    pool = [
        r for r in archive() if not any(k in r[0]["title"].casefold() for k in excluded)
    ]
    rows = sorted(
        pool,
        key=lambda r: rank(r[0], s, r[0]["date"])["score"]
        + (8 if r[2] and s["image"] else 0),
        reverse=True,
    )
    photos = {x["url"]: pic for x, v, pic in rows}
    deduped, _ = events.collapse([(x, v) for x, v, pic in rows], limit=n)
    if s["tiers"]:
        deduped = events.grouped(deduped)
    rows = [(x, v, photos[x["url"]]) for x, v in deduped]
    if not rows:
        return {"body": "暂无已投递的本地示例", "prompt": instruction(s)}
    pieces = []
    last = ""
    seen = {}
    for j, (x, v, pic) in enumerate(rows, 1):
        group = x["section"] if s["tiers"] else ""
        if group != last:
            pieces.append("<h3>" + group + "</h3>")
            last = group
        why = rank(x, s, x["date"])["reason"]
        title = esc(v["title"])
        fact = esc(v["fact"])
        if s["depth"] == "速读":
            fact = fact.split("。")[0][:44] + "…"
        elif s["depth"] == "标准" and len(fact) > 70:
            fact = fact[:70] + "…"
        part = f"<article><small>{j:02}　{esc(x['source'])} · {esc(x['date'])}</small><h2>{title}</h2>"
        if s["reasons"]:
            part += '<div class="why">推荐依据 · ' + esc(why) + "</div>"
        if s["image"] and pic and j <= 3:
            part += (
                f'<img alt="原文配图" src="/sample-photo/{pic.parent.name}/{pic.name}"><small>'
                + esc(x.get("caption", ""))
                + "</small>"
            )
        part += "<p>" + fact + "</p>"
        if s["impact"]:
            part += (
                "<p><b>产业影响　</b>"
                + esc(
                    v["impact"] if s["depth"] == "深度" else v["impact"].split("。")[0]
                )
                + "</p>"
            )
        seen.setdefault(group, []).append((x, v))
        part += inline(x.get("_single"), s)[0]
        if s["quote"]:
            part += "<small>原文摘录　" + esc(v["evidence"]) + "</small>"
        pieces.append(part + '<div class="why">查看原文 ↗</div></article>')
        if group and (j == len(rows) or rows[j][0]["section"] != group):
            members = {(r["_day"], r["id"]) for r, _ in seen[group]}
            for r, _ in seen[group]:
                trend = r.get("_group")
                if trend and all((r["_day"], idx) in members for idx in trend["ids"]):
                    pieces.append(inline(trend, s)[0])
                    break
    return dict(body="".join(pieces), prompt=instruction(s), n=len(rows))
