"""Offline tests. No real Keychain, launchctl, network or SMTP calls."""

import json
import plistlib
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "evening"), str(ROOT / "panel")]
import briefing
import checks
import daily
import events
import preferences
import resend
import smart

import editor


def defaults(**kwargs):
    data = json.loads((ROOT / "evening/settings.example.json").read_text())
    return preferences.normalize({**data, **kwargs})


def story(i, title):
    return dict(
        id=i,
        source="Source " + str(i),
        url=f"https://example.org/{i}",
        title=title,
        summary=title,
        feed="test",
        date="2026-01-01",
    )


class DigestTests(unittest.TestCase):
    def test_fresh_install_and_limits(self):
        self.assertFalse(defaults()["enabled"])
        self.assertFalse(defaults()["recipients"])
        for invalid in [dict(enabled=True), dict(count=31), dict(count=4, minimum=8)]:
            with self.assertRaises(ValueError):
                defaults(**invalid)
        self.assertEqual(
            defaults(recipients=["a@example.org", "A@example.org"])["recipients"],
            ["a@example.org"],
        )
        self.assertEqual(defaults(count=1, minimum=1)["count"], 1)

    def test_numbers_and_extract(self):
        self.assertEqual(checks.numbers("1,000"), checks.numbers("1000"))
        self.assertNotEqual(checks.numbers("10%"), checks.numbers("10"))
        self.assertNotEqual(checks.numbers("100"), checks.numbers("1"))
        x = story(1, "示例测试产线已通过验收")
        self.assertTrue(
            checks.problem(
                x,
                dict(
                    title=x["title"],
                    fact=x["title"],
                    impact="示例",
                    evidence="未出现在原文中的摘录",
                ),
            )
        )

    def test_event_grouping_and_progress(self):
        a = story(1, "6G工业场景技术试验在湖北武汉启动")
        b = story(2, "6G工业试验启动 全国6G发展加快推进")
        c = story(3, "我国6G技术试验进入第二阶段")
        d = story(4, "储能电站并网")
        kept, removed = events.collapse([(x, None) for x in (a, b, d, c)])
        self.assertEqual(removed, [(2, 1)])
        self.assertEqual([x["id"] for x, _ in events.grouped(kept)], [1, 3, 4])
        self.assertEqual(kept[0][0]["also"][0]["url"], b["url"])

    def test_group_analysis_requires_distinct_evidence(self):
        records = [
            dict(story(i, "测试技术进展"), section="测试行业", score=50) for i in (1, 2)
        ]
        stories = [
            dict(
                id=i,
                title="测试技术进展",
                fact="测试产线开始交付",
                impact="示例",
                evidence="测试产线开始交付",
            )
            for i in (1, 2)
        ]
        text = "若验证周期长于交付周期，供应商可能需要提前准备测试设备。"
        model = lambda *_: dict(
            groups=[
                dict(ids=[1, 1], text=text),
                dict(ids=[1, 2], text=text + "增加99%"),
                dict(ids=[1, 2], text=text),
            ]
        )
        out = editor.analyze(stories, defaults(), model, lambda *_: None, records, [])
        self.assertEqual([x["text"] for x in out], [text])
        self.assertEqual(
            editor.analyze(stories, defaults(tiers=False), model, print, records, []),
            [],
        )

    def test_wake_times(self):
        config = defaults(enabled=True, recipients=["demo@example.org"])
        self.assertEqual(
            smart.encode(["20:00", "08:00", "08:00"], config, 5), [5, 480, 510, 1200]
        )

    def test_foreign_agent_and_rollback(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            config = folder / "settings.json"
            config.write_text(json.dumps(defaults()))
            prior = config.read_bytes()
            agent = folder / "job.plist"
            agent.write_bytes(
                plistlib.dumps(dict(Label=briefing.label, ProgramArguments=["other"]))
            )
            cfg = defaults(enabled=True, recipients=["demo@example.org"])
            with patch.multiple(
                briefing,
                E=folder,
                config=config,
                file=agent,
                configured=lambda: True,
                running=lambda: False,
                ctl=lambda *_: False,
            ):
                with self.assertRaisesRegex(ValueError, "其他安装"):
                    briefing.update(cfg)
                self.assertTrue(agent.exists())
                agent.unlink()
                with self.assertRaisesRegex(ValueError, "加载失败"):
                    briefing.update(cfg)
                self.assertFalse(agent.exists())
                self.assertEqual(config.read_bytes(), prior)

    def test_resend_without_issue_and_partial_delivery(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            recipients = ["one@example.org", "two@example.org"]
            (base / "settings.json").write_text(
                json.dumps(defaults(recipients=recipients))
            )
            folder = base / "issues" / str(date.today())
            with patch.object(resend, "E", base):
                start = resend.snapshot(folder)
                self.assertFalse(start["ready"])
                folder.mkdir(parents=True)
                for name in ["简报.html", "evidence.json", "stories.json"]:
                    (folder / name).write_text("[]")
                delivery = folder / "delivery.json"
                delivery.write_text(
                    json.dumps(dict(zip(recipients, ["accepted", "failed"])))
                )
                info = resend.snapshot(folder)
                self.assertEqual(info["targets"], recipients[1:])
                self.assertNotEqual(info["token"], start["token"])
                delivery.write_text(json.dumps({recipients[0]: "pending"}))
                self.assertTrue(resend.snapshot(folder)["pending"])

    def test_batch_retries_only_failed_item(self):
        inputs = [story(i, f"测试生产线完成验收第{i}期") for i in (1, 2)]
        calls = []

        def fake(prompt, rows, limit):
            calls.append([x["id"] for x in rows])
            return {
                "stories": [
                    dict(
                        id=x["id"],
                        title=x["title"],
                        fact=x["title"],
                        impact="示例",
                        evidence=x["title"],
                    )
                    for x in rows[:1]
                ]
            }

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.multiple(
                daily,
                settings=defaults(),
                dest=Path(tmp),
                model=fake,
                log_event=lambda *_: None,
            ),
        ):
            self.assertEqual(len(daily.batch(inputs)), 2)
            self.assertEqual(calls, [[1, 2], [2]])


if __name__ == "__main__":
    unittest.main()
