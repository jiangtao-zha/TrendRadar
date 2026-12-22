"""Read public Chinese listing pages using the same local TrendRadar storage as RSS."""

import html
import json
import posixpath
import re
import runpy
from datetime import date
from urllib.parse import urljoin, urlsplit, urlunsplit

from trendradar.crawler.rss.fetcher import RSSFetcher, RSSItem, get_configured_time

pages = set(
    "gov ndrc ndrcp ndrcjd stats statsjd cas miit miitnotice most mosttz mof yicai".split()
)


def rows(k, s):
    if k == "gov":
        for a in json.loads(s):
            yield a["TITLE"], a["URL"], a["DOCRELPUBTIME"], ""
    elif k == "yicai":
        for m in re.finditer(r'\{"AppCode":', s):
            try:
                a = json.JSONDecoder().raw_decode(s, m.start())[0]
            except ValueError:
                continue
            if re.fullmatch(r"/news/\d+\.html", a.get("url") or ""):
                yield (
                    a["NewsTitle"],
                    a["url"],
                    a["CreateDate"][:10],
                    a.get("NewsNotes") or "",
                )
    else:
        s = re.sub(r"<br\s*/?>", "", s, flags=re.I)
        s = re.sub(r"<!--.*?-->|<script\b.*?</script>", "", s, flags=re.S | re.I)
        for li in re.findall(r"<li\b.*?</li>", s, re.S | re.I):
            a = re.search(r"<a\b([^>]+)>(.*?)</a>", li, re.S | re.I)
            if not a:
                continue
            attrs = dict(re.findall(r"""(title|href)=["']([^"']+)["']""", a[1]))
            link = attrs.get("href", "")
            if k.startswith("ndrc") and not link.startswith("./"):
                continue
            if k == "miit" and "/zwgk/zcwj/wjfb/" not in link:
                continue
            if k == "miitnotice" and "/zwgk/wjgs/" not in link:
                continue
            dt = re.search(r"20\d{2}-\d\d-\d\d", li)
            pathdate = re.search(r"/t(20\d\d)(\d\d)(\d\d)_", link)
            if not pathdate and not k.startswith("miit"):
                continue
            if not dt and not pathdate:
                continue
            d = dt[0] if dt else "-".join(pathdate.groups())
            yield attrs.get("title") or re.sub("<[^>]+>", "", a[2]), link, d, ""


def parse(k, s, url):
    found = {}
    for title, href, day, summary in rows(k, s):
        u = urlsplit(urljoin(url, html.unescape(href)))
        host = u.hostname or ""
        if u.scheme not in ("https", "http") or not host.endswith(
            (".gov.cn", ".cas.cn", ".yicai.com")
        ):
            continue
        link = urlunsplit(("https", host, posixpath.normpath(u.path), u.query, ""))
        title = " ".join(html.unescape(title).split())
        try:
            dt = date.fromisoformat(day)
        except ValueError:
            continue
        if title and 0 <= (date.today() - dt).days <= 30:
            found.setdefault(link, (title, link, day, summary[:500]))
    return sorted(found.values(), key=lambda a: a[2], reverse=True)


def main():
    old = RSSFetcher.fetch_feed
    cache = {}

    def fetch(self, feed):
        if feed.id not in pages:
            return old(self, feed)
        try:
            if feed.url not in cache:
                res = self.session.get(feed.url, timeout=self.timeout)
                res.raise_for_status()
                cache[feed.url] = res.content.decode("utf-8-sig")
            now = get_configured_time(self.timezone).strftime("%H:%M")
            records = parse(feed.id, cache[feed.url], feed.url)
            if not records:
                raise ValueError("近30天未提取到条目，请复核栏目")
            items = [
                RSSItem(
                    title=t,
                    url=u,
                    guid=u,
                    feed_id=feed.id,
                    feed_name=feed.name,
                    published_at=d + "T00:00:00",
                    summary=v,
                    crawl_time=now,
                    first_time=now,
                    last_time=now,
                    count=1,
                )
                for t, u, d, v in records[: feed.max_items or 50]
            ]
            print(f"[RSS] {feed.name}: 获取 {len(items)} 条")
            return items, None
        except Exception as e:
            print(f"[RSS] {feed.name}: {e}")
            return [], str(e)

    RSSFetcher.fetch_feed = fetch
    runpy.run_module("trendradar", run_name="__main__")


if __name__ == "__main__":
    main()
