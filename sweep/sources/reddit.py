from __future__ import annotations
import httpx

SUBS = ["wallstreetbets", "CryptoCurrency", "investing"]

async def fetch() -> dict:
    headers = {"User-Agent": "nexus-intel/1.0"}
    posts = []
    try:
        async with httpx.AsyncClient(timeout=15, headers=headers) as client:
            for sub in SUBS:
                try:
                    r = await client.get(f"https://www.reddit.com/r/{sub}/hot.json?limit=10")
                    r.raise_for_status()
                    children = r.json().get("data", {}).get("children", [])
                    for child in children:
                        d = child["data"]
                        posts.append({
                            "subreddit": sub,
                            "title": d.get("title", ""),
                            "score": d.get("score", 0),
                            "url": f"https://reddit.com{d.get('permalink', '')}",
                        })
                except Exception:
                    pass
        return {"posts": sorted(posts, key=lambda x: x["score"], reverse=True)[:30]}
    except Exception as e:
        return {"error": str(e)}
