from __future__ import annotations
import asyncio
import feedparser

FEEDS = [
    ("Reuters Markets", "https://feeds.reuters.com/reuters/businessNews"),
    ("CoinDesk", "https://www.coindesk.com/arc/outboundfeeds/rss/"),
    ("VnExpress Business", "https://vnexpress.net/rss/kinh-doanh.rss"),
]

async def fetch() -> dict:
    def _parse_all():
        articles = []
        for source, url in FEEDS:
            try:
                feed = feedparser.parse(url)
                for entry in feed.entries[:10]:
                    articles.append({
                        "title": entry.get("title", ""),
                        "source": source,
                        "url": entry.get("link", ""),
                        "timestamp": entry.get("published", ""),
                    })
            except Exception:
                pass
        return {"articles": sorted(articles, key=lambda x: x["timestamp"], reverse=True)[:50]}

    return await asyncio.to_thread(_parse_all)
