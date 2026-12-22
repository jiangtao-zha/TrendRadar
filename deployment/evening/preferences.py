import re
from email.headerregistry import Address

TOPICS = {
    "国家政策": "工信部|国务院|发改委|通知|政策|征求意见|标准|试点|补贴|监管",
    "人工智能": "大模型|人工智能|算力|智能体|LLM|(?<![a-z])AI(?![a-z])|machine learning|agent",
    "半导体": "芯片|光刻|半导体|晶圆|chip|semiconductor|GPU",
    "机器人": "机器人|机械臂|具身|robot|manipulation",
    "先进制造": "装备|工业|智能制造|产线|机床|自动化|manufacturing",
    "能源与储能": "电池|绿电|氢能|光伏|新能源|储能|battery|solar|energy",
    "汽车与交通": "汽车|智驾|电动车|铁路|港口|交通|automotive|vehicle",
    "新材料": "合金|新材料|催化|材料|超导|materials|alloy",
    "航空航天": "卫星|航天|航空|火箭|低空经济|aerospace",
    "经济数据": "统计局|工业增加值|外贸|进出口|统计数据|同比|环比",
}


def tokens(text):
    return [x.strip() for x in re.split("[,，;；、\n]", text) if x.strip()]


def normalize(raw):
    v = dict(raw)
    if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", v.get("time", "")):
        raise ValueError("请选择有效的生成时间")
    result = {}
    for s in v["recipients"]:
        s = s.strip()
        if not s:
            continue
        try:
            if (
                not s.isascii()
                or len(s) > 254
                or not re.fullmatch(
                    r"[A-Za-z0-9._%+'-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+", s
                )
            ):
                raise ValueError()
            a = Address(addr_spec=s)
            if len(a.username) > 64 or any(
                len(x) > 63 or x.startswith("-") or x.endswith("-")
                for x in a.domain.split(".")
            ):
                raise ValueError()
        except Exception:
            raise ValueError("邮箱地址格式有误，请检查：" + s[:70])
        result.setdefault(s.lower(), s)
    if v["enabled"] and not result:
        raise ValueError("请至少保留一个收件地址")
    v["recipients"] = list(result.values())
    v["count"] = bounded(v["count"], 1, 30)
    extra(v)
    for k, choices in [
        ("region", ["国内优先", "国内外均衡", "海外优先"]),
        ("depth", ["速读", "标准", "深度"]),
        ("source", ["综合", "官方优先", "科研优先"]),
    ]:
        if v[k] not in choices:
            raise ValueError("选择无效：" + k)
    if not all(x in TOPICS for x in v["topics"]):
        raise ValueError("请刷新后重选行业")
    for k in ["focus", "priority", "exclude"]:
        if not isinstance(v[k], str) or len(v[k]) > 800:
            raise ValueError("单个文本框最多 800 字")
    for k in ["enabled", "image", "impact", "trend", "quote"]:
        if type(v[k]) != bool:
            raise ValueError("选项类型不正确")
    return {
        k: v[k]
        for k in "time recipients count region source depth topics focus priority exclude enabled image impact trend quote minimum weights events horizon lens analysis question tiers reasons".split()
    }


EVENTS = {
    "政策与标准": 5,
    "技术突破": 5,
    "量产与投产": 4,
    "行业数据": 4,
    "融资并购": 2,
    "产品发布": 2,
    "会议活动": 1,
}


def bounded(x, lo, hi):
    if not re.fullmatch("[0-9]{1,3}", str(x)) or not lo <= int(x) <= hi:
        raise ValueError(f"请输入 {lo}–{hi} 之间的整数")
    return int(x)


def extra(v):
    v["minimum"] = bounded(v.get("minimum", min(v["count"], 8)), 1, v["count"])
    weights = v.get("weights", {x: 4 for x in tokens(v.get("priority", ""))})
    if not isinstance(weights, dict) or len(weights) > 40:
        raise ValueError("关键词最多 40 个")
    v["weights"] = {
        k.strip(): bounded(n, 1, 5) for k, n in weights.items() if k.strip()
    }
    if any(len(k) > 48 for k in v["weights"]):
        raise ValueError("关键词最长 48 字")
    v["priority"] = "，".join(v["weights"])
    v["events"] = {
        k: bounded(v.get("events", {}).get(k, n), 1, 5) for k, n in EVENTS.items()
    }
    for k, choices in [
        ("horizon", ["未来一季度", "未来一年", "未来三年"]),
        ("lens", ["产业链", "政策落地", "技术路线", "市场供需"]),
        ("analysis", ["深入", "简明"]),
    ]:
        v.setdefault(k, choices[0])
        if v[k] not in choices:
            raise ValueError("趋势选项无效")
    for k in ["reasons", "tiers"]:
        v.setdefault(k, True)
        if type(v[k]) != bool:
            raise ValueError("开关无效")
    v.setdefault("question", "")
    if not isinstance(v["question"], str) or len(v["question"]) > 1200:
        raise ValueError("分析指令最多 1200 字")
