# Nexus Multi-Agent Orchestration System — Design Spec

**Date:** 2026-03-19
**Project:** market-skywatch (Nexus Intelligence Engine)
**Status:** Draft

---

## 1. Overview

Replace the monolithic `main.py` APScheduler-driven architecture with a **dynamic multi-agent system** where each agent is a self-contained plugin discovered at startup. An **Orchestrator Agent** (LLM-driven) routes tasks, aggregates results, and decides next actions. All agents communicate via `asyncio.Queue` per-agent channels.

---

## 2. Goals

- Agents are **discovered dynamically** — no hard-coded agent list in code
- Each agent has a **SKILL.md** defining its role, tools, output schema, handoff protocol, and fallback chain
- **Orchestrator Agent** (LLM-driven) makes routing decisions based on structured summaries — not static schedules
- Agents communicate via **per-agent asyncio Queues** — zero external dependencies
- **Fallback chain** per agent: retry → external API fallback → AI Fallback Agent → skip & report
- Existing `sweep/`, `engine/`, `llm/`, `alerts/` modules are **wrapped as Tools** inside agents — no rewrite of existing code

---

## 3. Architecture

### 3.1 Directory Structure

```
agents/
├── base/
│   ├── __init__.py
│   ├── agent.py          # BaseAgent abstract class
│   ├── tool.py           # Tool abstract class + ToolContext, ToolResult
│   ├── queue_manager.py  # discover_agents(), AgentConfig, build_queues()
│   ├── messages.py       # AgentMessage dataclass
│   ├── registry.py       # AgentRegistry — singleton, holds all agent configs
│   └── errors.py         # FallbackTriggered, CircuitOpen, AgentTimeout
│
├── vn_market/
│   ├── SKILL.md
│   ├── agent.py          # extends BaseAgent
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── fetch_vnindex.py
│   │   ├── fetch_vn30.py
│   │   ├── fetch_vnd_fx.py
│   │   ├── fetch_sbv.py
│   │   └── fetch_vn_macro.py
│   └── config.yaml       # optional override
│
├── crypto/
│   ├── SKILL.md
│   ├── agent.py
│   └── tools/
│       ├── __init__.py
│       ├── fetch_coingecko.py
│       ├── fetch_onchain.py
│       ├── fetch_defi.py
│       ├── fetch_feargreed.py
│       ├── fetch_funding.py
│       └── stream_binance_ws.py
│
├── macro/
│   ├── SKILL.md
│   ├── agent.py
│   └── tools/
│       ├── __init__.py
│       ├── fetch_metals.py
│       ├── fetch_energy.py
│       ├── fetch_macro_fred.py
│       └── fetch_fx.py
│
├── sentiment/
│   ├── SKILL.md
│   ├── agent.py
│   └── tools/
│       ├── __init__.py
│       ├── fetch_news.py
│       ├── fetch_reddit.py
│       └── fetch_gdelt.py
│
├── signal/
│   ├── SKILL.md
│   ├── agent.py
│   └── tools/
│       ├── __init__.py
│       ├── generate_signals.py   # wraps engine/signals.py
│       ├── compute_indicators.py  # wraps engine/indicators.py
│       └── compute_delta.py       # wraps engine/delta.py
│
├── briefing/
│   ├── SKILL.md
│   ├── agent.py
│   └── tools/
│       ├── __init__.py
│       └── stream_briefing.py     # wraps llm/briefing.py
│
├── alert/
│   ├── SKILL.md
│   ├── agent.py
│   └── tools/
│       ├── __init__.py
│       └── dispatch_alerts.py     # wraps alerts/manager.py
│
├── dashboard/
│   ├── SKILL.md                 # DashboardPushAgent skill
│   └── agent.py                 # DashboardPushAgent(BaseAgent)
│
├── fallback/
│   ├── SKILL.md
│   └── agent.py                  # AI Fallback Agent
│
└── orchestrator/
    ├── SKILL.md
    └── agent.py                  # OrchestratorAgent(AgentLifecycleMixin, LLM-driven)


### 3.2 Base Classes

#### `ToolContext` & `ToolResult`
```python
@dataclass
class ToolContext:
    task: AgentMessage
    agent_state: dict          # initialized FRESH per task — not persisted across tasks
    shared_state: dict          # read-only cross-agent context; write via outbox messages only

@dataclass
class ToolResult:
    success: bool
    data: Any
    error: str | None
    metadata: dict = field(default_factory=dict)
    # metadata keys: "source", "duration_ms", "completeness_pct"

class Tool(ABC):
    name: str
    description: str

    @abstractmethod
    async def execute(self, ctx: ToolContext) -> ToolResult: ...

    async def execute_safe(self, ctx: ToolContext) -> ToolResult:
        """Wraps execute() with timeout (30s default) and error catching."""
        try:
            return await asyncio.wait_for(self.execute(ctx), timeout=30)
        except asyncio.TimeoutError:
            return ToolResult(success=False, data=None, error="Tool timeout", metadata={"tool": self.name})
        except Exception as e:
            return ToolResult(success=False, data=None, error=str(e), metadata={"tool": self.name})
```

#### `AgentMessage`
```python
@dataclass
class AgentMessage:
    id: str                     # unique message ID (uuid4)
    from_agent: str             # sender — set by sender, read-only for receiver
    to_agent: str               # "orchestrator" | "vn_market" | ...
    type: str                  # "task" | "result" | "heartbeat" | "fallback" | "stop"
    action: str               # "run_sweep" | "generate_signals" | "stream_briefing" | ...
    payload: Any              # task params or result data
    context: dict             # write-only for non-orchestrator agents; read-only for orchestrator
    timestamp: datetime       # always UTC
    retry_count: int = 0
    max_retries: int = 3
    status: str = "pending"   # "pending" | "running" | "completed" | "failed"
    correlation_id: str = ""  # traces a task across agents; set by first sender
    reply_to_id: str | None = None  # set by responder: reply_to_id = original_message.id
```

#### `BaseAgent`
```python
class BaseAgent(ABC):
    name: str
    skill_md: str          # loaded from SKILL.md at discovery time
    capabilities: "AgentCapabilities"  # parsed from SKILL.md (see 3.5)
    inbox: asyncio.Queue
    outbox: asyncio.Queue
    heartbeat: asyncio.Queue
    config: dict
    _circuit_open: bool = False
    _fail_count: int = 0
    _circuit_cooldown: float = 60.0  # seconds

    async def setup(self) -> None: ...
    async def run(self, task: AgentMessage) -> AgentMessage: ...
    async def fallback(self, error: Exception) -> AgentMessage | None: ...
    async def check_circuit(self) -> bool: ...
    @abstractmethod
    async def report_success(self) -> None: ...
    @abstractmethod
    async def report_failure(self) -> None: ...

    async def run_loop(self) -> None:
        """Default loop: receive → run() → send to outbox → repeat."""
        while True:
            task = await self.inbox.get()
            if task.type == "stop":
                break
            if await self.check_circuit():
                task.status = "failed"
                task.payload = {"error": "Circuit open", "agent": self.name}
            else:
                try:
                    result = await self.run(task)
                    result.status = "completed"
                    result.reply_to_id = task.id
                    result.correlation_id = task.correlation_id
                    await self.report_success()
                except Exception as e:
                    fb = await self.fallback(e)
                    if fb:
                        result = fb
                    else:
                        result = AgentMessage(...)
                        result.status = "failed"
                        result.payload = {"error": str(e)}
                        await self.report_failure()
                await self.outbox.put(result)
```

#### `AgentCapabilities` (parsed from SKILL.md — see 3.5)
```python
@dataclass
class AgentCapabilities:
    agent_name: str
    tools: list[str]            # tool names this agent exposes
    output_schema: dict         # JSON schema for this agent's output
    fallback_sources: list["FallbackSource"] = field(default_factory=list)
    circuit_breaker_threshold: int = 3
    circuit_breaker_recovery_s: float = 60.0
    tool_groups: list[list[str]] = field(default_factory=list)
    # tool_groups: e.g. [["fetch_vnindex"], ["fetch_vn30", "fetch_vnd_fx"]]
    # Tools in same group run in parallel; groups run sequentially
    min_data_completeness: float = 0.5  # 0.0–1.0; fail if less data returned

@dataclass
class FallbackSource:
    source_name: str     # e.g. "binance_rest"
    tool_name: str       # e.g. "fetch_binance_ticker"
    params: dict         # override params for the fallback tool
    priority: int        # lower = higher priority
    reason: str          # when to use this fallback
```

#### `CircuitBreakerRegistry`
```python
class CircuitBreakerRegistry:
    _instance: "CircuitBreakerRegistry | None" = None

    def __init__(self):
        self._lock = asyncio.Lock()
        self._state: dict[str, dict] = {}  # agent_name → {fail_count, cooldown_until}

    async def record_failure(self, agent_name: str) -> None: ...
    async def record_success(self, agent_name: str) -> None: ...
    async def is_open(self, agent_name: str) -> bool: ...  # True if circuit is open
    async def auto_recover(self) -> None: ...  # resets agents whose cooldown has passed
```

### 3.3 SKILL.md Parsing (AgentCapabilities Extraction)

Each `SKILL.md` is parsed at discovery time into an `AgentCapabilities` object — the raw markdown is NOT passed to LLMs (too token-expensive). Only `AgentCapabilities` is used for routing decisions.

```python
class SKILL:
    @staticmethod
    def parse_skill_md(agent_name: str, text: str) -> AgentCapabilities:
        """Parse SKILL.md markdown into a structured AgentCapabilities object."""
        # Extract ## AVAILABLE TOOL NAMES section → list[str]
        # Extract ## OUTPUT SCHEMA code block → dict (JSON schema)
        # Extract ## FALLBACK_SOURCES section → list[FallbackSource]
        # Extract ## CIRCUIT_BREAKER section → (threshold, recovery_s)
        # Extract ## TOOL_GROUPS section → list[list[str]]
        ...
```

### 3.4 Message Protocol

See §3.2 for the canonical `AgentMessage` definition. The dataclass includes:
`id`, `from_agent`, `to_agent`, `type`, `action`, `payload`, `context`,
`timestamp`, `retry_count`, `max_retries`, `status`, `correlation_id`, `reply_to_id`.

### 3.4 Queue Manager — Dynamic Discovery

**Discovery approach: `importlib` dynamic import via `agents/__init__.py`. SKILL.md provides metadata only (parsed into `AgentCapabilities`).**

```
agents/
├── __init__.py               ← runs discovery at import time, builds AgentRegistry
├── base/
│   ├── __init__.py
│   ├── agent.py              # BaseAgent, BaseTool
│   ├── tool.py               # Tool, ToolContext, ToolResult
│   ├── registry.py           # AgentRegistry singleton, AgentConfig, QueueSet
│   ├── messages.py           # AgentMessage dataclass
│   ├── capabilities.py       # AgentCapabilities, FallbackSource, SKILL parser
│   ├── circuit.py            # CircuitBreakerRegistry
│   └── errors.py            # FallbackTriggered, CircuitOpen, AgentTimeout
├── vn_market/
│   ├── __init__.py          # registers: agents/vn_market/agent.py → AGENT_REGISTRY
│   ├── SKILL.md
│   ├── agent.py             # VnMarketAgent(BaseAgent)
│   └── tools/...
├── crypto/
│   ├── __init__.py
│   ├── SKILL.md
│   ├── agent.py             # CryptoAgent — runs binance_ws as side-task
│   └── tools/...
...
└── orchestrator/
    ├── __init__.py
    ├── SKILL.md
    └── agent.py              # OrchestratorAgent(AgentLifecycleMixin, LLM-driven)
```

**Discovery logic — NO dynamic file import:**
```python
# agents/__init__.py
import importlib
from pathlib import Path

AGENT_REGISTRY: dict[str, type["BaseAgent"]] = {}

def discover_agents() -> dict[str, "AgentConfig"]:
    base = Path(__file__).parent
    configs = {}
    for dir in base.iterdir():
        if dir.is_dir() and dir.name not in ("base", "__pycache__") and (dir / "SKILL.md").exists():
            # Step 1: load SKILL.md → AgentCapabilities
            skill_md = (dir / "SKILL.md").read_text(encoding="utf-8")
            capabilities = SKILL.parse_skill_md(dir.name, skill_md)

            # Step 2: dynamic module import (agents.vn_market.agent → VnMarketAgent)
            module = importlib.import_module(f"agents.{dir.name}.agent")
            # Class naming convention: PascalCase of dir name + "Agent"
            cls_name = "".join(p.title() for p in dir.name.split("_")) + "Agent"
            agent_cls = getattr(module, cls_name)

            # Step 3: load optional config (extends pydantic Settings, not YAML)
            config = {}
            if (dir / "config.py").exists():
                config_mod = importlib.import_module(f"agents.{dir.name}.config")
                config = getattr(config_mod, "AGENT_CONFIG", {})

            configs[dir.name] = AgentConfig(
                name=dir.name, cls=agent_cls,
                queues=QueueSet(), config=config,
                capabilities=capabilities, skill_md=skill_md,
            )
    return configs

# Each agent package's __init__.py calls:
#   from agents.base.registry import AGENT_REGISTRY
#   AGENT_REGISTRY["vn_market"] = VnMarketAgent

# agents/base/registry.py
@dataclass
class QueueSet:
    inbox: asyncio.Queue = field(default_factory=asyncio.Queue)
    outbox: asyncio.Queue = field(default_factory=asyncio.Queue)
    heartbeat: asyncio.Queue = field(default_factory=asyncio.Queue)

@dataclass
class AgentConfig:
    name: str
    cls: type[BaseAgent]
    queues: QueueSet
    config: dict
    capabilities: AgentCapabilities
    skill_md: str

class AgentRegistry:
    def __init__(self):
        self._configs: dict[str, AgentConfig] = discover_agents()
        self._instances: dict[str, BaseAgent] = {}
        self.task_queue: asyncio.Queue = asyncio.Queue()   # tasks pending routing
        self.done_queue: asyncio.Queue = asyncio.Queue()  # completed tasks
        self.cycle_history: list[dict] = []              # last N cycles for context

    def get(self, name: str) -> BaseAgent:
        if name not in self._instances:
            cfg = self._configs[name]
            self._instances[name] = cfg.cls(
                name=name,
                skill_md=cfg.skill_md,
                capabilities=cfg.capabilities,
                inbox=cfg.queues.inbox,
                outbox=cfg.queues.outbox,
                heartbeat=cfg.queues.heartbeat,
                config=cfg.config,
            )
        return self._instances[name]


---

## 4. Agents

### 4.1 Data Agents (I/O Bound)

| Agent | Wraps | Trigger |
|-------|-------|---------|
| `vn_market` | `sweep.sources.vnindex`, `vn30`, `vnd_fx`, `sbv`, `vn_macro` | Every 15min |
| `crypto` | `sweep.sources.coingecko`, `onchain`, `defi`, `feargreed`, `funding` + Binance WS | Every 15min + real-time |
| `macro` | `sweep.sources.metals`, `energy`, `macro_fred`, `fx` | Every 15min |
| `sentiment` | `sweep.sources.news`, `reddit`, `gdelt` | Every 15min |

Each data agent:
1. Receives task from Orchestrator via inbox
2. Executes all its tools in parallel (`asyncio.gather`)
3. Aggregates results into a structured `data_bundle`
4. Sends `AgentMessage(type="result", payload=data_bundle)` to Orchestrator outbox

### 4.2 Analysis Agent

| Agent | Wraps | Trigger |
|-------|-------|---------|
| `signal` | `engine.signals`, `engine.indicators`, `engine.delta` | After all data agents complete |

### 4.3 Action Agents (I/O Bound)

| Agent | Wraps | Trigger |
|-------|-------|---------|
| `alert` | `alerts.manager`, `telegram`, `discord` | When `delta.py` emits alerts |
| `briefing` | `llm.briefing`, `llm.provider` | On-demand via `/brief` endpoint |

### 4.4 AI Fallback Agent

| Agent | Trigger |
|-------|---------|
| `fallback` | When any agent exhausts retries and has no external API fallback |

Uses LLM reasoning from remaining healthy sources to fill data gaps.

### 4.5 Orchestrator Agent

| Agent | Decision Logic |
|-------|---------------|
| `orchestrator` | LLM-driven — receives structured summary, decides next actions |

---

## 5. Orchestrator — LLM-Driven Decision Flow

### 5.0 Regime Classification (Pre-processing Step)

Before the Orchestrator LLM is called, `regime_classify()` computes regime from V2 data. This runs synchronously as part of the Orchestrator's pre-processing — no separate agent needed.

```python
def regime_classify(v2: dict) -> dict:
    """Returns {regime, score, reasons}."""
    vix = v2.get("rates", {}).get("vix", {}).get("value") or 0
    fg = v2.get("crypto", {}).get("fear_greed", {}).get("value") or 50
    curve = v2.get("rates", {}).get("us", {}).get("curve_spread")

    reasons, score = [], 0.5
    if vix > 30:          score = min(score, 0.2); reasons.append(f"VIX={vix:.1f} (extreme)")
    elif vix > 25:        score = min(score, 0.4); reasons.append(f"VIX={vix:.1f} (elevated)")
    if fg < 20:           score = min(score, 0.2); reasons.append(f"F&G={fg} (extreme_fear)")
    elif fg > 80:         score = min(score, 0.2); reasons.append(f"F&G={fg} (extreme_greed)")
    if curve is not None and curve < 0: score = min(score, 0.3); reasons.append("yield_inversion")

    regimes = {
        (0.0, 0.25): "EXTREME_FEAR",
        (0.25, 0.40): "RISK_OFF",
        (0.40, 0.60): "NEUTRAL",
        (0.60, 0.75): "RISK_ON",
        (0.75, 1.00): "EXTREME_GREED",
    }
    for (lo, hi), label in regimes.items():
        if lo <= score < hi:
            return {"regime": label, "regime_score": score, "regime_reasons": reasons}

    return {"regime": "NEUTRAL", "regime_score": 0.5, "regime_reasons": reasons}
```

### 5.1 Orchestrator Cycle — Step by Step

```
┌─────────────────────────────────────────────────────────────────────┐
│                    ORCHESTRATOR CYCLE                                │
│                                                                      │
│  1. PRE-PROCESS  ─►  regime_classify(v2) → regime, score, reasons   │
│     (sync, no LLM)                                                   │
│                                                                      │
│  2. BUILD SUMMARY  ─►  Assemble Structured Summary                   │
│     (sync)          {regime, data_agent_results, prior_signal_results│
│                      deltas, health, cycle_history}                  │
│                                                                      │
│  3. LLM DECISION  ─►  Orchestrator LLM picks actions                │
│     (I/O bound)    Output: {decisions[], next_cycle_delay, notes}   │
│                                                                      │
│  4. ROUTE TASKS  ─►  For each decision, push task to agent inbox    │
│     (fast)         Parallel: all data agents simultaneously           │
│                    Sequential: signal after data agents              │
│                                                                      │
│  5. WAIT RESULTS  ─►  Collect results via agent outbox queues       │
│     (I/O bound)    Timeout: 60s total; partial results accepted      │
│                                                                      │
│  6. AGGREGATE    ─►  Merge results into v2, run delta compute        │
│     (sync)         If deltas: push to alert agent inbox              │
│                                                                      │
│  7. SCHEDULE NEXT ─►  schedule_next_cycle(delay_seconds)             │
│     (self-scheduled asyncio.sleep, pushes "run_cycle" to inbox)      │
└─────────────────────────────────────────────────────────────────────┘
```

### 5.2 Orchestrator LLM — Prompt & Output

**System prompt template (built from OrchestratorAgent's SKILL.md):**
```
You are the Nexus Orchestrator. You receive structured market summaries and decide
which agents to run. You must respond with ONLY valid JSON.

Valid actions:
  - run_data_agents     → all 4 data agents in parallel
  - run_signal_agent    → signal analysis (needs data_agent_results first)
  - run_alert_agent     → dispatch alerts (only if deltas with severity=high exist)
  - run_briefing_agent  → streaming briefing (on-demand only)
  - activate_fallback:{agent_name}  → fallback chain
  - emergency_protocol  → stop non-essential, prioritize critical
  - noop                → end cycle

CRITICAL RULES:
  1. NEVER hallucinate an agent name — only use: vn_market, crypto, macro,
     sentiment, signal, alert, briefing, fallback
  2. Signal agent requires data_agent_results — never run before data agents
  3. Alert agent only if deltas contain severity=high
  4. If all data agents failed → run emergency_protocol
  5. Max 3 decisions per cycle to avoid infinite loops

Respond with:
{"decisions": [{"action": "...", "reason": "...", "priority": 1-5}], "next_cycle_delay_seconds": N, "emergency": bool, "notes": "..."}
```


### 5.3 Structured Summary (LLM Input)

> **Data freshness rule:** `data_agent_results` = THIS cycle. `prior_signal_results` = PREVIOUS cycle. The Orchestrator decides what to run NEXT based on PREVIOUS cycle's signals. New signals are available for the NEXT cycle's decision — 1-cycle latency is intentional to avoid loops.

```python
{
    "cycle_id": "20260319_143000",
    "timestamp": "2026-03-19T14:30:00Z",
    "regime": "RISK_OFF",
    "regime_score": 0.3,
    "regime_reasons": ["VIX > 25", "yield_inversion"],

    # Signal data from PREVIOUS cycle (computed before this cycle started)
    "prior_signal_results": [
        {"id": "elevated_volatility", "label": "...", "confidence": "High", "sources": ["FRED/VIX"]},
        ...
    ],

    # Deltas computed at end of THIS cycle
    "deltas": [
        {"field": "commodities.gold.price", "change_pct": 2.1, "severity": "medium"},
        ...
    ],

    "health": {
        "vn_market": "ok",
        "crypto": "degraded",
        "macro": "ok",
        "sentiment": "ok",
        "sources_ok": 14,
        "sources_failed": 3,
        "circuit_open": [],
    },

    # Data results from THIS cycle
    "data_agent_results": {
        "vn_market": {...},
        "crypto": {...},
        "macro": {...},
        "sentiment": {...},
    },

    # Max last 5 cycles for context
    "cycle_history": [{"cycle_id": "...", "decisions": [...], "regime": "..."}],

    # Available agents — used to validate LLM decisions (no hallucinated agents)
    "available_agents": ["vn_market", "crypto", "macro", "sentiment", "signal", "alert", "briefing", "fallback"],
}
```

### 5.4 Decision Options

| Decision | When to use |
|----------|------------|
| `run_data_agents` | Default. Every cycle, before analysis. |
| `run_signal_agent` | After data agents complete. Uses `data_agent_results`. |
| `run_alert_agent` | Only when `deltas` has any entry with `severity=high`. |
| `run_briefing_agent` | On-demand only (triggered from outside, not in normal cycle). |
| `activate_fallback:{name}` | When a specific agent is `failed` or `degraded`. |
| `emergency_protocol` | When ALL data agents failed, or `circuit_open` has > 2 agents. |
| `noop` | End cycle. |

### 5.5 OrchestratorAgent — `run_cycle()` Implementation

```python
class OrchestratorAgent(BaseAgent):
    def __init__(self, ..., llm_provider: LLMProvider):
        super().__init__(...)
        self.llm = llm_provider
        self._running = False
        self._last_signal_results: list = []
        self._last_v2 = {}
        self._last_deltas: list = []
        self._pending_results: dict = {}
        self._history: list = []

    async def run_cycle(self) -> dict:
        """
        Executes one full orchestrator cycle.
        Bootstrap: main.py lifespan calls this directly for the FIRST cycle.
        Subsequent cycles: schedule_next_cycle() pushes trigger to own inbox.
        """
        self._running = True
        cycle_id = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

        # Step 1: Build structured summary (pre-LLM)
        summary = {
            "cycle_id": cycle_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            **self._build_regime_and_health(),
            "prior_signal_results": self._last_signal_results,
            "deltas": self._last_deltas,
            "data_agent_results": self._pending_results,
            "cycle_history": self._history[-5:],
            "available_agents": list(AGENT_REGISTRY.keys()),
        }

        # Step 2: LLM decision (with JSON parsing + validation)
        llm_output = await self.llm.complete(self.skill_md, self._build_llm_prompt(summary))
        decisions = self._parse_llm_decisions(llm_output)  # validates agent names

        # Step 3: Route tasks (parallel data agents, sequential signal/alert)
        await self._route_tasks(decisions, summary)

        # Step 4: Wait for results (60s timeout; partial results accepted)
        results = await self._collect_results(timeout_s=60)
        self._pending_results = results

        # Step 5: Aggregate, compute deltas, route alerts
        deltas = compute_delta(results, self._last_v2)
        self._last_v2 = results  # save for next cycle delta
        if deltas:
            self._last_deltas = deltas
            await self._route_task("alert", {"deltas": deltas})

        # Step 6: Save signal results for NEXT cycle
        if "signal" in results:
            self._last_signal_results = results["signal"].get("signals", [])

        # Step 7: Self-schedule next cycle
        next_delay = self._extract_delay(decisions)
        asyncio.create_task(self.schedule_next_cycle(next_delay))

        cycle_summary = {"cycle_id": cycle_id, "decisions": decisions, "regime": summary["regime"]}
        self._history.append(cycle_summary)
        self._running = False
        return cycle_summary

    async def schedule_next_cycle(self, delay_seconds: int) -> None:
        """Self-scheduling heartbeat. Pushes 'run_cycle' trigger to own inbox."""
        if delay_seconds > 0:
            await asyncio.sleep(delay_seconds)
        if self._running:
            return  # prevent overlapping cycles
        await self.inbox.put(AgentMessage(
            id=str(uuid4()), from_agent="orchestrator", to_agent="orchestrator",
            type="task", action="run_cycle", payload={},
            timestamp=datetime.now(timezone.utc),
        ))
```

Key helper methods (implementation detail, not abstract):
- `_build_regime_and_health()` → calls `regime_classify()` + queries `CircuitBreakerRegistry`
- `_build_llm_prompt(summary)` → injects system prompt from SKILL.md + summary JSON
- `_parse_llm_decisions(raw)` → parses JSON with fallback; validates agent names against `available_agents`; rejects unknown agents
- `_route_tasks(decisions, summary)` → pushes `AgentMessage(task)` to each target agent's inbox
- `_collect_results(timeout_s)` → waits on agent outbox queues, returns partial dict on timeout
- `_extract_delay(decisions)` → reads `next_cycle_delay_seconds` from LLM decision output

### 5.6 Orchestrator SKILL.md

```markdown
## ROLE
Nexus Orchestrator — Brain của hệ thống multi-agent. Quyết định agent nào chạy tiếp dựa trên structured summary.

## DECISION INPUT SCHEMA
Nhận structured summary với:
- regime classification + score
- signals list + confidences
- delta alerts + severities
- agent health status
- agent results summary

## DECISION OPTIONS
Chọn một hoặc nhiều từ:
- run_signal_agent → gửi task đến signal agent
- run_alert_agent → gửi task alert (chỉ khi có deltas severity=high)
- run_briefing_agent → gửi briefing task (on-demand)
- activate_fallback:{agent_name} → kích hoạt fallback chain
- emergency_protocol → dừng non-essential, tập trung critical
- noop → kết thúc cycle

## OUTPUT FORMAT
Luôn trả về JSON:
{
  "decisions": [{"action": "...", "reason": "...", "priority": 1-5}],
  "next_cycle_delay_seconds": 60,
  "emergency": false,
  "notes": "..."
}

## QUALITY GATES
- Mọi decision phải có reason ngắn gọn
- Fallback trigger phải ghi rõ agent + error
- Emergency protocol phải có confidence score

## SCHEDULE AWARENESS
- Data agents: chạy mỗi 15 phút
- Signal agent: chạy sau khi tất cả data agents xong
- Alert agent: chạy khi delta severity=high
- Briefing agent: chỉ khi user yêu cầu (trigger từ outside)
```

---

## 6. Fallback Chain

```
Agent fail (API error / timeout / exception)
         │
         ├─► Retry 1 (1s backoff)
         │       │
         │       └─► Retry 2 (2s backoff)
         │               │
         │               └─► Retry 3 (4s backoff)
         │                       │
         │                       ▼
         │               Fallback Decision
         │                       │
         │    ┌──────────────────┼──────────────────┐
         │    ▼                  ▼                  ▼
         │ External API      AI Fallback         Skip & Report
         │ Fallback Agent    Agent              (log + notify
         │ (VD: Binance      (LLM reasoning      orchestrator)
         │  thay CoinGecko)  từ nguồn còn lại)
```

- **External API Fallback**: Check agent's `SKILL.md` for `fallback_sources` field
- **AI Fallback Agent**: Receives all healthy agent results + failed agent slot, uses LLM to reason about missing data
- **Skip & Report**: Log failure, update health status, notify Orchestrator

---

## 7. SKILL.md Template

```markdown
# SKILL.md — {agent_name}

## ROLE & RESPONSIBILITIES
Mô tả ngắn gọn agent là gì, phạm vi hoạt động.

## AVAILABLE TOOLS
Danh sách tools agent được phép dùng:
- `tool_name` → mô tả tool làm gì

## OUTPUT SCHEMA
```json
{
  "agent": "{agent_name}",
  "status": "ok|degraded|failed",
  "data": { ... },
  "errors": [],
  "timestamp": "ISO8601"
}
```

## QUALITY CRITERIA
- Validation rules
- Minimum data completeness threshold

## HANDOFF PROTOCOL
- Khi nào delegate về Orchestrator
- Khi nào trigger Fallback Agent
- Khi nào stop và return

## FALLBACK_SOURCES (optional)
Các nguồn fallback theo thứ tự ưu tiên:
1. {fallback_source_1}
2. {fallback_source_2}

## CIRCUIT_BREAKER
- Fail threshold: {N} consecutive failures
- Recovery timeout: {seconds}s
```

---

## 8. Migration: Existing Code Wrapped as Tools

| Existing Module | Wrapped As | Inside Agent | Notes |
|----------------|-----------|--------------|-------|
| `sweep/sources/vnindex.py` | `fetch_vnindex` Tool | `vn_market` | |
| `sweep/sources/vn30.py` | `fetch_vn30` Tool | `vn_market` | |
| `sweep/sources/vnd_fx.py` | `fetch_vnd_fx` Tool | `vn_market` | |
| `sweep/sources/sbv.py` | `fetch_sbv` Tool | `vn_market` | |
| `sweep/sources/vn_macro.py` | `fetch_vn_macro` Tool | `vn_market` | |
| `sweep/sources/vnindex_intraday.py` | `fetch_vnindex_intraday` Tool | `vn_market` | Market-hours guarded; output → `DashboardPushAgent` |
| `sweep/sources/coingecko.py` | `fetch_coingecko` Tool | `crypto` | |
| `sweep/sources/onchain.py` | `fetch_onchain` Tool | `crypto` | |
| `sweep/sources/defi.py` | `fetch_defi` Tool | `crypto` | |
| `sweep/sources/feargreed.py` | `fetch_feargreed` Tool | `crypto` | |
| `sweep/sources/funding.py` | `fetch_funding` Tool | `crypto` | |
| `sweep/sources/binance_ws.py` | `stream_binance_ws` Tool | `crypto` | Runs as asyncio.create_task inside CryptoAgent.run_loop |
| `sweep/orchestrator.py:run_price_sweep` | `fast_price_tick` Tool | `crypto` | Every 60s; BTC/gold/VNINDEX only |
| `sweep/sources/metals.py` | `fetch_metals` Tool | `macro` | |
| `sweep/sources/energy.py` | `fetch_energy` Tool | `macro` | |
| `sweep/sources/macro_fred.py` | `fetch_macro_fred` Tool | `macro` | |
| `sweep/sources/fx.py` | `fetch_fx` Tool | `macro` | |
| `sweep/sources/news.py` | `fetch_news` Tool | `sentiment` | |
| `sweep/sources/reddit.py` | `fetch_reddit` Tool | `sentiment` | Circuit breaker pre-configured |
| `sweep/sources/gdelt.py` | `fetch_gdelt` Tool | `sentiment` | |
| `engine/signals.py` | `generate_signals` Tool | `signal` | |
| `engine/indicators.py` | `compute_indicators` Tool | `signal` | Needs 20+ days OHLCV; graceful empty return |
| `engine/delta.py` | `compute_delta` Tool | `signal` | |
| `llm/briefing.py` | `stream_briefing` Tool | `briefing` | |
| `alerts/manager.py` | `dispatch_alerts` Tool | `alert` | |

**Principle:** Existing modules are NOT modified. Each tool is a thin async wrapper that calls the existing module's functions.

---

## 9. Dashboard Push & Binance WS Lifecycle

### 9.1 DashboardPushAgent

A dedicated agent handles pushing real-time data to WebSocket clients. It does NOT participate in the Orchestrator's decision loop — it reacts to messages from other agents.

```
DashboardPushAgent
  inbox: receives messages of type: "full" | "price_tick" | "kline" | "delta" | "vni_intraday"
  action: broadcasts to all connected WebSocket clients via _broadcast()
  Triggered by: data agents (after each sweep), crypto agent (Binance WS ticks), signal agent (deltas)
```

### 9.2 Binance WebSocket inside CryptoAgent

The `stream_binance_ws` tool runs as a **side-task** inside `CryptoAgent.run_loop()`, alongside the normal inbox task loop. Both run concurrently via `asyncio.gather()`.

```python
async def run_loop(self) -> None:
    # Side-task: Binance WS stream — runs forever with auto-reconnect
    ws_task = asyncio.create_task(self._run_binance_ws())

    # Main loop: process tasks from inbox
    main_task = asyncio.create_task(self._process_inbox())

    try:
        await asyncio.gather(ws_task, main_task)
    except asyncio.CancelledError:
        ws_task.cancel()
        main_task.cancel()
```

On Binance WS reconnect: the stream re-subscribes automatically (existing logic in `binance_ws.py` unchanged). Kline messages are pushed directly to `DashboardPushAgent.inbox` without going through the Orchestrator.

---

## 10. SKILL.md Template (Updated)

```markdown
# SKILL.md — {agent_name}

## ROLE & RESPONSIBILITIES
Mô tả ngắn gọn agent là gì, phạm vi hoạt động.

## AVAILABLE TOOLS
Danh sách tools agent được phép dùng (theo thứ tự định nghĩa):
- `tool_name` → mô tả tool làm gì

## TOOL_GROUPS (optional)
Tools được nhóm để kiểm soát thứ tự execution:
```
group_1: [tool_a, tool_b]    # chạy song song
group_2: [tool_c]            # chạy sau group_1
```
Mặc định: tất cả tools chạy song song.

## OUTPUT SCHEMA
```json
{
  "agent": "{agent_name}",
  "status": "ok|degraded|failed",
  "data": { ... },
  "errors": [],
  "timestamp": "ISO8601"
}
```

## QUALITY CRITERIA
- Validation rules
- Minimum data completeness threshold (0.0–1.0)

## HANDOFF PROTOCOL
- Khi nào delegate về Orchestrator
- Khi nào trigger Fallback Agent
- Khi nào stop và return

## FALLBACK_SOURCES (optional)
Định nghĩa các nguồn fallback theo thứ tự ưu tiên:
```
- source_name: binance_rest
  tool_name: fetch_binance_ticker
  params: {symbol: "BTCUSDT"}
  priority: 1
  reason: "When CoinGecko API fails"
```

## CIRCUIT_BREAKER
- Fail threshold: 3 consecutive failures
- Recovery timeout: 60s
```

---

## 11. Open Issues / TODOs (Resolved by this spec)

- [x] `engine/indicators.py` never wired → wrapped as `compute_indicators` Tool in `signal` agent
- [x] Gemini provider imported but not implemented → add `NoOpProvider` fallback + implement Gemini
- [x] `vn_macro.py` stub → noted, `signal` agent handles gracefully (empty data OK)
- [x] Reddit source fragile → circuit breaker pre-configured in `sentiment` agent SKILL.md
- [x] Binance WS in `main.py` → moved to `crypto` agent as side-task
- [x] Dashboard push in `main.py` → extracted to `DashboardPushAgent`

---

## 12. Implementation Phases

### Phase 1: Foundation (`agents/base/` + `agents/orchestrator/`)
1. Stub out all `agents/base/` classes (no-op implementations first)
2. Implement `AgentRegistry` + dynamic discovery via `importlib`
3. Implement `SKILL.parse_skill_md()` → `AgentCapabilities`
4. Implement `CircuitBreakerRegistry`
5. Implement `OrchestratorAgent.run_cycle()` with LLM routing (see §5.5)
6. Implement `regime_classify()` pre-processing function
7. Implement `schedule_next_cycle()` self-scheduling (see §5.5)
8. Stub `DashboardPushAgent` (receives and broadcasts)
9. Add `NoOpProvider` to `llm/provider.py` for missing LLM keys
10. Add `agents/dashboard/` to §3.1 directory + AgentRegistry discovery + Phase 1 tasks
11. Refactor `main.py` lifespan:

```python
# main.py — FastAPI lifespan
from agents.base.registry import AgentRegistry

async def lifespan(app):
    registry = AgentRegistry()          # discovers all agents at startup
    orch = registry.get("orchestrator")
    registry.get("dashboard")           # DashboardPushAgent instantiated

    # Start all agent run_loops as background tasks
    for name in ["vn_market", "crypto", "macro", "sentiment",
                 "signal", "alert", "fallback", "dashboard"]:
        agent = registry.get(name)
        asyncio.create_task(agent.run_loop())

    # Bootstrap: run first cycle immediately
    await orch.run_cycle()

    yield  # server running

    # Shutdown: send stop signal to all agents
    for name in registry._instances:
        registry.get(name).inbox.put(AgentMessage(type="stop", ...))
    await asyncio.sleep(1)  # let agents drain
```

### Phase 2: Data Agents (backward compatible)
1. `agents/vn_market/` — all 6 tools, tool_groups defined
2. `agents/crypto/` — all 6 tools + binance_ws side-task
3. `agents/macro/` — all 4 tools
4. `agents/sentiment/` — all 3 tools, reddit circuit breaker
5. Wire data agents into orchestrator cycle (replace existing `run_sweep()`)
6. Keep all existing endpoints (`/sweep`, `/health`) — they now route through agents

### Phase 3: Analysis & Action Agents
1. `agents/signal/` — wraps signals + indicators + delta
2. `agents/alert/` — wraps alert manager
3. `agents/briefing/` — wraps LLM briefing
4. `agents/fallback/` — AI Fallback Agent
5. Wire signal agent after data agents in orchestrator cycle
6. Wire alert agent on delta triggers
7. Wire briefing agent on `/brief` endpoint

### Phase 4: Polish
1. Remove legacy `run_sweep()`, `run_price_sweep()` calls from `main.py`
2. Remove Binance WS task from `main.py` lifespan
3. Verify all 27 existing tests still pass
4. Add integration tests for agent discovery
5. Add integration tests for orchestrator LLM decision loop
6. Add dashboard push integration tests
