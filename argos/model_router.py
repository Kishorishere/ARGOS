"""
Model Router — per-agent LLM provider dispatch.

Design goal: keep each agent's quota bucket independent by spreading calls
across multiple Gemini API keys (one Google Cloud project per key = one
free-tier quota pool). Primary tier is Gemini. Fallbacks: Groq (free-tier
LPU) and OpenRouter (:free models) so the graph never silently drops an
agent — the FallbackLLM shim walks the cascade on 429/503/quota/timeout.

Bull ↔ Bear MUST share the same primary model (symmetry invariant) so any
confidence gap between them is evidence-driven, not model-driven.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from typing import Literal, Optional

logger = logging.getLogger(__name__)


Provider = Literal[
    "gemini",       # google-genai — primary (6 keys = 6 quota pools)
    "groq",         # Groq LPU (sub-1s Llama 3.3 70B) — fallback
    "openrouter",   # OpenRouter :free suffix models — fallback
    "cerebras",     # Cerebras wafer-scale
    "sambanova",    # SambaNova
    "nvidia",       # NVIDIA NIM
    "ollama",       # Local via Ollama
    "openai",       # OpenAI API direct (LLM_ROUTE=openai)
]


# Agents with live-web grounding. EMPTY by design: binding google_search
# and then calling .with_structured_output() silently drops the tool (the
# structured-output wrapper rebuilds the call kwargs without `tools`), so
# "grounded" agents were really answering from training memory. Analysts
# now get dated, citable data injected instead — Finnhub headlines
# (sentiment) and SEC EDGAR XBRL facts (fundamentals) — which is cheaper,
# reproducible, and look-ahead-safe in backtests.
GROUNDED_AGENTS: set[str] = set()


@dataclass(frozen=True)
class ModelConfig:
    provider: Provider
    api_key_env: str
    model_name: str
    base_url: Optional[str] = None
    grounded: bool = False
    # Ordered list of fallback ModelConfigs to try on 429/503/quota
    fallbacks: tuple = field(default_factory=tuple)


# ── Named model shortcuts ───────────────────────────────────────────────────
# Gemini 3 pinned model IDs. Gemini 2.x is being deprecated/retired and the
# `-latest` aliases on 2.x route everyone to the same hot backend (503s on
# every key together). Pinning to Gemini 3 gives us a current, less-contended
# pool. Flash-lite kept as the per-agent in-chain fallback so a hot primary
# doesn't take out the whole run.
GEMINI_FLASH = "gemini-3.5-flash"
GEMINI_FLASH_LITE = "gemini-3.5-flash-lite"
# NOTE: gemini-3.1-pro-preview is 429 RESOURCE_EXHAUSTED on free-tier (preview
# tier has no free quota). Point PRO at the flash GA model until a billed key
# is wired up — same provider, free, sub-5s latency.
GEMINI_PRO = "gemini-3.5-flash"

# Groq (fallback tier)
GROQ_GPT_OSS_120B = "openai/gpt-oss-120b"
GROQ_GPT_OSS_20B = "openai/gpt-oss-20b"

# OpenRouter (fallback tier)
OPENROUTER_NEMOTRON_ULTRA = "nvidia/nemotron-3-ultra-550b-a55b:free"
OPENROUTER_QWEN = "qwen/qwen3.8-27b:free"

# SambaNova / Cerebras kept for completeness — not in default fallback chain
SAMBANOVA_DEEPSEEK_V32 = "DeepSeek-V3.2"
CEREBRAS_GPT_OSS_120B = "gpt-oss-120b"


# Provider base URLs for OpenAI-compatible providers.
PROVIDER_BASE_URL = {
    "openrouter": "https://openrouter.ai/api/v1",
    "cerebras":   "https://api.cerebras.ai/v1",
    "sambanova":  "https://api.sambanova.ai/v1",
    "nvidia":     "https://integrate.api.nvidia.com/v1",
    "ollama":     "http://localhost:11434/v1",
}


# ── Gemini key pool ─────────────────────────────────────────────────────────
# Six independent Google Cloud projects = six free-tier quota buckets. The
# per-agent routing table below pins each agent to a primary key and lists
# the rest as fallbacks, so one agent's quota exhaustion doesn't take out
# the whole graph.
GEMINI_KEY_A    = "GEMINI_PROJECT_A_API_KEY"  # a.k.a. trader-1
GEMINI_KEY_B    = "GEMINI_PROJECT_B_API_KEY"  # a.k.a. trader-2
GEMINI_KEY_C    = "GEMINI_PROJECT_C_API_KEY"
GEMINI_KEY_OCR1 = "GEMINI_OCR_1_API_KEY"
GEMINI_KEY_OCR2 = "GEMINI_OCR_2_API_KEY"
GEMINI_KEY_OCR3 = "GEMINI_OCR_3_API_KEY"

ALL_GEMINI_KEYS = (
    GEMINI_KEY_A, GEMINI_KEY_B, GEMINI_KEY_C,
    GEMINI_KEY_OCR1, GEMINI_KEY_OCR2, GEMINI_KEY_OCR3,
)


# ── Convenience constructors ────────────────────────────────────────────────

def _gemini_cfg(key_env: str, model: str = GEMINI_FLASH,
                grounded: bool = False) -> ModelConfig:
    return ModelConfig(provider="gemini", api_key_env=key_env,
                       model_name=model, grounded=grounded)


def _gemini_chain(primary_key: str, model: str = GEMINI_FLASH,
                  grounded: bool = False) -> tuple:
    """Build a Gemini fallback chain that starts at `primary_key` and then
    walks every OTHER key in ALL_GEMINI_KEYS in a stable rotated order, then
    retries each key again with flash-lite (different model backend → avoids
    a 503-storm on the primary model taking out the whole run).
    """
    rotated = [k for k in ALL_GEMINI_KEYS if k != primary_key]
    primary_tier = tuple(_gemini_cfg(k, model=model, grounded=grounded) for k in rotated)
    lite_tier = tuple(_gemini_cfg(k, model=GEMINI_FLASH_LITE, grounded=grounded)
                      for k in [primary_key] + rotated)
    return primary_tier + lite_tier


def _groq_cfg(model: str = GROQ_GPT_OSS_120B) -> ModelConfig:
    return ModelConfig(provider="groq", api_key_env="GROQ_API_KEY", model_name=model)


def _openrouter_cfg(model: str = OPENROUTER_QWEN) -> ModelConfig:
    return ModelConfig(provider="openrouter", api_key_env="OPENROUTER_API_KEY",
                       model_name=model, base_url=PROVIDER_BASE_URL["openrouter"])


_GROQ_FALLBACK = _groq_cfg()
_OPENROUTER_FALLBACK = _openrouter_cfg(OPENROUTER_NEMOTRON_ULTRA)


def _build(primary_key: str, model: str, grounded: bool = False,
           tail: tuple = ()) -> ModelConfig:
    """Primary Gemini config + rotated Gemini key chain + tail (Groq/OR)."""
    primary = _gemini_cfg(primary_key, model=model, grounded=grounded)
    chain = _gemini_chain(primary_key, model=model, grounded=grounded) + tail
    return ModelConfig(
        provider="gemini", api_key_env=primary_key,
        model_name=model, grounded=grounded, fallbacks=chain,
    )


# ── Per-agent routing table ─────────────────────────────────────────────────
# Each agent is pinned to a distinct primary key so a single run spreads load
# across all six Gemini quota pools. On 429/quota the FallbackLLM walks the
# rotated key chain, then Groq + OpenRouter as deep fallbacks.
#
# Debate symmetry invariant: Bull and Bear MUST share the same primary model
# (asymmetry re-introduces the model-prior confidence gap we hit on NEPSE).
AGENT_MODEL_MAP: dict[str, ModelConfig] = {
    # Analysts over injected data (no web grounding — see GROUNDED_AGENTS)
    "fundamentals": _build(GEMINI_KEY_OCR1, GEMINI_FLASH,
                           tail=(_GROQ_FALLBACK, _OPENROUTER_FALLBACK)),
    "sentiment":    _build(GEMINI_KEY_OCR2, GEMINI_FLASH,
                           tail=(_GROQ_FALLBACK, _OPENROUTER_FALLBACK)),

    # Part N experiment (scripts/event_forecast.py): reads the week's headlines and adjusts the
    # move-size forecast. Same model and chain as the sentiment analyst, which also reads news.
    "event_reader": _build(GEMINI_KEY_OCR2, GEMINI_FLASH,
                           tail=(_GROQ_FALLBACK, _OPENROUTER_FALLBACK)),

    # Fast/cheap flash agents
    "technicals":   _build(GEMINI_KEY_OCR3, GEMINI_FLASH,
                           tail=(_GROQ_FALLBACK, _OPENROUTER_FALLBACK)),
    "exit_manager": _build(GEMINI_KEY_C, GEMINI_FLASH,
                           tail=(_GROQ_FALLBACK, _OPENROUTER_FALLBACK)),

    # Pre-debate edge gate — explicitly cheapest tier. One structured call
    # per decision deciding whether the expensive bull/bear/judge/risk/PM
    # stack is worth running today. Flash-lite primary keeps the gate's own
    # cost under ~2k tokens/call, so even on every-day runs the gate pays
    # for itself in a single skipped debate.
    "edge_gate":    _build(GEMINI_KEY_C, GEMINI_FLASH_LITE,
                           tail=(_GROQ_FALLBACK, _OPENROUTER_FALLBACK)),

    # Optional daily-brief summarizer (BRIEF_LLM_SUMMARY=1) — cheapest tier.
    "brief":        _build(GEMINI_KEY_C, GEMINI_FLASH_LITE,
                           tail=(_GROQ_FALLBACK, _OPENROUTER_FALLBACK)),

    # Optional "why is it moving" narrative (argos.explain.narrate) — one
    # call over a compact JSON, cheapest tier, output-capped.
    "explain":      _build(GEMINI_KEY_C, GEMINI_FLASH_LITE,
                           tail=(_GROQ_FALLBACK, _OPENROUTER_FALLBACK)),

    # Debate — SYMMETRIC. Same primary model + same chain.
    "bull": _build(GEMINI_KEY_A, GEMINI_FLASH,
                   tail=(_GROQ_FALLBACK, _OPENROUTER_FALLBACK)),
    "bear": _build(GEMINI_KEY_A, GEMINI_FLASH,
                   tail=(_GROQ_FALLBACK, _OPENROUTER_FALLBACK)),

    # Judge — different key family from debaters so bias is independent
    "judge": _build(GEMINI_KEY_C, GEMINI_FLASH,
                    tail=(_OPENROUTER_FALLBACK, _GROQ_FALLBACK)),

    # Heavy reasoners — pro tier on the two trader keys
    "risk_manager":      _build(GEMINI_KEY_B, GEMINI_PRO,
                                tail=(_OPENROUTER_FALLBACK, _GROQ_FALLBACK)),
    "portfolio_manager": _build(GEMINI_KEY_B, GEMINI_PRO,
                                tail=(_OPENROUTER_FALLBACK, _GROQ_FALLBACK)),
}


# ── Symmetry invariant (fail fast at import if it drifts) ───────────────────
assert (
    AGENT_MODEL_MAP["bull"].model_name == AGENT_MODEL_MAP["bear"].model_name
    and AGENT_MODEL_MAP["bull"].provider == AGENT_MODEL_MAP["bear"].provider
    and AGENT_MODEL_MAP["bull"].api_key_env == AGENT_MODEL_MAP["bear"].api_key_env
), "Bull and Bear must share the same primary model + key — see debate symmetry."


def models_pinned() -> bool:
    """EXPERIMENT_PIN_MODELS=1: every agent's fallback chain keeps only
    same-provider, same-model entries (key rotation), so an experiment arm is
    never silently answered by a mix of models. A call that exhausts the
    pinned chain fails loudly instead of drifting to flash-lite / Groq."""
    return os.environ.get("EXPERIMENT_PIN_MODELS", "0").strip().lower() in ("1", "true", "yes", "on")


def pinned_config(cfg: ModelConfig) -> ModelConfig:
    import dataclasses
    return dataclasses.replace(cfg, fallbacks=tuple(
        f for f in cfg.fallbacks if f.model_name == cfg.model_name and f.provider == cfg.provider))


# ── Single-provider route (LLM_ROUTE=openai) ───────────────────────────────
# Every agent is answered by ONE pinned OpenAI model with NO fallback chain:
# an experiment arm can never be silently answered by a mix of models, and a
# failed call fails loudly (journalled) instead of drifting to another provider.
# Symmetry holds trivially (bull, bear, judge, PM all share the model).
#   LLM_ROUTE=openai   OPENAI_MODEL=gpt-6-luna (default)
def llm_route() -> str:
    return os.environ.get("LLM_ROUTE", "gemini").strip().lower()


def openai_model() -> str:
    return os.environ.get("OPENAI_MODEL", "gpt-6-luna").strip()


def get_model_config(agent_name: str) -> ModelConfig:
    if llm_route() == "groq":                    # LLM_ROUTE=groq GROQ_MODEL=<model>: one pinned Groq model, no fallback
        AGENT_MODEL_MAP[agent_name]
        return ModelConfig(provider="groq", api_key_env="GROQ_API_KEY",
                           model_name=os.environ.get("GROQ_MODEL", GROQ_GPT_OSS_20B).strip(), fallbacks=())
    if llm_route() == "openai":
        AGENT_MODEL_MAP[agent_name]  # unknown agent names still raise KeyError
        return ModelConfig(provider="openai", api_key_env="OPENAI_API_KEY",
                           model_name=openai_model(), base_url=None, fallbacks=())
    cfg = _gemini_override(AGENT_MODEL_MAP[agent_name])
    return pinned_config(cfg) if models_pinned() else cfg


def _gemini_override(cfg: ModelConfig) -> ModelConfig:
    """GEMINI_MODEL_OVERRIDE=<model>: every agent on that one Gemini model, rotating over each Gemini key once
    (unset: the per-agent map is unchanged)."""
    import dataclasses
    m = os.environ.get("GEMINI_MODEL_OVERRIDE", "").strip()
    if not m or cfg.provider != "gemini":
        return cfg
    seen, fb = {cfg.api_key_env}, []
    for f in cfg.fallbacks:
        if f.provider == "gemini" and f.api_key_env not in seen:
            seen.add(f.api_key_env)
            fb.append(dataclasses.replace(f, model_name=m, fallbacks=()))
    return dataclasses.replace(cfg, model_name=m, fallbacks=tuple(fb))


def generation_signature(agent_name: Optional[str]) -> str:
    """The generation settings that change an answer without changing the
    prompt — part of the LLM cache key so a different temperature, thinking
    level or output cap never returns a stale answer."""
    if llm_route() == "openai":
        return (f"t=default|reasoning={openai_reasoning_effort()}"
                f"|max_out={os.environ.get('OPENAI_MAX_OUT', '') or 'none'}")
    return f"t={TEMPERATURE}|think={os.environ.get('GEMINI_THINKING', 'low').strip().lower()}"            f"|max_out={max_output_tokens(agent_name)}"


# ── Output caps + thinking control (token management) ───────────────────────
# Output tokens were ~29% of every decision and are priced several times
# higher than input. Two levers:
#   * max_output_tokens per agent — a structured verdict is a few hundred
#     tokens; the caps leave ~2-3x headroom so valid JSON is never truncated.
#     Override one agent with MAX_OUT_<AGENT>=N (e.g. MAX_OUT_BULL=2048);
#     MAX_OUT_DISABLE=1 removes all caps.
#   * GEMINI_THINKING (default "low") — Gemini 3 models think before answering
#     and bill those thoughts as output. "low" keeps some reasoning; "off"
#     (or "default") sends no thinking parameter at all. If a model rejects
#     the parameter, the call is retried once on the same model without it
#     (logged, and remembered for the process) instead of silently falling
#     through to a different provider.
MAX_OUTPUT_TOKENS: dict[str, int] = {
    "edge_gate": 768,
    "fundamentals": 1024,
    "sentiment": 1024,
    "event_reader": 1024,
    "technicals": 1024,
    "exit_manager": 1024,
    "bull": 1536,
    "bear": 1536,
    "judge": 1024,
    "risk_manager": 1024,
    "portfolio_manager": 1536,
    "brief": 768,
    "explain": 768,
}
_THINKING_REJECTED: set[str] = set()


def max_output_tokens(agent_name: Optional[str]) -> Optional[int]:
    if not agent_name or os.environ.get("MAX_OUT_DISABLE", "").strip() in ("1", "true", "yes"):
        return None
    env = os.environ.get(f"MAX_OUT_{agent_name.upper()}")
    if env:
        try:
            v = int(env)
            return v if v > 0 else None
        except ValueError:
            pass
    return MAX_OUTPUT_TOKENS.get(agent_name)


def thinking_level(model_name: str) -> Optional[str]:
    lvl = os.environ.get("GEMINI_THINKING", "low").strip().lower()
    if lvl in ("", "off", "default", "none") or model_name in _THINKING_REJECTED:
        return None
    return lvl


def token_config() -> dict:
    """Journalled with every decision (reproducibility, CLAUDE.md)."""
    return {
        "technicals_mode": os.environ.get("TECHNICALS_MODE", "rules"),
        "risk_mode": os.environ.get("RISK_MODE", "rules"),
        "gemini_thinking": os.environ.get("GEMINI_THINKING", "low"),
        "max_output_tokens": {a: max_output_tokens(a) for a in MAX_OUTPUT_TOKENS},
        "agent_memo": os.environ.get("AGENT_MEMO", "1"),
        "sentiment_relevant_only": os.environ.get("SENTIMENT_RELEVANT_ONLY", "1"),
        "debate_compact_evidence": os.environ.get("DEBATE_COMPACT_EVIDENCE", "1"),
        "temperature": TEMPERATURE,
        "experiment_pin_models": models_pinned(),
        "llm_route": llm_route(),
        "openai_model": openai_model() if llm_route() == "openai" else None,
        "openai_reasoning_effort": openai_reasoning_effort() if llm_route() == "openai" else None,
        "version": TOKEN_CONFIG_VERSION,
    }


# One sampling temperature for every provider (journalled; in the cache key).
TEMPERATURE = 0.3

# Bump when a change alters per-decision token use, so cost estimates only
# average runs made under the current configuration.
TOKEN_CONFIG_VERSION = 2


# ── LLM instantiation ───────────────────────────────────────────────────────


def _gemini_kwargs(cfg: ModelConfig, agent_name: Optional[str] = None,
                   thinking: bool = True) -> dict:
    kw: dict = {}
    cap = max_output_tokens(agent_name)
    if cap:
        kw["max_output_tokens"] = cap
    lvl = thinking_level(cfg.model_name) if thinking else None
    if lvl:
        kw["thinking_level"] = lvl
    return kw


def _make_gemini(cfg: ModelConfig, agent_name: Optional[str] = None, thinking: bool = True):
    from langchain_google_genai import ChatGoogleGenerativeAI
    api_key = os.environ.get(cfg.api_key_env)
    if not api_key:
        raise EnvironmentError(f"Missing {cfg.api_key_env}")
    max_retries = int(os.environ.get("GEMINI_MAX_RETRIES", "1"))
    timeout = int(os.environ.get("GEMINI_TIMEOUT_S", "20"))
    llm = ChatGoogleGenerativeAI(
        model=cfg.model_name, google_api_key=api_key,
        temperature=TEMPERATURE, max_retries=max_retries, timeout=timeout,
        **_gemini_kwargs(cfg, agent_name, thinking),
    )
    if cfg.grounded:
        try:
            from google.genai.types import Tool, GoogleSearch
            llm = llm.bind(tools=[Tool(google_search=GoogleSearch())])
        except Exception as e:  # noqa: BLE001
            logger.warning("Gemini grounded search bind failed for %s: %s "
                           "(proceeding without)", cfg.model_name, e)
    return llm


def _make_groq(cfg: ModelConfig, agent_name: Optional[str] = None):
    from langchain_groq import ChatGroq
    api_key = os.environ.get(cfg.api_key_env)
    if not api_key:
        raise EnvironmentError(f"Missing {cfg.api_key_env}")
    cap = max_output_tokens(agent_name)
    return ChatGroq(
        model=cfg.model_name, api_key=api_key,
        temperature=TEMPERATURE, max_retries=3, timeout=45,
        model_kwargs={"tool_choice": "none"},
        **({"max_tokens": cap} if cap else {}),
    )


def openai_reasoning_effort() -> str:
    return os.environ.get("OPENAI_REASONING_EFFORT", "low").strip().lower()


def _make_openai_compatible(cfg: ModelConfig, agent_name: Optional[str] = None):
    """OpenAI-compatible providers: OpenRouter, Cerebras, SambaNova, NVIDIA, Ollama,
    and OpenAI direct."""
    from langchain_openai import ChatOpenAI
    api_key = os.environ.get(cfg.api_key_env) or "not-required"
    if cfg.provider == "openai":
        # GPT-6 models are reasoning models: temperature is fixed at the default
        # (1) and reasoning tokens count against the output cap, so the per-agent
        # caps sized for non-reasoning models would truncate the JSON. Spend is
        # bounded by argos.budget instead; OPENAI_MAX_OUT sets an explicit cap.
        cap_env = os.environ.get("OPENAI_MAX_OUT", "").strip()
        return ChatOpenAI(
            model=cfg.model_name, api_key=api_key,
            # OPENAI_REASONING_EFFORT=none: a non-reasoning model (gpt-4o) rejects the parameter
            reasoning_effort=None if openai_reasoning_effort() == "none" else openai_reasoning_effort(),
            max_retries=3, timeout=120,
            **({"max_completion_tokens": int(cap_env)} if cap_env.isdigit() else {}),
        )
    cap = max_output_tokens(agent_name)
    return ChatOpenAI(
        model=cfg.model_name, api_key=api_key, base_url=cfg.base_url,
        temperature=TEMPERATURE, max_retries=3, timeout=45,
        **({"max_tokens": cap} if cap else {}),
    )


_DISPATCH = {
    "gemini":     _make_gemini,
    "groq":       _make_groq,
    "cerebras":   _make_openai_compatible,
    "sambanova":  _make_openai_compatible,
    "openrouter": _make_openai_compatible,
    "nvidia":     _make_openai_compatible,
    "ollama":     _make_openai_compatible,
    "openai":     _make_openai_compatible,   # base_url=None → api.openai.com
}


def _make_llm_from_cfg(cfg: ModelConfig, agent_name: Optional[str] = None):
    fn = _DISPATCH[cfg.provider]
    logger.info("LLM: %s / %s [key=%s]%s max_out=%s", cfg.provider, cfg.model_name,
                cfg.api_key_env, " [grounded]" if cfg.grounded else "",
                max_output_tokens(agent_name))
    return fn(cfg, agent_name)


class FallbackLLM:
    """LLM shim that walks a list of underlying LLMs on runtime failure.

    Every agent's `get_llm()` returns one of these. The nodes call
    `.with_structured_output(Schema).invoke(msgs)` exactly as before — the
    wrapper transparently retries the same call on each configured backup
    provider when the primary raises (429/503/quota/timeout/etc.).
    """

    def __init__(self, llms, labels, agent_name: Optional[str] = None, cfgs=None):
        self._llms = llms
        self._labels = labels
        self._agent_name = agent_name
        self._cfgs = list(cfgs) if cfgs else [None] * len(llms)
        self._structured_schema = None
        self._structured_kwargs: dict = {}
        self._binds: list[tuple[tuple, dict]] = []

    def _clone(self) -> "FallbackLLM":
        clone = FallbackLLM(self._llms, self._labels, self._agent_name, self._cfgs)
        clone._structured_schema = self._structured_schema
        clone._structured_kwargs = dict(self._structured_kwargs)
        clone._binds = list(self._binds)
        return clone

    def with_structured_output(self, schema, **kwargs):
        clone = self._clone()
        clone._structured_schema = schema
        clone._structured_kwargs = kwargs
        return clone

    def bind(self, *args, **kwargs):
        clone = self._clone()
        clone._binds.append((args, kwargs))
        return clone

    @staticmethod
    def _structured_kwargs_for(label: str, user_kwargs: dict) -> dict:
        """Pick the right `method` per provider."""
        kwargs = dict(user_kwargs)
        if label.startswith("gemini/") or label.startswith("nvidia/"):
            return kwargs  # native structured output works
        if label.startswith("openai/"):
            # OpenAI's json_schema mode is strict: it rejects free-form dict
            # fields (e.g. AnalystSignal.indicator_snapshot, filled by node code).
            # Tool calling validates the same Pydantic schema without that rule.
            kwargs.setdefault("method", "function_calling")
            return kwargs
        kwargs.setdefault("method", "json_schema")
        return kwargs

    def _prepare(self, llm, label):
        for args, kwargs in self._binds:
            llm = llm.bind(*args, **kwargs)
        if self._structured_schema is not None:
            struct_kwargs = self._structured_kwargs_for(label, self._structured_kwargs)
            llm = llm.with_structured_output(self._structured_schema, **struct_kwargs)
        return llm

    def invoke(self, messages, **kwargs):
        from argos.llm_cache import cache_get, is_enabled
        cache_key = None
        if is_enabled() and self._agent_name and self._structured_schema is not None:
            cache_key = (self._agent_name, self._labels[0] if self._labels else "?",
                         messages, self._structured_schema.__name__ if hasattr(self._structured_schema, "__name__") else str(self._structured_schema),
                         generation_signature(self._agent_name))
            hit = cache_get(cache_key)
            if hit is not None:
                logger.info("LLM cache HIT [%s / %s]", self._agent_name,
                            self._labels[0] if self._labels else "?")
                try:
                    return self._structured_schema(**hit)
                except Exception:
                    return hit

        # Hard token budget (daily + per-decision). Raised BEFORE the
        # provider loop so it is never mistaken for a provider failure and
        # "retried" down the fallback chain.
        from argos.budget import check_before_call
        check_before_call(self._agent_name or "?")

        last_err: Exception | None = None
        for i, (llm, label) in enumerate(zip(self._llms, self._labels)):
            try:
                try:
                    inner = self._prepare(llm, label)
                    return self._call(inner, label, messages, kwargs, cache_key)
                except Exception as e:  # noqa: BLE001
                    cfg = self._cfgs[i] if i < len(self._cfgs) else None
                    if not (cfg is not None and cfg.provider == "gemini" and "thinking" in str(e).lower()
                            and cfg.model_name not in _THINKING_REJECTED):
                        raise
                    # The model rejected the thinking parameter: retry the SAME
                    # model once without it rather than drifting to another provider.
                    logger.warning("%s rejected thinking_level (%s) — retrying without it",
                                   label, str(e).splitlines()[0][:160])
                    _THINKING_REJECTED.add(cfg.model_name)
                    llm = _make_gemini(cfg, self._agent_name, thinking=False)
                    self._llms[i] = llm
                    inner = self._prepare(llm, label)
                    return self._call(inner, label, messages, kwargs, cache_key)
            except Exception as e:  # noqa: BLE001
                last_err = e
                remaining = len(self._llms) - i - 1
                logger.warning(
                    "Provider %s failed on invoke (%d fallback%s left): %s",
                    label, remaining, "s" if remaining != 1 else "",
                    str(e).splitlines()[0][:200],
                )
        raise RuntimeError(
            f"All {len(self._llms)} providers exhausted. Last error: {last_err}"
        )

    def _call(self, inner, label, messages, kwargs, cache_key):
        from argos.llm_cache import cache_put
        from argos.token_usage import TokenCapture
        call_kwargs = dict(kwargs)
        cfg = dict(call_kwargs.get("config") or {})
        existing_cbs = list(cfg.get("callbacks") or [])
        existing_cbs.append(TokenCapture(self._agent_name or "?", label))
        cfg["callbacks"] = existing_cbs
        call_kwargs["config"] = cfg
        result = inner.invoke(messages, **call_kwargs)
        if cache_key is not None:
            try:
                payload = result.model_dump() if hasattr(result, "model_dump") else result
                cache_put(cache_key, payload, answered_by=label)
            except Exception as e:  # noqa: BLE001
                logger.debug("Cache put failed: %s", e)
        return result


def get_llm(agent_name: str):
    """Return a FallbackLLM that transparently cycles through every configured
    provider for `agent_name` on runtime failure.

    Only providers whose API-key env var is set get built and included in the
    cascade — unset providers are skipped silently (with a log). Raises only
    if not a single provider in the chain has a key set.
    """
    cfg = get_model_config(agent_name)
    candidates = [cfg] + list(cfg.fallbacks)
    built: list = []
    labels: list = []
    cfgs: list = []
    for candidate in candidates:
        if not os.environ.get(candidate.api_key_env):
            logger.info("Skipping %s/%s for %s — missing %s",
                        candidate.provider, candidate.model_name, agent_name,
                        candidate.api_key_env)
            continue
        try:
            built.append(_make_llm_from_cfg(candidate, agent_name))
            labels.append(f"{candidate.provider}/{candidate.model_name}")
            cfgs.append(candidate)
        except Exception as e:  # noqa: BLE001
            logger.warning("Provider %s failed to build for %s: %s",
                           candidate.provider, agent_name, e)
    if not built:
        raise RuntimeError(
            f"No usable provider for agent {agent_name}. "
            f"Set at least one of: {', '.join(c.api_key_env for c in candidates)}."
        )
    return FallbackLLM(built, labels, agent_name=agent_name, cfgs=cfgs)
