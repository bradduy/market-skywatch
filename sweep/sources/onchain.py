from __future__ import annotations
import httpx
from config import settings

async def fetch() -> dict:
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            hr = await client.get("https://blockchain.info/q/hashrate")
            hr.raise_for_status()
            mempool = await client.get("https://blockchain.info/q/unconfirmedcount")
            mempool.raise_for_status()
            btc = {
                "hashrate": float(hr.text.strip()),
                "mempool": int(mempool.text.strip()),
            }
            eth = {}
            if settings.etherscan_api_key:
                gas_r = await client.get(
                    "https://api.etherscan.io/api",
                    params={"module": "gastracker", "action": "gasoracle", "apikey": settings.etherscan_api_key},
                )
                gas_r.raise_for_status()
                gas = gas_r.json().get("result", {})
                eth["gas_gwei"] = float(gas.get("SafeGasPrice", 0))
            return {"btc": btc, "eth": eth}
    except Exception as e:
        return {"error": str(e)}
