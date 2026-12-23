"""Decision forensics: what every stage contributed to each journalled decision,
what actually happened, and which stage blocked the right call.

For every journal record (latest attempt per date) this builds one trace row:
  inputs     pregate / edge-gate verdicts, agent errors, token use
  analysts   fundamentals / sentiment / technicals: signal, confidence
  kronos     median predicted move, direction score, samples, availability
  forecast   ensemble P(up) per horizon (deterministic forecast node)
  debate     bull / bear position + confidence, gap, judge side + confidence
  risk       mode, veto, veto votes that fired, max_position_size
  decision   PM action, confidence, LLM-proposed size, final (Kelly) size
  outcome    realized move + zone at 1d / 1w / 1m under the trader profile

Attribution: for a decision whose 1w zone is UP or DOWN, the first stage (in
pipeline order) that pointed away from the right call is recorded as the
blocking stage:
    agent_error > pregate_skip > edge_gate_skip > risk_veto > risk_zero_size
    > pm_hold (PM held with room to trade) > pm_wrong_way > ok

Each stage's own directional call is also scored against the realized zone
(stage contribution table), so the report shows which voices carried signal.

Usage:
  python scripts/decision_forensics.py --root logs/decisions/nasdaq_focus --name baseline_2024
  python scripts/decision_forensics.py --root logs/decisions/rklb_luna_head --name rklb_luna_head
Writes reports/autopsy/<name>/{trace.csv, summary.md, summary.json}
"""
from __future__ import annotations

import argparse
import glob
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from argos.eval.desk_metric import (bands, baselines, correct_path, label,  # noqa: E402
                                    load_profile, profile_hash, score)

HZ = ("1d", "1w", "1m")


def latest(path: str) -> dict | None:
    last = None
    for line in open(path, encoding="utf-8"):
        if line.strip():
            last = json.loads(line)
    return last


def load_prices(ticker: str) -> pd.DataFrame:
    files = sorted(glob.glob(str(REPO / "data" / "cache" / "ohlcv" / f"{ticker}_*.pkl")),
                   key=lambda p: Path(p).stat().st_mtime)
    if not files:
        import yfinance as yf
        df = yf.download(ticker, start="2015-01-01", auto_adjust=True, progress=False)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = [c[0] for c in df.columns]
        return df
    df = pd.read_pickle(files[-1])
    df.index = pd.to_datetime(df.index)
    if df.index.tz is not None:
        df.index = df.index.tz_localize(None)
    return df


def sig_dir(s: str | None) -> int:
    s = (s or "").lower()
    return 1 if s in ("bullish", "buy", "bull", "up", "long") else -1 if s in ("bearish", "sell", "bear", "down", "short") else 0


def trace_row(r: dict) -> dict:
    a = r.get("analyst_signals") or {}
    k = r.get("kronos_forecast") or {}
    mh = r.get("multi_horizon_forecast") or {}
    ens = mh.get("ensemble_by_horizon") or {}
    db = r.get("debate") or {}
    bull, bear = db.get("bull") or {}, db.get("bear") or {}
    jv = r.get("judge_verdict") or {}
    rv = r.get("risk_verdict") or {}
    fd = r.get("final_decision") or {}
    pg = r.get("pregate_verdict") or {}
    gv = r.get("gate_verdict") or {}
    errs = [e for e in (r.get("errors") or []) if isinstance(e, str)]
    agent_errs = [e for e in errs if "node failed" in e or "exhausted" in e]
    paths = k.get("mean_forecast")
    row = {
        "ticker": r.get("ticker"), "date": r.get("date"), "argos_version": r.get("argos_version"),
        "tokens": ((r.get("token_usage") or {}).get("totals") or {}).get("total_tokens"),
        "n_errors": len(errs), "agent_errors": "; ".join(e[:80] for e in agent_errs),
        "kronos_missing": any(e.startswith("kronos_unavailable") for e in errs) or not k,
        "pregate_skip": bool(pg.get("skip")) if pg else False,
        "gate_skip": bool(gv.get("skip")) if gv else False,
        "kronos_move_pct": k.get("predicted_move_pct"), "kronos_dir": k.get("direction_score"),
        "kronos_n": k.get("n_samples"),
        "ens_pup_1d": (ens.get("1d") or {}).get("probability_up"),
        "ens_pup_1w": (ens.get("1w") or {}).get("probability_up"),
        "ens_pup_1m": (ens.get("1m") or {}).get("probability_up"),
        "bull_pos": bull.get("position"), "bull_conf": bull.get("confidence"),
        "bear_pos": bear.get("position"), "bear_conf": bear.get("confidence"),
        "judge_side": jv.get("winner_side"), "judge_conf": jv.get("confidence"),
        "risk_mode": rv.get("mode"), "risk_veto": rv.get("veto"),
        "risk_votes_fired": ",".join(v["name"] for v in (rv.get("veto_votes") or []) if v.get("veto")),
        "risk_max_size": rv.get("max_position_size"),
        "action": (fd.get("action") or "hold").lower(), "pm_conf": fd.get("confidence"),
        "size_llm": fd.get("sizing_llm_original"), "size_final": fd.get("position_size"),
        "rationale": (fd.get("rationale") or "")[:300].replace("\n", " "),
    }
    for name in ("fundamentals", "sentiment", "technicals"):
        s = a.get(name) or {}
        row[f"{name}_sig"] = s.get("signal")
        row[f"{name}_conf"] = s.get("confidence")
        row[f"{name}_dropped"] = bool(s.get("dropped"))
    return row


def blocking_stage(row: dict, zone: str) -> str:
    want = "buy" if zone == "UP" else "sell" if zone == "DOWN" else "hold"
    if row["action"] == want:
        return "ok"
    if row["agent_errors"]:
        return "agent_error"
    if row["pregate_skip"]:
        return "pregate_skip"
    if row["gate_skip"]:
        return "edge_gate_skip"
    if row["risk_veto"]:
        return "risk_veto"
    if row["action"] == "hold" and (row["risk_max_size"] is not None and float(row["risk_max_size"]) == 0.0):
        return "risk_zero_size"
    if row["action"] == "hold":
        return "pm_hold"
    return "pm_wrong_way"


STAGE_CALLS = {
    "fundamentals": lambda r: sig_dir(r["fundamentals_sig"]),
    "sentiment": lambda r: sig_dir(r["sentiment_sig"]),
    "technicals": lambda r: sig_dir(r["technicals_sig"]),
    "kronos_sign": lambda r: int(np.sign(r["kronos_move_pct"])) if pd.notna(r["kronos_move_pct"]) else 0,
    "ensemble_1w": lambda r: (1 if r["ens_pup_1w"] > 0.55 else -1 if r["ens_pup_1w"] < 0.45 else 0)
                   if r["ens_pup_1w"] is not None else 0,
    "debate_gap": lambda r: (1 if (r["bull_conf"] or 0) - (r["bear_conf"] or 0) >= 0.15 else
                             -1 if (r["bear_conf"] or 0) - (r["bull_conf"] or 0) >= 0.15 else 0),
    "judge": lambda r: sig_dir(r["judge_side"]),
    "final_decision": lambda r: sig_dir(r["action"]),
}


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Windows console
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, help="journal root with <TICKER>/<TICKER>_<date>.jsonl")
    ap.add_argument("--name", required=True)
    ap.add_argument("--profile", default="default_swing")
    args = ap.parse_args()

    prof = load_profile(args.profile)
    bd = bands(prof)
    rows = []
    for tdir in sorted(Path(args.root).iterdir()):
        if not tdir.is_dir() or tdir.name.startswith("_"):
            continue
        px = load_prices(tdir.name)
        for f in sorted(tdir.glob(f"{tdir.name}_*.jsonl")):
            r = latest(str(f))
            if not r or not r.get("final_decision"):
                continue
            row = trace_row(r)
            for h in HZ:
                lab = label(px, row["date"], bd[h])
                row[f"r_{h}"] = lab["r_pct"]
                row[f"zone_{h}"] = lab["zone"]
                row[f"ok_path_{h}"] = correct_path(row["action"], lab) if lab["zone"] else None
            row["blocking_stage_1w"] = blocking_stage(row, row["zone_1w"]) if row["zone_1w"] else None
            rows.append(row)
    df = pd.DataFrame(rows)
    out = REPO / "reports" / "autopsy" / args.name
    out.mkdir(parents=True, exist_ok=True)
    df.to_csv(out / "trace.csv", index=False)

    md = [f"# Decision forensics: {args.name}", "",
          f"Journals: `{args.root}` · {len(df)} decisions · tickers {sorted(df.ticker.unique())} · "
          f"profile `{args.profile}` ({profile_hash(prof)}): "
          + ", ".join(f"{h} ±{bd[h].hold_band_pct}/±{bd[h].critical_pct}" for h in HZ)
          + " · gray soft", "",
          f"Decisions with an agent error: {int((df.agent_errors != '').sum())} · Kronos missing: "
          f"{int(df.kronos_missing.sum())} · mean tokens/decision: {df.tokens.mean():.0f}", ""]
    summary = {"name": args.name, "n": len(df), "horizons": {}}

    md += ["## Desk score per horizon (vs naive policies on the same dates)", "",
           "| h | n | Argos soft acc [95% CI] | path acc | always-HOLD | always-BUY | always-SELL | random same mix | macro-F1 (Argos / HOLD) | UP capture | DOWN capture | wrong-way | missed big | B/H/S |",
           "|---|---:|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---|"]
    for h in HZ:
        d = df[df[f"zone_{h}"].notna()]
        if d.empty:
            continue
        s = score(d.action, d[f"zone_{h}"], path_ok=d[f"ok_path_{h}"])
        b = baselines(list(d[f"zone_{h}"]), s["mix"])
        summary["horizons"][h] = {"argos": s, "baselines": b}
        rnd = b.get("random_same_mix", {}).get("accuracy")
        md.append(f"| {h} | {s['n']} | {s['accuracy']*100:.1f} [{s['accuracy_ci95'][0]*100:.0f}–{s['accuracy_ci95'][1]*100:.0f}] | "
                  f"{(s.get('accuracy_path') or 0)*100:.1f} | {b['always_hold']['accuracy']*100:.1f} | "
                  f"{b['always_buy']['accuracy']*100:.1f} | {b['always_sell']['accuracy']*100:.1f} | "
                  f"{(rnd or 0)*100:.1f} | {s['macro_f1']:.2f} / {b['always_hold']['macro_f1']:.2f} | "
                  f"{(s['up_capture'] or 0)*100:.0f}% of {s['zone_counts']['UP']} | "
                  f"{(s['down_capture'] or 0)*100:.0f}% of {s['zone_counts']['DOWN']} | {s['wrong_way']} | "
                  f"{s['missed_big_moves']} | {s['mix']['buy']}/{s['mix']['hold']}/{s['mix']['sell']} |")

    big = df[df.zone_1w.isin(["UP", "DOWN"])]
    vc = big.blocking_stage_1w.value_counts()
    md += ["", f"## Where the 1-week big moves were lost ({len(big)} UP/DOWN weeks)", "",
           "| first blocking stage | n | share |", "|---|---:|---:|"]
    md += [f"| {k} | {v} | {v/len(big)*100:.0f}% |" for k, v in vc.items()] if len(big) else []
    summary["blocking_stage_1w"] = vc.to_dict()

    md += ["", "## Stage contribution (each stage's own direction vs the realized 1-week zone)", "",
           "Call = +1 bullish / −1 bearish / 0 abstain. Hit = bullish on UP or GRAY+, bearish on DOWN or GRAY−. "
           "Big-move hit = right direction on UP/DOWN weeks only.", "",
           "| stage | coverage (non-abstain) | hit rate when calling | big-move hit rate | bullish share | n |",
           "|---|---:|---:|---:|---:|---:|"]
    zd = df[df.zone_1w.notna()]
    contrib = {}
    for st, fn in STAGE_CALLS.items():
        calls = np.array([fn(r) for _, r in zd.iterrows()])
        z = zd.zone_1w.to_numpy()
        real = np.where(np.isin(z, ["UP", "GRAY+"]), 1, np.where(np.isin(z, ["DOWN", "GRAY-"]), -1, 0))
        m = (calls != 0) & (real != 0)
        mb = (calls != 0) & np.isin(z, ["UP", "DOWN"])
        hit = float((calls[m] == real[m]).mean()) if m.sum() else None
        bh = float((calls[mb] == real[mb]).mean()) if mb.sum() else None
        cov = float((calls != 0).mean())
        bull = float((calls == 1).sum() / max(1, (calls != 0).sum()))
        contrib[st] = {"coverage": cov, "hit": hit, "big_hit": bh, "bull_share": bull, "n": int(len(calls))}
        md.append(f"| {st} | {cov*100:.0f}% | {'' if hit is None else f'{hit*100:.0f}%'} (n={int(m.sum())}) | "
                  f"{'' if bh is None else f'{bh*100:.0f}%'} (n={int(mb.sum())}) | {bull*100:.0f}% | {len(calls)} |")
    up_share = float(np.isin(zd.zone_1w, ["UP", "GRAY+"]).sum() / max(1, (~zd.zone_1w.eq("FLAT")).sum()))
    md += ["", f"Base rate: {up_share*100:.0f}% of non-flat weeks went up, so always-bullish scores that hit rate."]
    summary["stage_contribution_1w"] = contrib

    (out / "summary.md").write_text("\n".join(md), encoding="utf-8")
    (out / "summary.json").write_text(json.dumps(summary, indent=1, default=float), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
