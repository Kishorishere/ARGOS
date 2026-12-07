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
PROTO_ENV = ("DEBATE_PROMPT_SET", "DEBATE_FIRST_SPEAKER", "DEBATE_SHOW_OPPONENT_CONFIDENCE", "ENTITY_MASK")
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
