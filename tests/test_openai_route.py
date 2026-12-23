from argos import model_router as mr


def _client(monkeypatch, effort):
    monkeypatch.setenv("LLM_ROUTE", "openai")
    monkeypatch.setenv("OPENAI_MODEL", "gpt-4o")
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    if effort is None:
        monkeypatch.delenv("OPENAI_REASONING_EFFORT", raising=False)
    else:
        monkeypatch.setenv("OPENAI_REASONING_EFFORT", effort)
    return mr._make_openai_compatible(mr.get_model_config("bull"), "bull")


def test_non_reasoning_model_gets_no_reasoning_effort(monkeypatch):
    assert _client(monkeypatch, "none").reasoning_effort is None


def test_reasoning_effort_default_unchanged(monkeypatch):
    assert _client(monkeypatch, None).reasoning_effort == "low"


def test_gemini_model_override_puts_every_call_on_one_model(monkeypatch):
    monkeypatch.setenv("LLM_ROUTE", "gemini")
    monkeypatch.setenv("GEMINI_MODEL_OVERRIDE", "gemini-3.5-flash-lite")
    cfg = mr.get_model_config("bull")
    models = {cfg.model_name} | {f.model_name for f in cfg.fallbacks}
    keys = [cfg.api_key_env] + [f.api_key_env for f in cfg.fallbacks]
    assert models == {"gemini-3.5-flash-lite"} and len(keys) == len(set(keys)) and len(keys) > 1


def test_gemini_without_override_unchanged(monkeypatch):
    monkeypatch.setenv("LLM_ROUTE", "gemini")
    monkeypatch.delenv("GEMINI_MODEL_OVERRIDE", raising=False)
    assert mr.get_model_config("bull").model_name == mr.GEMINI_FLASH


def test_groq_route_is_one_pinned_model(monkeypatch):
    monkeypatch.setenv("LLM_ROUTE", "groq")
    monkeypatch.setenv("GROQ_MODEL", "llama-3.1-8b-instant")
    for agent in ("bull", "bear", "judge", "portfolio_manager"):
        cfg = mr.get_model_config(agent)
        assert (cfg.provider, cfg.model_name, cfg.fallbacks) == ("groq", "llama-3.1-8b-instant", ())
