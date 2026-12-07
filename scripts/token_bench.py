"""Zero-spend token bench — what does one convened committee decision cost,
before vs after the token-management changes?

Runs the REAL LangGraph pipeline (real OHLCV, real Finnhub headlines, real
EDGAR fundamentals, real prompts) but swaps every agent's LLM for a fake
that records the exact prompt it was sent and returns a schema-valid,
fixed-length canned answer. No provider is called; the token budget is
untouched.

Arms (same tickers × dates, same canned outputs, so only the PROMPTS differ):
  before   TECHNICALS_MODE=llm  RISK_MODE=llm  SENTIMENT_RELEVANT_ONLY=0
           (20 unfiltered headlines)  AGENT_MEMO=0  DEBATE_COMPACT_EVIDENCE=0
           — the pre-change pipeline
  after    current defaults: rule technicals + rule risk, relevance-filtered
           headlines (≤12)
  after_repeat_live
           the "after" pipeline run a second time on the same live session
           with unchanged evidence — sentiment / fundamentals memo hits

Measured: LLM calls per decision and prompt characters per agent.
Input tokens are estimated as chars ÷ R, where R is calibrated from the
pre-change live journals (single-call agents: provider-reported input tokens
vs journalled prompt characters). Output tokens are NOT measured here
(canned); they are bounded by the per-agent caps (model_router.MAX_OUTPUT_TOKENS)
and the real values come from the first live run.

The pre-gate is disabled in all arms (we measure the cost of a CONVENED
decision); in production the pre-gate skips quiet days at 0 tokens.

Usage:
    python scripts/token_bench.py                            # KO, ORCL, TSLA × 3 dates
    python scripts/token_bench.py --tickers KO --dates 2026-11-20
Writes reports/tokens/bench.{json,md}.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import statistics
import sys
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, get_args, get_origin

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

from dotenv import load_dotenv  # noqa: E402
load_dotenv(REPO_ROOT / ".env", override=True)

OUT_DIR = REPO_ROOT / "reports" / "tokens"
DEFAULT_TICKERS = ["KO", "ORCL", "TSLA"]
DEFAULT_DATES = ["2026-10-15", "2026-11-05", "2026-11-20"]

# ~80-word answer — the length the prompts now ask for
CANNED = ("The evidence is mixed: momentum indicators lean one way while the longer trend and the "
          "fundamental picture lean the other, and the headline flow adds little beyond what price "
          "already shows. Confidence is moderate because the signals disagree across timeframes and "
          "the forecast uncertainty band is wide; the main risk is a gap through the stop around the "
          "next scheduled catalyst. ") * 1

LLM_MODULES = ("debate", "edge_gate", "exit_manager", "fundamentals", "judge",
               "portfolio_manager", "risk_manager", "sentiment", "technicals")


# ── fake LLM ────────────────────────────────────────────────────────────────

def _fake_value(name: str, ann: Any, agent: str):
    origin = get_origin(ann)
    args = get_args(ann)
    if origin is not None and type(None) in args:                 # Optional[...]
        return None
    if str(origin).endswith("Literal"):
        prefs = {"position": {"bull": "buy", "bear": "sell"}.get(agent),
                 "signal": "bullish", "action": "buy", "winner": "A", "winner_side": "bull"}
        p = prefs.get(name)
        return p if p in args else args[0]
    if ann is bool:
        return name == "proceed"
    if ann is float:
        return 0.05 if name in ("max_position_size", "position_size") else 0.6
    if ann is int:
        return 0
    if ann is str:
        return CANNED
    if origin is list:
        return ["factor one: indicator reading", "factor two: trend context", "factor three: news flow"]
    if origin is dict or ann is dict:
        return {}
    return None


class FakeLLM:
    def __init__(self, agent: str, log: list):
        self.agent, self.log, self.schema = agent, log, None

    def with_structured_output(self, schema, **_):
        c = FakeLLM(self.agent, self.log)
        c.schema = schema
        return c

    def bind(self, *a, **k):
        return self

    def invoke(self, messages, **_):
        chars = 0
        for m in messages:
            content = m[1] if isinstance(m, (tuple, list)) else getattr(m, "content", str(m))
            chars += len(str(content))
        self.log.append({"agent": self.agent, "chars": chars})
        if self.schema is None:
            from types import SimpleNamespace
            return SimpleNamespace(content=CANNED)
        data = {n: _fake_value(n, f.annotation, self.agent)
                for n, f in self.schema.model_fields.items() if f.is_required()}
        return self.schema(**data)


@contextmanager
def _patched_llms(log: list):
    import importlib
    saved = {}
    for name in LLM_MODULES:
        mod = importlib.import_module(f"argos.nodes.{name}")
        saved[mod] = mod.get_llm
        mod.get_llm = lambda agent, _log=log: FakeLLM(agent, _log)
    try:
        yield
    finally:
        for mod, fn in saved.items():
            mod.get_llm = fn


@contextmanager
def _env(**kv):
    old = {k: os.environ.get(k) for k in kv}
    os.environ.update({k: str(v) for k, v in kv.items()})
    try:
        yield
    finally:
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


# ── calibration ─────────────────────────────────────────────────────────────

def calibrate_chars_per_token() -> dict:
    ratios = []
    live = REPO_ROOT / "logs" / "decisions" / "live"
    for fp in sorted(live.rglob("*.jsonl")) if live.exists() else []:
        for line in fp.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            prompts = r.get("analyst_prompts") or {}
            for key, v in ((r.get("token_usage") or {}).get("per_agent") or {}).items():
                agent = key.split("/")[0]
                p = prompts.get(agent)
                if not isinstance(p, dict) or v.get("calls") != 1 or not v.get("input_tokens"):
                    continue
                chars = len(p.get("system") or "") + len(p.get("user") or "")
                if chars > 500:
                    ratios.append(chars / v["input_tokens"])
    if len(ratios) >= 3:
        return {"chars_per_token": round(statistics.median(ratios), 3), "n": len(ratios),
                "basis": "median over single-call agents in pre-change live journals"}
    return {"chars_per_token": 3.0, "n": 0, "basis": "default 3.0 (no calibration data)"}


# ── runs ────────────────────────────────────────────────────────────────────

ARMS = {
    "before": {"TECHNICALS_MODE": "llm", "RISK_MODE": "llm", "SENTIMENT_RELEVANT_ONLY": "0", "AGENT_MEMO": "0",
               "DEBATE_COMPACT_EVIDENCE": "0"},
    "after": {"TECHNICALS_MODE": "rules", "RISK_MODE": "rules", "SENTIMENT_RELEVANT_ONLY": "1", "AGENT_MEMO": "0"},
}


def run_one(ticker: str, as_of: str, arm_env: dict, live_memo: bool = False,
            news_max: int | None = None) -> list[dict]:
    from argos.data.ohlcv_loader import load_ohlcv
    from argos.graph import compile_graph, create_initial_state
    from argos.nodes import sentiment as smod
    log: list = []
    window = load_ohlcv(ticker, as_of)
    state = create_initial_state(ticker=ticker, as_of_date=as_of, ohlcv_window=window)
    saved_max = smod.NEWS_MAX_ITEMS
    if news_max:
        smod.NEWS_MAX_ITEMS = news_max
    import argos.market_calendar as mc
    saved_live = mc.is_live_as_of
    if live_memo:
        mc.is_live_as_of = lambda a, market="nasdaq": True
    try:
        with _env(**arm_env), _patched_llms(log):
            compile_graph().invoke(state)
    finally:
        smod.NEWS_MAX_ITEMS = saved_max
        mc.is_live_as_of = saved_live
    return log


def summarize(runs: list[list[dict]], cpt: float) -> dict:
    per_agent: dict[str, list[int]] = {}
    calls, totals = [], []
    for log in runs:
        calls.append(len(log))
        totals.append(sum(c["chars"] for c in log))
        agg: dict[str, int] = {}
        for c in log:
            agg[c["agent"]] = agg.get(c["agent"], 0) + c["chars"]
        for a, v in agg.items():
            per_agent.setdefault(a, []).append(v)
    n = len(runs)
    return {
        "n_decisions": n,
        "llm_calls_mean": round(statistics.mean(calls), 2) if calls else 0,
        "prompt_chars_mean": round(statistics.mean(totals)) if totals else 0,
        "input_tokens_est_mean": round(statistics.mean(totals) / cpt) if totals else 0,
        "per_agent_input_tokens_est": {a: round(sum(v) / n / cpt) for a, v in sorted(per_agent.items())},
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--tickers", default=",".join(DEFAULT_TICKERS))
    ap.add_argument("--dates", default=",".join(DEFAULT_DATES))
    args = ap.parse_args()
    logging.basicConfig(level=logging.WARNING)
    tickers = [t.strip().upper() for t in args.tickers.split(",") if t.strip()]
    dates = [d.strip() for d in args.dates.split(",") if d.strip()]

    cal = calibrate_chars_per_token()
    cpt = cal["chars_per_token"]
    memo_dir = Path(tempfile.mkdtemp(prefix="argos_bench_memo_"))
    from argos import agent_memo
    agent_memo.MEMO_DIR = memo_dir            # never touch the real memo cache

    base_env = {"PREGATE_ENABLED": "0", "ARGOS_SPEND_LOG_DISABLED": "1",
                "KRONOS_ENDPOINT_URL": "", "PAPER_PORTFOLIO_PATH": str(memo_dir / "no_portfolio.json")}
    results: dict[str, list] = {"before": [], "after": [], "after_repeat_live": []}
    with _env(**base_env):
        for t in tickers:
            for d in dates:
                print(f"  {t} {d} …", flush=True)
                results["before"].append(run_one(t, d, ARMS["before"], news_max=20))
                results["after"].append(run_one(t, d, ARMS["after"]))
                # live re-run on unchanged evidence: first run fills the memo, second hits it
                live_env = {**ARMS["after"], "AGENT_MEMO": "1"}
                run_one(t, d, live_env, live_memo=True)
                results["after_repeat_live"].append(run_one(t, d, live_env, live_memo=True))

    summary = {k: summarize(v, cpt) for k, v in results.items()}
    b, a, r = (summary[k]["input_tokens_est_mean"] for k in ("before", "after", "after_repeat_live"))
    out = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "tickers": tickers, "dates": dates, "calibration": cal,
        "arms": {k: ARMS.get(k, {**ARMS["after"], "AGENT_MEMO": "1", "live": True}) for k in results},
        "summary": summary,
        "reduction_input_tokens_pct": {"after_vs_before": round(100 * (1 - a / b), 1) if b else None,
                                       "repeat_live_vs_before": round(100 * (1 - r / b), 1) if b else None},
        "output_token_caps": __import__("argos.model_router", fromlist=["MAX_OUTPUT_TOKENS"]).MAX_OUTPUT_TOKENS,
        "caveats": [
            "Input tokens are chars ÷ calibrated chars-per-token, not provider counts.",
            "Outputs are canned (~80 words) in every arm, so downstream prompts that embed earlier "
            "outputs (bear sees bull, PM sees all) are shorter than with real, longer LLM answers "
            "— the 'before' arm is therefore an UNDERestimate of the old cost.",
            "Output tokens (incl. Gemini thinking) are not measured here; they are bounded by the "
            "per-agent caps and must be measured on a live run.",
            "Pre-gate disabled: this is the cost of a convened decision; skipped days cost 0.",
        ],
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "bench.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    (OUT_DIR / "bench.md").write_text(render_md(out), encoding="utf-8")
    print(render_md(out))


def render_md(o: dict) -> str:
    s = o["summary"]
    agents = sorted({a for v in s.values() for a in v["per_agent_input_tokens_est"]})
    L = ["# Token bench — input tokens per convened decision (zero-spend)", "",
         f"Generated {o['generated_at']} · tickers {', '.join(o['tickers'])} · dates {', '.join(o['dates'])} "
         f"· n = {s['before']['n_decisions']} decisions per arm.",
         f"Chars per token: {o['calibration']['chars_per_token']} ({o['calibration']['basis']}, "
         f"n = {o['calibration']['n']}).", "",
         "| | before | after | after, repeat live run |", "|---|---:|---:|---:|",
         f"| LLM calls / decision | {s['before']['llm_calls_mean']} | {s['after']['llm_calls_mean']} | "
         f"{s['after_repeat_live']['llm_calls_mean']} |",
         f"| input tokens / decision (est.) | {s['before']['input_tokens_est_mean']:,} | "
         f"{s['after']['input_tokens_est_mean']:,} | {s['after_repeat_live']['input_tokens_est_mean']:,} |"]
    for a in agents:
        L.append(f"| · {a} | " + " | ".join(f"{s[k]['per_agent_input_tokens_est'].get(a, 0):,}"
                                           for k in ("before", "after", "after_repeat_live")) + " |")
    red = o["reduction_input_tokens_pct"]
    L += ["", f"Input-token reduction: **{red['after_vs_before']}%** for a fresh decision, "
              f"**{red['repeat_live_vs_before']}%** for a repeat live run on unchanged evidence.", "",
          "Output caps per agent (tokens): " + ", ".join(f"{k} {v}" for k, v in o["output_token_caps"].items()),
          "", "Caveats:"] + [f"- {c}" for c in o["caveats"]]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()
