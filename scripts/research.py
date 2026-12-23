"""Research brief for one stock. The agents research; the trader decides.

Writes reports/research/<TICKER>_<date>/: chart.png (price, Bollinger bands, RSI), brief.md (technical values,
Kronos forecast, fundamentals and news at long horizons, bull vs bear, risk advisor's risks / % of portfolio /
horizon) and record.json (full state, every prompt, for audit).

Usage: python scripts/research.py AAPL --horizon 20 [--as-of 2024-03-01]
"""
import argparse
import json
import sys
from datetime import date
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from dotenv import load_dotenv  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

from argos.data.ohlcv_loader import load_ohlcv  # noqa: E402
from argos.graph import create_initial_state  # noqa: E402
from argos.indicators.engine import _bollinger, _rsi  # noqa: E402
from argos.research import LONG_HORIZON_DAYS, build_research_graph  # noqa: E402


def chart(df: pd.DataFrame, ticker: str, path: Path) -> dict:
    close = df["close"]
    up, mid, low, _ = _bollinger(close, 20, 2.0)
    rsi = _rsi(close, 14)
    tail = slice(-120, None)
    fig, (a, b) = plt.subplots(2, 1, figsize=(10, 6), sharex=True, gridspec_kw={"height_ratios": [3, 1]})
    a.plot(df.index[tail], close[tail], color="#1E2761", lw=1.6, label="Close")
    a.plot(df.index[tail], mid[tail], color="#6B7280", lw=1, label="20-day average")
    a.fill_between(df.index[tail], low[tail], up[tail], color="#A7BFE8", alpha=0.35, label="Bollinger bands (20, 2)")
    a.set_title(f"{ticker}: last 120 sessions"); a.legend(loc="upper left", frameon=False)
    b.plot(df.index[tail], rsi[tail], color="#F96167", lw=1.3)
    for lvl in (30, 70):
        b.axhline(lvl, color="#6B7280", lw=0.8, ls="--")
    b.set_ylim(0, 100); b.set_ylabel("RSI 14")
    for ax in (a, b):
        ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)
    c, u, l_ = close.iloc[-1], up.iloc[-1], low.iloc[-1]
    return {"close": c, "rsi_14": rsi.iloc[-1], "bb_upper": u, "bb_middle": mid.iloc[-1], "bb_lower": l_,
            "bb_percent_b": (c - l_) / (u - l_) if u > l_ else float("nan"),
            "return_20d_pct": 100 * (c / close.iloc[-21] - 1) if len(close) > 21 else float("nan")}


def agent_block(name: str, sig: dict | None) -> str:
    if not sig:
        return f"### {name}\n(not available)\n"
    head = " · ".join(f"{k}: {sig[k]}" for k in ("signal", "position", "confidence") if k in sig)
    ev = sig.get("strongest_evidence")
    return f"### {name}\n{head}\n\n{(('**Strongest evidence:** ' + str(ev) + chr(10) + chr(10)) if ev else '')}{sig.get('reasoning', '')}\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("ticker")
    ap.add_argument("--horizon", type=int, default=20, help="planned holding period, trading days")
    ap.add_argument("--as-of", default=date.today().isoformat())
    a = ap.parse_args()
    t = a.ticker.upper()
    window = load_ohlcv(t, a.as_of, allow_today=a.as_of == date.today().isoformat())
    df = pd.DataFrame(window["ohlcv"]).set_index("date")
    df.index = pd.to_datetime(df.index)
    out = ROOT / "reports" / "research" / f"{t}_{a.as_of}"
    out.mkdir(parents=True, exist_ok=True)
    tech = chart(df, t, out / "chart.png")

    state = create_initial_state(t, a.as_of, window)
    state["horizon_days"] = a.horizon
    res = build_research_graph().compile().invoke(state)
    (out / "record.json").write_text(json.dumps(res, default=str, indent=1), encoding="utf-8")

    rb = res.get("risk_brief") or {}
    long_h = a.horizon >= LONG_HORIZON_DAYS
    lines = [
        f"# {t} research brief, as of {a.as_of} ({a.horizon}-day horizon)", "",
        "![chart](chart.png)", "",
        "## Technical values", "| close | RSI 14 | Bollinger lower / middle / upper | %B | 20-day return |",
        "|---:|---:|---|---:|---:|",
        f"| {tech['close']:.2f} | {tech['rsi_14']:.1f} | {tech['bb_lower']:.2f} / {tech['bb_middle']:.2f} / "
        f"{tech['bb_upper']:.2f} | {tech['bb_percent_b']:.2f} | {tech['return_20d_pct']:+.1f}% |", "",
        agent_block("Technicals analyst", res.get("technicals_signal")),
        "## Kronos forecast", "```", json.dumps(res.get("kronos_forecast") or "not available", default=str, indent=1), "```", "",
        agent_block("Fundamentals", res.get("fundamentals_signal")) if long_h else
        f"Fundamentals and news: not run (horizon under {LONG_HORIZON_DAYS} days).\n",
        agent_block("News sentiment", res.get("sentiment_signal")) if long_h else "",
        "## Both sides", agent_block("Bull case", res.get("bull_argument")), agent_block("Bear case", res.get("bear_argument")),
        "## Risk advisor",
        *([f"- {r}" for r in rb.get("risks", [])] or ["(risk advisor failed; see record.json errors)"]), "",
        f"**Suggested maximum position:** {rb.get('position_pct', '-')}% of portfolio  ",
        f"**Suggested horizon:** {rb.get('horizon_days', '-')} trading days  ",
        f"**Confidence:** {rb.get('confidence', '-')}", "", rb.get("reasoning", ""), "",
        "## Decision: yours",
        "Argos does not say buy or sell. In our tests, single-stock direction calls were about 50% right overall "
        "(40% to 82% depending on stock and period).",
    ]
    if res.get("errors"):
        lines += ["", "## Errors in this run", *[f"- {e}" for e in res["errors"]]]
    (out / "brief.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {out / 'brief.md'}")


if __name__ == "__main__":
    main()
