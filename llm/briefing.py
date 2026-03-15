from __future__ import annotations
from typing import AsyncIterator
import json
from llm.provider import get_provider

SYSTEM_PROMPT = """You are a financial intelligence analyst. You receive structured market data and produce a concise, opinionated intelligence briefing. Lead with actionable ideas. Be specific. No hedging.

Output exactly 8 sections:
1. Leverageable Ideas (3-5 trade setups with thesis, exposure, catalyst, invalidation, confidence)
2. Executive Thesis (regime, what matters most, main implication)
3. Situation Awareness (key events across markets)
4. Pattern Recognition (cross-source confirmed signals)
5. Historical Parallels (analogs with current position in sequence)
6. Asset Implications (equities, crypto, gold, oil, VND, bonds)
7. Decision Board (best long, best hedge, 24-72h monitors)
8. Source Integrity (strong vs degraded sources)"""

async def stream_briefing(v2: dict, focus: str | None = None) -> AsyncIterator[str]:
    provider = get_provider()
    summary = json.dumps(v2, indent=2, default=str)[:8000]
    focus_note = f"\nFocus area: {focus}" if focus else ""
    user_prompt = f"Here is the current market sweep data:{focus_note}\n\n{summary}"
    async for token in provider.complete(SYSTEM_PROMPT, user_prompt):
        yield token
