"""Debate protocol switches + replay harness (offline, 0 tokens)."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
PROTO_ENV = ("DEBATE_PROMPT_SET", "DEBATE_FIRST_SPEAKER", "DEBATE_SHOW_OPPONENT_CONFIDENCE", "ENTITY_MASK",
             "DEBATE_EVIDENCE", "CARD_LEAN")
NAMES = ("NVIDIA Corporation", "Nvidia")


@pytest.fixture(autouse=True)
def _clean_protocol_env(monkeypatch):
    for k in PROTO_ENV:
        monkeypatch.delenv(k, raising=False)
    import argos.entity_mask as em
    monkeypatch.setattr(em, "aliases_for", lambda t: NAMES)   # no network name lookup


def _arg(side, conf=0.62, rnd=1):
    return {"round": rnd, "side": side, "position": "buy" if side == "bull" else "sell", "confidence": conf,
            "strongest_evidence": f"{side} evidence RSI 61.2", "rebuttal_of_opposing_view": f"{side} rebuttal",
            "reasoning": f"{side} reasoning for NVDA, Nvidia on 2024-03-08", "evidence_summary": "s"}


def _state(**kw):
    st = {
        "ticker": "NVDA", "as_of_date": "2024-03-15",
        "fundamentals_signal": {"signal": "bullish", "confidence": 0.7, "key_factors": ["FY2024 revenue up"],
                                "reasoning": "NVIDIA Corporation beat estimates (reported 2024-02-21)."},
        "sentiment_signal": {"signal": "neutral", "confidence": 0.5, "key_factors": [], "reasoning": "mixed",
                             "news": {"headlines": [{"id": "N1", "datetime": "2024-03-12T14:00:00Z",
                                                     "headline": "Nvidia CEO Jensen Huang keynote on March 18"}]}},
        "technicals_signal": {"signal": "bullish", "confidence": 0.6, "key_factors": ["trend"], "reasoning": "up"},
        "kronos_forecast": {"mean_forecast": [880.1, 884.5], "predicted_move_pct": 1.2,
                            "uncertainty_normalized": [0.01, 0.012], "last_input_close": 878.4},
        "debate_round": 1, "debate_transcript": [], "analyst_prompts": {},
        "bull_argument": None, "bear_argument": None,
    }
    st.update(kw)
    return st


def _h(*parts: str) -> str:
    return hashlib.sha256("\x1e".join(parts).encode("utf-8")).hexdigest()[:16]


# ── legacy defaults are frozen ──────────────────────────────────────────────

# Computed with the pre-switch code (commit ec23aa1) and byte-identical to it
# on 9 real journal records as well (rounds 1 and 2, both sides). Changing a legacy prompt
# breaks comparability with every journal — bump these only on purpose.
GOLDEN = {"bull_r1": "bd76a447c9242107", "bull_r2": "82ceafaaa81ae54e", "bear_r1": "bf3d042a39be2fc4"}


def _legacy_messages():
    from argos.nodes.debate import build_turn_messages
    bull1 = build_turn_messages(_state(), "bull")
    bull2 = build_turn_messages(_state(debate_round=2, debate_transcript=[_arg("bull"), _arg("bear")]), "bull")
    bear1 = build_turn_messages(_state(bull_argument=_arg("bull"), debate_transcript=[_arg("bull")]), "bear")
    return {"bull_r1": _h(*bull1), "bull_r2": _h(*bull2), "bear_r1": _h(*bear1)}


def test_legacy_default_prompts_are_frozen():
    assert _legacy_messages() == GOLDEN


def test_legacy_matches_original_builders():
    from argos.nodes import debate as d
    st = _state(bull_argument=_arg("bull"), debate_transcript=[_arg("bull")])
    a, e = d._build_analyst_summary(st), d._build_evidence_summary(st)
    assert d.build_turn_messages(st, "bull") == (d._format_bull_prompt(st), d._build_user_message(st, a, e, "buy"))
    assert d.build_turn_messages(st, "bear") == (d._format_bear_prompt(st),
                                                 d._build_bear_user_message(st, a, e, st["bull_argument"]))


def test_bear_first_requires_symmetric(monkeypatch):
    from argos.nodes.debate import protocol
    monkeypatch.setenv("DEBATE_FIRST_SPEAKER", "bear")
    with pytest.raises(ValueError):
        protocol()
    monkeypatch.setenv("DEBATE_PROMPT_SET", "symmetric")
    assert protocol()["first_speaker"] == "bear"


# ── symmetric set: bull and bear differ only in side words ──────────────────

_SIDE = {"bull": {"Bull": "SIDE", "Bear": "OPP", "bull": "side", "bear": "opp",
                  "BUY": "ACTU", "buy": "act", "Buy": "Act", "buying": "acting", "sell": "oppact", "SELL": "OPPACTU"},
         "bear": {"Bear": "SIDE", "Bull": "OPP", "bear": "side", "bull": "opp",
                  "SELL": "ACTU", "sell": "act", "Sell": "Act", "selling": "acting", "buy": "oppact", "BUY": "OPPACTU"}}


def _canon(text: str, side: str) -> str:
    text = text.replace("bull_ringer_score", "RINGER_B").replace("bear_ringer_score", "RINGER_S")
    table = _SIDE[side]
    pat = r"\b(" + "|".join(sorted(table, key=len, reverse=True)) + r")\b"     # not "bullish"
    return re.sub(pat, lambda m: table[m.group(0)], text)


def test_symmetric_system_prompts_mirror(monkeypatch):
    from argos.nodes.debate import _format_symmetric_prompt
    st = _state()
    bull, bear = _format_symmetric_prompt(st, "bull"), _format_symmetric_prompt(st, "bear")
    assert bull != bear
    assert _canon(bull, "bull") == _canon(bear, "bear")
    for w in ("250", "never inflate", "Never inflate"):
        assert (w in bull) == (w in bear)


def test_symmetric_user_messages_mirror_across_turn_order(monkeypatch):
    from argos.nodes.debate import build_turn_messages
    monkeypatch.setenv("DEBATE_PROMPT_SET", "symmetric")
    # opener: bull-first vs bear-first
    monkeypatch.setenv("DEBATE_FIRST_SPEAKER", "bull")
    o_bull = build_turn_messages(_state(), "bull")
    r_bear = build_turn_messages(_state(bull_argument=_arg("bull"), debate_transcript=[_arg("bull")]), "bear")
    monkeypatch.setenv("DEBATE_FIRST_SPEAKER", "bear")
    o_bear = build_turn_messages(_state(), "bear")
    r_bull = build_turn_messages(_state(bear_argument=_arg("bear"), debate_transcript=[_arg("bear")]), "bull")
    assert "You speak first" in o_bull[1] and "You speak second" in r_bear[1]
    for (a, sa), (b, sb) in (((o_bull, "bull"), (o_bear, "bear")), ((r_bear, "bear"), (r_bull, "bull"))):
        assert _canon(a[0], sa) == _canon(b[0], sb)
        assert _canon(a[1], sa) == _canon(b[1], sb)


def test_hidden_confidence(monkeypatch):
    from argos.nodes.debate import build_turn_messages
    st = _state(bull_argument=_arg("bull", conf=0.62), debate_transcript=[_arg("bull", conf=0.62)])
    monkeypatch.setenv("DEBATE_PROMPT_SET", "symmetric")
    shown = build_turn_messages(st, "bear")[1]
    monkeypatch.setenv("DEBATE_SHOW_OPPONENT_CONFIDENCE", "0")
    hidden = build_turn_messages(st, "bear")[1]
    assert "Confidence: 0.62" in shown and "0.62" not in hidden
    assert hidden == shown.replace("Confidence: 0.62\n", "")       # the ONLY difference
    monkeypatch.setenv("DEBATE_PROMPT_SET", "legacy")
    legacy = build_turn_messages(st, "bear")[1]
    assert "'confidence': 0.62" not in legacy and "'strongest_evidence': 'bull evidence" in legacy


def test_entity_mask_on_prompts(monkeypatch):
    from argos.entity_mask import leaks
    from argos.nodes.debate import build_turn_messages
    monkeypatch.setenv("DEBATE_PROMPT_SET", "symmetric")
    monkeypatch.setenv("ENTITY_MASK", "1")
    s, u = build_turn_messages(_state(bull_argument=_arg("bull"), debate_transcript=[_arg("bull")]), "bear")
    text = s + "\n" + u
    assert leaks(text, "NVDA", "2024-03-15", NAMES) == []
    assert "Jensen Huang" not in text and "Huang" not in text
    assert "day t-3" in text and "day t-7" in text            # 2024-03-12 headline, 2024-03-08 bull text
    assert "Company X" in text and "[date]" in text           # "March 18"
    assert "878.40" in text                                   # prices are NOT masked (documented)


def test_mask_text_details():
    from argos.entity_mask import mask_text
    m = mask_text("NVDA's FY2024 and Q3 2023; Nvidia's chips; NVDAX; $2024; 2024-03-20", "NVDA", "2024-03-15", NAMES)
    assert m == "Company X's FY[year] and Q3 [year]; Company X's chips; NVDAX; $2024; day t+5"


# ── turn mechanics ──────────────────────────────────────────────────────────

class _FakeLLM:
    def __init__(self, side_of=None):
        self.side_of = side_of

    def with_structured_output(self, schema):
        self._schema = schema
        return self

    def invoke(self, messages):
        from argos.schemas import JudgeVerdict
        if self._schema is JudgeVerdict:
            return JudgeVerdict(winner="A", confidence=0.7, reasoning="r", key_factor="k")
        side = self.side_of
        return self._schema(position="buy" if side == "bull" else "sell", strongest_evidence="ev",
                            rebuttal_of_opposing_view="reb", confidence=0.55 if side == "bull" else 0.45,
                            reasoning="r", evidence_summary="")


@pytest.fixture
def fake_llms(monkeypatch):
    from argos.nodes import debate as d, judge as j
    monkeypatch.setattr(d, "get_llm", lambda agent: _FakeLLM(agent))
    monkeypatch.setattr(j, "get_llm", lambda agent: _FakeLLM(agent))


def test_second_speaker_advances_round(fake_llms, monkeypatch):
    from argos.nodes.debate import debate_turn
    monkeypatch.setenv("DEBATE_PROMPT_SET", "symmetric")
    monkeypatch.setenv("DEBATE_FIRST_SPEAKER", "bear")
    out1 = debate_turn(_state(), "bear")
    assert "debate_round" not in out1 and out1["bear_argument"]["position"] == "sell"
    st = _state(**{k: v for k, v in out1.items()})
    out2 = debate_turn(st, "bull")
    assert out2["debate_round"] == 2 and [t["side"] for t in out2["debate_transcript"]] == ["bear", "bull"]


def test_second_speaker_without_opener_is_skipped_and_advances(fake_llms):
    from argos.nodes.debate import debate_turn
    out = debate_turn(_state(), "bear")
    assert out["bear_argument"] is None and out["errors"] and out["debate_round"] == 2


# ── evidence card (BRAIN_V3_INVESTIGATION.md, change 4.4) ───────────────────

CARD = {"horizon": "1w", "panel": "panel.pkl:test", "sessions_to_earnings": 3,
        "rows": [{"id": "E1", "condition": "every week (base rate)", "where": "NVDA", "n": 800, "up": 0.56}],
        "text": "id | condition true today | where | times seen | rose\nE1 | every week (base rate) | NVDA | 800 | 56%"}
MOVE = {"p_up": 0.28, "p_dn": 0.40, "p_big": 0.43, "horizon": "1w", "gate_open": False}


def _snapshot():
    import numpy as np
    import pandas as pd
    from argos.indicators import compute_snapshot
    close = 100 + np.linspace(0, 40, 260)
    recs = [{"date": str(d.date()), "open": float(c) - 0.1, "high": float(c) + 0.5, "low": float(c) - 0.5,
             "close": float(c), "volume": 1e6} for d, c in zip(pd.bdate_range("2023-03-20", periods=260), close)]
    return compute_snapshot(recs, "NVDA", recs[-1]["date"]).model_dump()


def _card_state(monkeypatch, card=CARD, **kw):
    import argos.learn.base_rates as br
    monkeypatch.setenv("DEBATE_EVIDENCE", "card")
    monkeypatch.setattr(br, "card", lambda ticker, as_of, horizon="1w": card)
    tech = {"signal": "bullish", "confidence": 0.6, "key_factors": ["trend"], "reasoning": "up",
            "indicator_snapshot": _snapshot()}
    return _state(technicals_signal=tech, **kw)


def test_default_evidence_is_the_indicator_dump(monkeypatch):
    from argos.nodes.debate import build_turn_messages
    st = _card_state(monkeypatch)
    monkeypatch.delenv("DEBATE_EVIDENCE")
    _, user = build_turn_messages(st, "bull")
    assert "Signals fired" in user and "Composite bias" in user and "E1 |" not in user


def test_card_replaces_the_indicator_dump_with_the_measured_record(monkeypatch):
    from argos.nodes.debate import build_turn_messages
    _, user = build_turn_messages(_card_state(monkeypatch), "bull")
    assert CARD["text"] in user
    assert "Signals fired" not in user and "Composite bias" not in user and "weight=" not in user
    assert "State today" in user and "RSI(14)" in user and "Bollinger" in user      # the values stay, as a description
    assert "Analyst take: {'signal': 'bullish'" in user                              # the analyst's own read stays


def test_both_debaters_get_the_same_card(monkeypatch):
    from argos.nodes.debate import build_turn_messages
    st = _card_state(monkeypatch)
    _, bull = build_turn_messages(st, "bull")
    _, bear = build_turn_messages(dict(st, bull_argument=_arg("bull"), debate_transcript=[_arg("bull")]), "bear")
    assert CARD["text"] in bull and CARD["text"] in bear


def test_card_mode_keeps_the_dump_for_a_stock_the_panel_does_not_cover(monkeypatch):
    from argos.nodes.debate import build_turn_messages
    _, user = build_turn_messages(_card_state(monkeypatch, card=None), "bull")
    assert "Signals fired" in user and "E1 |" not in user


def test_card_carries_the_move_size_forecast_and_the_earnings_date(monkeypatch):
    from argos.nodes.debate import build_turn_messages
    _, user = build_turn_messages(_card_state(monkeypatch, move_size=MOVE), "bull")
    assert "M1 | " in user and "28%" in user and "40%" in user and "43%" in user
    assert "D1 | Next earnings report in 3 sessions" in user
    _, bare = build_turn_messages(_card_state(monkeypatch, card=dict(CARD, sessions_to_earnings=None)), "bull")
    assert "M1 | " not in bare and "D1 | " not in bare


def test_card_shows_kronos_against_the_stocks_normal_move(monkeypatch):
    from argos.nodes.debate import build_turn_messages
    closes = [{"close": 100.0 * (1.01 if i % 2 else 0.99)} for i in range(80)]
    st = _card_state(monkeypatch, kronos_forecast={"swing_horizon_pct": 1.5, "predicted_move_pct": 1.2},
                     ohlcv_window={"ohlcv": closes})
    _, user = build_turn_messages(st, "bull")
    assert "K1 | Kronos forecasts a 5-day move of +1.50%" in user and "normal 5-day move" in user
    assert "Mean forecast closes" not in user and "TIGHT" not in user and "STRONG" not in user
    assert "tiebreaker at most" in user


@pytest.mark.parametrize("as_of, shown, hidden", [
    ("2024-03-15", ["no measured record before this date"], ["936 forecasts", "286 forecasts"]),
    ("2026-07-13", ["936 forecasts", "-0.05"], ["286 forecasts", "338 forecasts"]),
    ("2026-12-14", ["936 forecasts", "286 forecasts", "+0.24", "338 forecasts"], ["no measured record"]),
])
def test_kronos_record_shows_only_windows_closed_before_the_decision(monkeypatch, as_of, shown, hidden):
    from argos.nodes.debate import build_turn_messages
    st = _card_state(monkeypatch, as_of_date=as_of, kronos_forecast={"swing_horizon_pct": -2.0})
    _, user = build_turn_messages(st, "bull")
    assert all(s in user for s in shown) and not any(h in user for h in hidden)


def test_debate_turn_journals_the_card_it_showed(fake_llms, monkeypatch):
    from argos.nodes.debate import debate_turn
    out = debate_turn(_card_state(monkeypatch), "bull")
    assert out["evidence_card"] == CARD and CARD["text"] in out["analyst_prompts"]["bull"]["user"]
    monkeypatch.delenv("DEBATE_EVIDENCE")
    assert "evidence_card" not in debate_turn(_state(), "bull")


# ── the debate's job (change 4.8): a cited reason to move the measured prior ──

# Computed 2026-12-11 before the override prompt set existed; the A3 pilot journals used these prompts.
SYM_GOLDEN = {"sym_bull_r1": "4ac042854d054f73", "sym_bear_r1": "bf9efd6d2adc6150", "sym_bull_r2": "6b0216ebfc1db229",
              "judge": "1842b3c8f1e895c4"}


class _Capture:
    def __init__(self, ids=None):
        self.ids = ids

    def with_structured_output(self, schema):
        self.schema = schema
        return self

    def invoke(self, messages):
        from argos.schemas import JudgeVerdict
        self.messages = messages
        if self.schema is JudgeVerdict:
            return JudgeVerdict(winner="A", confidence=0.6, reasoning="r", key_factor="k")
        extra = {"evidence_ids": self.ids} if self.ids is not None else {}
        return self.schema(position="buy", strongest_evidence="E4", rebuttal_of_opposing_view="r", confidence=0.4,
                           reasoning="r [E4]", evidence_summary="", **extra)


def test_symmetric_prompts_and_the_judge_are_frozen(monkeypatch):
    from argos.nodes import judge
    from argos.nodes.debate import build_turn_messages
    monkeypatch.setenv("DEBATE_PROMPT_SET", "symmetric")
    got = {"sym_bull_r1": _h(*build_turn_messages(_state(), "bull")),
           "sym_bear_r1": _h(*build_turn_messages(_state(bull_argument=_arg("bull"), debate_transcript=[_arg("bull")]), "bear")),
           "sym_bull_r2": _h(*build_turn_messages(_state(debate_round=2, debate_transcript=[_arg("bull"), _arg("bear")]), "bull"))}
    cap = _Capture()
    monkeypatch.setattr(judge, "get_llm", lambda a: cap)
    judge.judge_node(_state(bull_argument=_arg("bull"), bear_argument=_arg("bear")))
    got["judge"] = _h(cap.messages[0][1], cap.messages[1][1])
    assert got == SYM_GOLDEN


OROWS = [
    {"id": "E1", "condition": "every week (base rate)", "where": "NVDA", "n": 800, "up": 0.56, "mean": 0.6},
    {"id": "E2", "condition": "every week (base rate)", "where": "all stocks", "n": 9000, "up": 0.55, "mean": 0.4},
    {"id": "E3", "condition": "Down 10%+ in the last week", "where": "NVDA", "n": 64, "up": 0.47, "mean": -0.5},
    {"id": "E4", "condition": "Down 10%+ in the last week", "where": "all stocks", "n": 4706, "up": 0.60, "mean": 1.6},
    {"id": "E5", "condition": "Rare", "where": "NVDA", "n": 3, "up": None, "mean": None},
]
OCARD = dict(CARD, rows=OROWS, text="\n".join(f"{r['id']} | {r['condition']} | {r['where']} | {r['n']}" for r in OROWS))


def test_cited_lines_are_scored_against_the_base_rate_of_the_same_place():
    from argos.learn.base_rates import cited_support
    s = cited_support(["E3", "[E4]", "N1", "X9", "E5"], "bull", OCARD, MOVE, OCARD["text"] + "\n[N1] a headline")
    assert s["valid"] == ["E3", "E4", "N1", "E5"] and s["unknown"] == ["X9"]
    assert {d["id"]: d["lean_pts"] for d in s["scored"]} == {"E3": -9.0, "E4": 5.0}
    assert s["mean_lean_pts"] == -2.0 and s["unsupported"] is False
    assert cited_support(["E3"], "bear", OCARD, MOVE, OCARD["text"])["scored"][0]["lean_pts"] == 9.0
    m1 = cited_support(["M1"], "bull", OCARD, MOVE, "M1 | move-size")
    assert m1["scored"] == [{"id": "M1", "lean_pts": -12.0, "n": None}]
    none = cited_support([], "bull", OCARD, MOVE, OCARD["text"])
    assert none["unsupported"] is True and none["mean_lean_pts"] is None


def test_override_job_asks_for_a_cited_reason_to_move_the_measured_prior(monkeypatch):
    from argos.nodes.debate import build_turn_messages
    st = _card_state(monkeypatch)
    monkeypatch.setenv("DEBATE_PROMPT_SET", "override")
    sys_b, usr_b = build_turn_messages(st, "bull")
    sys_s, usr_s = build_turn_messages(dict(st, bull_argument=_arg("bull"), debate_transcript=[_arg("bull")]), "bear")
    assert "not to say which way" in sys_b and "evidence_ids" in sys_b and "base-rate line" in sys_b
    assert "cited reason" in usr_b and "toward buying NVDA" in usr_b and "toward selling NVDA" in usr_s
    assert "build the strongest case" not in usr_b and CARD["text"] in usr_b and CARD["text"] in usr_s
    assert usr_b.endswith("an empty evidence_ids.") and "\nIs there a cited reason" in usr_b
    assert "name any that do not lean. Then answer: is there a cited reason" in usr_s


def test_override_turn_uses_the_cited_schema_and_journals_its_support(monkeypatch):
    from argos.nodes import debate as d
    from argos.schemas import CitedDebateArgument, DebateArgument
    llm = _Capture(["E4", "X9"])
    monkeypatch.setattr(d, "get_llm", lambda agent: llm)
    st = _card_state(monkeypatch, card=OCARD)
    monkeypatch.setenv("DEBATE_PROMPT_SET", "override")
    out = d.debate_turn(st, "bull")
    sup = out["bull_argument"]["support"]
    assert llm.schema is CitedDebateArgument
    assert sup["valid"] == ["E4"] and sup["unknown"] == ["X9"] and sup["mean_lean_pts"] == 5.0
    assert out["debate_transcript"][-1]["evidence_ids"] == ["E4", "X9"] and out["debate_transcript"][-1]["support"] == sup
    monkeypatch.setenv("DEBATE_PROMPT_SET", "symmetric")
    plain = d.debate_turn(st, "bull")
    assert llm.schema is DebateArgument and "support" not in plain["bull_argument"]


def test_judge_under_override_sees_how_each_arguments_cited_lines_lean(monkeypatch):
    from argos.nodes import judge
    cap = _Capture()
    monkeypatch.setattr(judge, "get_llm", lambda a: cap)
    monkeypatch.setenv("DEBATE_PROMPT_SET", "override")
    bull = dict(_arg("bull"), evidence_ids=["E4"], support={"valid": ["E4"], "unknown": [], "mean_lean_pts": 5.0,
                                                          "scored": [{"id": "E4", "lean_pts": 5.0, "n": 4706}], "unsupported": False})
    bear = dict(_arg("bear"), evidence_ids=[], support={"valid": [], "unknown": [], "scored": [], "mean_lean_pts": None,
                                                       "unsupported": True})
    judge.judge_node(_state(bull_argument=bull, bear_argument=bear))
    sysm, user = cap.messages[0][1], cap.messages[1][1]
    assert "E4: +5.0 points toward this argument's position (n = 4,706)" in user
    assert "No valid cited line: every claim in this argument is unsupported." in user
    assert "lean" in sysm and "base rate" in sysm


# ── replay harness ──────────────────────────────────────────────────────────

def _load_replay():
    if "replay_debate" in sys.modules:
        return sys.modules["replay_debate"]
    spec = importlib.util.spec_from_file_location("replay_debate", REPO / "scripts" / "replay_debate.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["replay_debate"] = mod
    spec.loader.exec_module(mod)
    return mod


def _journal(tmp_path, n=6):
    for t in ("NVDA", "TSLA", "ORCL", "KO"):
        (tmp_path / t).mkdir(parents=True)
        for i in range(n):
            st = _state()
            r = {"ticker": t, "date": f"2024-0{1 + i % 9}-1{i % 9}",
                 "analyst_signals": {"fundamentals": st["fundamentals_signal"], "sentiment": st["sentiment_signal"],
                                     "technicals": st["technicals_signal"]},
                 "kronos_forecast": st["kronos_forecast"], "debate": {"bull": _arg("bull"), "bear": _arg("bear")},
                 "judge_verdict": {"winner": "B", "winner_side": "bear", "confidence": 0.8}}
            (tmp_path / t / f"{t}_{r['date']}.jsonl").write_text(json.dumps(r) + "\n", encoding="utf-8")
    return tmp_path


def test_selection_is_nested_and_paired(tmp_path):
    rd = _load_replay()
    root = _journal(tmp_path)
    small = {(r["ticker"], r["date"]) for r in rd.select("x", 2, root=root)}
    big = {(r["ticker"], r["date"]) for r in rd.select("x", 4, root=root)}
    assert len(small) == 8 and len(big) == 16 and small <= big
    assert small == {(r["ticker"], r["date"]) for r in rd.select("x", 2, root=root)}   # deterministic


@pytest.mark.parametrize("arm,calls", [("A0", 4), ("A1", 2), ("A4", 2)])
def test_replay_one_records_every_prompt(fake_llms, tmp_path, monkeypatch, arm, calls):
    rd = _load_replay()
    for k in PROTO_ENV:
        monkeypatch.setenv(k, os.environ.get(k, ""))      # let monkeypatch restore what _apply_env sets
    for k in rd.FORCED_ENV:
        monkeypatch.setenv(k, os.environ.get(k, ""))
    r = rd.select("x", 1, root=_journal(tmp_path))[0]
    rec = rd.replay_one(r, arm)
    assert not rec.get("error")
    assert len(rec["calls"]) == calls and all(c["system"] and c["user"] for c in rec["calls"])
    order = [c["side"] for c in rec["calls"]]
    assert order[0] == ("bear" if arm == "A1" else "bull")
    assert rec["judge"]["verdict"]["winner"] == "A" and rec["judge"]["mapping"]
    assert rec["protocol"]["prompt_set"] == ("legacy" if arm == "A0" else "symmetric")
    if arm == "A4":
        from argos.entity_mask import leaks
        for c in rec["calls"]:
            assert leaks(c["system"] + c["user"], r["ticker"], r["date"], NAMES) == []
        assert r["ticker"] not in rec["judge"]["user"]
    assert os.environ["EXPERIMENT_PIN_MODELS"] == "1" and os.environ["LLM_CACHE_ENABLED"] == "0"


def test_card_arm_differs_from_its_hub_only_in_the_evidence(fake_llms, tmp_path, monkeypatch):
    rd = _load_replay()
    for k in PROTO_ENV + tuple(rd.FORCED_ENV):
        monkeypatch.setenv(k, os.environ.get(k, ""))
    import argos.learn.base_rates as br
    import argos.learn.move_size as ms
    monkeypatch.setattr(br, "card", lambda ticker, as_of, horizon="1w": CARD)
    monkeypatch.setattr(ms, "forecast", lambda ticker, as_of, horizon="1w", table=None: MOVE)
    hub, arm = rd.ARMS["A3"]["env"], rd.ARMS["C3"]["env"]
    assert {k for k in arm if arm[k] != hub.get(k)} == {"DEBATE_EVIDENCE"}
    assert rd.ARMS["C0"]["env"] == hub          # same-model repeat of the hub: the A3 pilot was answered by another model
    r = rd.select("x", 1, root=_journal(tmp_path))[0]
    rec = rd.replay_one(r, "C3")
    assert not rec.get("error") and len(rec["calls"]) == 2
    assert all(CARD["text"] in c["user"] and "M1 | " in c["user"] for c in rec["calls"])
    assert rec["evidence_card"] == CARD and rec["move_size"] == MOVE
    again = rd.replay_one(r, "A3")                         # the card must not leak into the next arm run in the same process
    assert all("E1 |" not in c["user"] for c in again["calls"]) and again["evidence_card"] is None


def test_override_arm_differs_from_the_card_arm_only_in_the_job():
    rd = _load_replay()
    c3, c7 = rd.ARMS["C3"]["env"], rd.ARMS["C7"]["env"]
    assert {k for k in c7 if c7[k] != c3.get(k)} == {"DEBATE_PROMPT_SET"} and c7["DEBATE_PROMPT_SET"] == "override"


def test_report_states_how_often_turns_cite_a_line_that_leans(tmp_path, monkeypatch):
    rd = _load_replay()
    monkeypatch.setattr(rd, "LOG_DIR", tmp_path)
    monkeypatch.setattr(rd, "REPORT_DIR", tmp_path)
    sup = lambda lean, valid: {"valid": valid, "unsupported": not valid, "mean_lean_pts": lean,     # noqa: E731
                               "scored": [{"id": "E4", "lean_pts": lean, "n": 10}] if lean is not None else []}
    turns = [dict(_arg("bull"), support=sup(5.0, ["E4"])), dict(_arg("bear"), support=sup(None, []))]
    rec = {"arm": "C7", "ticker": "NVDA", "date": "2024-03-15", "rounds": 1, "debate_transcript": turns,
           "judge": {"verdict": {"winner": "A", "winner_side": "bull"}}, "calls": [], "tokens": {}}
    (tmp_path / "C7.jsonl").write_text(json.dumps(rec) + "\n", encoding="utf-8")
    md = rd.report("C7")
    assert "| turns with no valid cited line | 1/2 |" in md
    assert "| mean lean of the cited lines toward the side, points | +5.0 (1 turns) |" in md


# ── Leans on the desk's bands (CARD_LEAN=band; BRAIN_V3_INVESTIGATION.md 4.0b, fixes 1 and 2) ──

def test_band_lean_changes_the_override_rule_and_marks_m1_as_the_starting_point(monkeypatch):
    from argos.nodes.debate import build_turn_messages
    st = _card_state(monkeypatch, move_size=MOVE)
    monkeypatch.setenv("DEBATE_PROMPT_SET", "override")
    sys_r, usr_r = build_turn_messages(st, "bull")
    assert 'If "rose" and "mean move" are within a few points of the base rate, the line does not lean' in sys_r
    assert "the starting point" not in usr_r
    monkeypatch.setenv("CARD_LEAN", "band")
    sys_b, usr_b = build_turn_messages(st, "bull")
    assert 'Only a line marked "counts" is a reason' in sys_b and '"rose" and "mean move"' not in sys_b
    assert "M1 | " in usr_b and "the starting point: citing it is not a reason to move it" in usr_b


def test_judge_under_band_leans_is_told_to_rule_only_on_lines_that_count(monkeypatch):
    from argos.nodes import judge
    cap = _Capture()
    monkeypatch.setattr(judge, "get_llm", lambda a: cap)
    monkeypatch.setenv("DEBATE_PROMPT_SET", "override")
    monkeypatch.setenv("CARD_LEAN", "band")

    def line(i, lean, verdict):
        return {"id": i, "lean_pts": lean, "margin_pts": 4.8, "n": 60, "verdict": verdict}
    bull = dict(_arg("bull"), evidence_ids=["E3", "E4"], support={
        "lean": "band", "valid": ["E3", "E4"], "unknown": [], "unsupported": False, "mean_lean_pts": -11.5,
        "scored": [line("E3", -25.0, "counts"), line("E4", 2.0, "too small")], "counting": []})
    bear = dict(_arg("bear"), evidence_ids=["E3"], support={
        "lean": "band", "valid": ["E3"], "unknown": [], "unsupported": False, "mean_lean_pts": 25.0,
        "scored": [line("E3", 25.0, "counts")], "counting": ["E3"]})
    judge.judge_node(_state(bull_argument=bull, bear_argument=bear))
    sysm, user = cap.messages[0][1], cap.messages[1][1]
    assert "- E3: -25.0 points (margin ±4.8, 60 cases): counts against this argument's position" in user
    assert "- E3: +25.0 points (margin ±4.8, 60 cases): counts for this argument's position" in user
    assert "- E4: +2.0 points (margin ±4.8, 60 cases): too small" in user
    assert "Lines that count for this argument's position: none" in user
    assert "Lines that count for this argument's position: E3" in user
    assert "at least 5 points" in sysm and "'tie'" in sysm and "within a few points" not in sysm


def test_new_arms_isolate_the_speaking_order_and_the_lean_fix(tmp_path):
    rd = _load_replay()
    c0, c7, c7b, d0, d8 = (rd.ARMS[a] for a in ("C0", "C7", "C7B", "D0", "D8"))

    def diff(a, b):
        return {k for k in a["env"] if a["env"][k] != b["env"].get(k)}
    assert diff(c7b, c7) == {"DEBATE_FIRST_SPEAKER"} and c7b["env"]["DEBATE_FIRST_SPEAKER"] == "bear"
    assert c7b.get("skip", 0) == 0                     # the same 8 debates as C7
    assert d0["env"] == c0["env"] and diff(d8, c7) == {"CARD_LEAN"} and d8["env"]["CARD_LEAN"] == "band"
    assert rd._BASE["CARD_LEAN"] == "rose" and d0["skip"] == d8["skip"] == 2
    root = _journal(tmp_path)

    def keys(rs):
        return {(r["ticker"], r["date"]) for r in rs}
    new = keys(rd.select("x", 2, root=root, skip=2))
    assert len(new) == 8 and not new & keys(rd.select("x", 2, root=root)) and new <= keys(rd.select("x", 4, root=root))
