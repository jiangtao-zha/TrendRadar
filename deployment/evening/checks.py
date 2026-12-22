import re
from decimal import Decimal

# Only accept well-formed thousands groups. Preserve percentages and signed values.
NUMBER = re.compile(
    r"(?<![\d.])(?:[+−-](?<!\d[+−-]))?(?:\d{1,3}(?:,\d{3})+(?!\d)|\d+)(?:\.\d+)?(?:[ \t]*[%％‰])?"
)


def numbers(text):
    result = set()
    for m in NUMBER.finditer(text):
        raw = m.group().replace(",", "").replace("−", "-").replace("％", "%")
        unit = raw[-1] if raw[-1] in "%‰" else ""
        result.add((Decimal(raw.rstrip("%‰")), unit))
    return result


def problem(x, v):
    keys = (
        ("title", "fact", "impact", "evidence")
        if v.get("impact") != ""
        else ("title", "fact", "evidence")
    )
    if not all(isinstance(v.get(k), str) and v[k].strip() for k in keys):
        return "缺少内容"
    if not x.get("url", "").startswith("https://"):
        return "原文链接无效"
    fields = [x.get(k) or "" for k in ("title", "body", "summary")]
    quote = v["evidence"].strip('“”" ')
    if len(quote) < 6 or not any(quote in field for field in fields):
        return "摘录与原文不符"
    if numbers(" ".join(v[k] for k in keys[:-1])) - numbers(" ".join(fields)):
        return "数字或百分号与原文不符"
    return ""
