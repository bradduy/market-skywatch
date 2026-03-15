from __future__ import annotations
import asyncio
import httpx
from bs4 import BeautifulSoup

async def fetch() -> dict:
    def _scrape(html: str) -> dict:
        soup = BeautifulSoup(html, "html.parser")
        result = {"policy_rate": None, "omo_rate": None, "last_statement": None}
        tables = soup.find_all("table")
        for table in tables:
            for row in table.find_all("tr"):
                cells = [c.get_text(strip=True) for c in row.find_all(["td", "th"])]
                text = " ".join(cells).lower()
                if "tái cấp vốn" in text or "refinancing" in text:
                    for cell in cells:
                        try:
                            result["policy_rate"] = float(cell.replace("%", "").replace(",", ".").strip())
                            break
                        except ValueError:
                            pass
        headlines = soup.find_all(["h2", "h3", "h4"], limit=5)
        if headlines:
            result["last_statement"] = headlines[0].get_text(strip=True)
        return result

    try:
        async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
            r = await client.get("https://www.sbv.gov.vn/webcenter/portal/vi/menu/trangchu/hdk/cstt")
            r.raise_for_status()
            return await asyncio.to_thread(_scrape, r.text)
    except Exception as e:
        return {"error": str(e)}
