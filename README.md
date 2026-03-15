# Nexus — Financial Intelligence Engine

A real-time financial intelligence engine for VNINDEX, crypto, commodities, and global rates. Aggregates 17 data sources in parallel, runs cross-source signal analysis, and delivers three outputs: a live WebSocket trading dashboard, on-demand LLM written briefings, and threshold-based Telegram/Discord alerts.

---

## What It Does

Every N minutes (default: 15), Nexus runs a full sweep across all sources in parallel and:

- **Pushes live data** to the dashboard via WebSocket — no page refresh needed
- **Generates signals** by cross-correlating VIX, Fear & Greed, yield curve, funding rates, and price action
- **Fires alerts** to Telegram/Discord when thresholds are breached (VIX spike, extreme fear, yield inversion, etc.)
- **Writes a briefing** on demand via the `/brief` endpoint — streamed from an LLM in 8 structured sections

A fast price tick loop (default: every 60s) refreshes BTC, gold, and VNINDEX between full sweeps.

---

## Architecture

```
sweep/sources/*.py     17 async source modules
       ↓
sweep/orchestrator.py  asyncio.gather() — all sources in parallel (~15-30s)
       ↓
runs/latest.json       persisted sweep output
       ↓
engine/synthesize.py   raw sweep → V2 dashboard schema
engine/indicators.py   RSI, MACD, Bollinger Bands (pandas)
engine/signals.py      cross-source leverageable ideas
engine/delta.py        anomaly detection vs previous run
       ↓
main.py (FastAPI)      WebSocket push → nexus.html
                       APScheduler background sweeps
                       POST /brief → LLM streaming
                       alerts/ → Telegram + Discord
```

---

## Data Sources (17 modules)

### Vietnamese Market
| Module | Source | Data |
|--------|--------|------|
| `vnindex.py` | vnstock (VCI) | VNINDEX OHLC, daily change, volume — 30-day history |
| `vn30.py` | vnstock (VCI) | VN30 component stocks, price, foreign net flow |
| `vnd_fx.py` | SBV Exchange Rate API | VND/USD, VND/EUR central rates |
| `sbv.py` | SBV website (scraped) | Policy rate, OMO rate, latest statement |
| `vn_macro.py` | GSO stub | CPI, GDP, trade balance (manual update) |

> Vietnamese market data uses [vnstock](https://github.com/thinh-vu/vnstock) with `source='VCI'`. The KBS source returns incorrect VNINDEX values (~1.71 vs the correct ~1,696); VCI is the reliable source.

### Crypto
| Module | Source | Data |
|--------|--------|------|
| `coingecko.py` | Binance Vision API | Price, 24h change, volume + 30-day OHLCV candles |
| `onchain.py` | Blockchain.info + Etherscan | BTC hashrate, mempool; ETH gas |
| `defi.py` | DeFiLlama API | Total TVL, top 10 protocols |
| `feargreed.py` | Alternative.me API | Crypto Fear & Greed index (0–100), 7-day history |
| `funding.py` | Binance Futures API | Perpetual funding rates — squeeze/overleverage signals |

### Commodities & Rates
| Module | Source | Auth Required |
|--------|--------|---------------|
| `metals.py` | yfinance (XAU/USD, XAG/USD) | None |
| `energy.py` | EIA API | `EIA_API_KEY` |
| `macro_fred.py` | FRED API | `FRED_API_KEY` |
| `fx.py` | yfinance | None |

### Sentiment & Macro
| Module | Source | Data |
|--------|--------|------|
| `news.py` | RSS: Reuters, CoinDesk, VnExpress | Financial headlines |
| `reddit.py` | Reddit JSON API | r/wallstreetbets, r/CryptoCurrency trending posts |
| `gdelt.py` | GDELT v2 API | Vietnam-filtered financial news events |

---

## Dashboard

The trading HUD (`dashboard/public/nexus.html`) is a self-contained single HTML file — no build step, no server-side rendering.

**Features:**
- Cinematic boot sequence listing all 17 sources
- Live WebSocket connection with auto-reconnect
- **Topbar:** Regime chip (RISK ON / RISK OFF / INVERSION / EXTREME FEAR / EXTREME GREED), VIX, Fear & Greed, DXY, BTC, VNINDEX
- **Left rail:** VN market panel, VN30 top movers, risk gauges (VIX, F&G, HY spread)
- **Center panel:** Tabbed (Crypto / VN Market / Macro), Lightweight Charts candlestick, D3 yield curve (inversion highlighted in red), on-chain metrics
- **Right rail:** News feed, active signals, delta alerts
- **Lower grid:** Macro ticker, leverageable ideas, market snapshot

**Visual style:** Dark terminal aesthetic — `#0a0f0d` background, `#00ff88` terminal green, IBM Plex Mono + Space Grotesk

---

## Setup

### Requirements
- Python 3.11+ (tested on 3.14)
- Git

### 1. Clone and create venv

```bash
git clone https://github.com/bradduy/market-skywatch.git
cd market-skywatch
python3 -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env.example .env
```

Edit `.env` and fill in your API keys:

```env
# Required for rates/macro data
FRED_API_KEY=your_key_here        # https://fred.stlouisfed.org/docs/api/api_key.html

# Required for energy data
EIA_API_KEY=your_key_here         # https://www.eia.gov/opendata/register.php

# Required for ETH on-chain data
ETHERSCAN_API_KEY=your_key_here   # https://etherscan.io/apis

# Optional — LLM briefings
LLM_PROVIDER=anthropic            # anthropic | openai | gemini
LLM_API_KEY=your_key_here
LLM_MODEL=claude-sonnet-4-6

# Optional — Telegram alerts
TELEGRAM_BOT_TOKEN=your_token
TELEGRAM_CHAT_ID=your_chat_id

# Optional — Discord alerts
DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/...
```

> The engine works without LLM/alert keys — those features are silently skipped when not configured. Sources without API keys (EIA, FRED, Etherscan) return graceful errors and show as `—` in the dashboard.

### 3. Start the server

```bash
uvicorn main:app --port 8000 --reload
```

Open **http://localhost:8000** — the boot sequence plays, then the dashboard populates with live data after the first sweep completes (~15–30 seconds).

---

## Usage

### Dashboard
Open http://localhost:8000 in your browser. The dashboard updates automatically via WebSocket — no manual refresh needed.

**Asset chart:** Click BTC / ETH / Gold / Oil / VNINDEX buttons to switch the center chart.

**Tabs:** Switch the center panel between Crypto, VN Market, and Macro views.

**Alerts:** Red toast notifications appear in the top-right corner when delta thresholds are breached.

---

### Manual sweep trigger

Force an immediate full sweep without waiting for the scheduler:

```bash
curl http://localhost:8000/sweep
```

Response:
```json
{"status": "ok", "sources_ok": 14}
```

---

### LLM Briefing

Generate a written intelligence briefing (streamed from your configured LLM):

```bash
# Full briefing
curl -X POST http://localhost:8000/brief \
  -H "Content-Type: application/json" \
  -d '{}'

# Focused briefing
curl -X POST http://localhost:8000/brief \
  -H "Content-Type: application/json" \
  -d '{"focus": "crypto"}'   # crypto | vn | macro
```

The response streams as Server-Sent Events. The briefing covers 8 sections:

1. **Leverageable Ideas** — trade setups with thesis, catalyst, invalidation, confidence
2. **Executive Thesis** — regime identification, main implication
3. **Situation Awareness** — key events across markets
4. **Pattern Recognition** — cross-source confirmed signals
5. **Historical Parallels** — analogs with current position
6. **Asset Implications** — equities, crypto, gold, oil, VND, bonds
7. **Decision Board** — best long, best hedge, 24–72h monitors
8. **Source Integrity** — clean vs degraded sources

---

### Health check

```bash
curl http://localhost:8000/health
```

```json
{"status": "ok", "clients": 1, "has_data": true}
```

---

## Configuration

All settings are in `.env`. Key options:

| Variable | Default | Description |
|----------|---------|-------------|
| `PORT` | `8000` | Server port |
| `SWEEP_INTERVAL_MINUTES` | `15` | Full sweep frequency |
| `PRICE_REFRESH_SECONDS` | `60` | Fast price tick (BTC, gold, VNINDEX only) |
| `CRYPTO_WATCHLIST` | `BTC,ETH,BNB,SOL,XRP` | Comma-separated symbols for Binance |
| `VN30_WATCHLIST` | `VIC,VHM,HPG,VCB,...` | VN30 stocks to display in movers panel |
| `LLM_PROVIDER` | `anthropic` | `anthropic` \| `openai` \| `gemini` |
| `LLM_MODEL` | `claude-sonnet-4-6` | Model ID for briefings |

### Alert thresholds

Thresholds that trigger Telegram/Discord alerts (configurable in `engine/delta.py`):

| Signal | Default threshold |
|--------|------------------|
| VIX | > 25, or +3 from last run |
| Crypto Fear & Greed | < 20 (Extreme Fear) or > 80 (Extreme Greed) |
| Yield curve | 2Y crosses above 10Y (inversion) |
| Gold | > +1.5% move |
| WTI oil | > +2.0% move |

---

## Running Tests

```bash
source venv/bin/activate
pytest tests/ -v
```

Expected: **27 passed**.

```
tests/alerts/test_manager.py                  2 passed
tests/engine/test_delta.py                    3 passed
tests/engine/test_indicators.py               2 passed
tests/engine/test_signals.py                  2 passed
tests/engine/test_synthesize.py               2 passed
tests/sweep/sources/test_base.py              2 passed
tests/sweep/sources/test_coingecko.py         2 passed
tests/sweep/sources/test_feargreed.py         1 passed
tests/sweep/sources/test_vn30.py              2 passed
tests/sweep/sources/test_vnd_fx.py            2 passed
tests/sweep/sources/test_vnindex.py           2 passed
tests/sweep/test_orchestrator.py              2 passed
tests/test_config.py                          3 passed
```

---

## Project Structure

```
nexus/
├── main.py                    # FastAPI app — WebSocket, scheduler, endpoints
├── config.py                  # pydantic-settings — all env vars
├── requirements.txt
├── .env.example
├── sweep/
│   ├── orchestrator.py        # asyncio.gather() over all 17 sources
│   └── sources/               # one file per data source
├── engine/
│   ├── synthesize.py          # raw sweep → V2 dashboard schema
│   ├── indicators.py          # RSI, MACD, Bollinger Bands
│   ├── signals.py             # cross-source leverageable ideas
│   └── delta.py               # anomaly detection + Alert dataclass
├── llm/
│   ├── provider.py            # abstract LLMProvider + Anthropic/OpenAI adapters
│   └── briefing.py            # 8-section briefing streamer
├── alerts/
│   ├── manager.py             # AlertManager.dispatch()
│   ├── telegram.py
│   └── discord.py
├── dashboard/
│   └── public/nexus.html      # self-contained trading HUD
├── runs/
│   └── latest.json            # most recent sweep output (gitignored)
└── tests/                     # 27 unit tests
```

---

## Free vs Paid APIs

| Source | Free? | Notes |
|--------|-------|-------|
| Binance Vision (crypto prices) | Yes | No key, no rate limit (CDN) |
| Binance Futures (funding rates) | Yes | No key needed |
| vnstock / VCI (VNINDEX, VN30) | Yes | No key needed |
| DeFiLlama | Yes | No key needed |
| Alternative.me (F&G) | Yes | No key needed |
| yfinance (metals, FX) | Yes | No key needed |
| SBV (VND rates) | Yes | No key needed |
| Blockchain.info (BTC) | Yes | No key needed |
| Reddit | Yes | Fragile — policy risk |
| GDELT | Yes | No key needed |
| FRED | Yes | Free key at fred.stlouisfed.org |
| EIA | Yes | Free key at eia.gov |
| Etherscan | Free tier | 5 req/s without key; key recommended |

---

## License

MIT
