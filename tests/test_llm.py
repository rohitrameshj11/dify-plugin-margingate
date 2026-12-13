"""Unit tests: headers, and that every call is sent to MarginGate as intended.

Run: pip install -r requirements.txt pytest && pytest tests
"""

import types

import pytest

from models.llm import llm as mg


def session(app_id="a1b2c3d4-0000"):
    return types.SimpleNamespace(app_id=app_id)


CREDS = {"margingate_key": " mg_live_test ", "api_key": "sk-provider", "context_size": "128000"}


def test_headers_name_the_app_and_never_carry_run_headers():
    h = mg.margingate_headers(CREDS, {mg.AGENT_NAME: "Support bot"}, session())
    assert h["X-MarginGate-Key"] == "mg_live_test"
    assert h["X-MarginGate-Agent"] == "Support bot"
    assert not any(k.startswith("X-MarginGate-Run") for k in h)
    assert "sk-provider" not in h.values()  # the provider key goes in Authorization only


def test_agent_name_defaults_and_is_cleaned():
    assert mg.margingate_headers(CREDS, {}, session())["X-MarginGate-Agent"] == "dify-app-a1b2c3d4"
    assert mg.margingate_headers(CREDS, {}, None)["X-MarginGate-Agent"] == "dify-app"
    assert mg.agent_name("  Boté ", None) == "Bot-"
    assert len(mg.agent_name("x" * 300, None)) == 128


def test_gateway_url():
    assert mg.gateway_v1({}) == "https://api.margingate.dev/v1"
    assert mg.gateway_v1({"margingate_url": "https://gw.example/ "}) == "https://gw.example/v1"
    assert mg.gateway_v1({"margingate_url": "https://gw.example/v1/"}) == "https://gw.example/v1"


@pytest.fixture
def model(monkeypatch):
    m = mg.MarginGateLargeLanguageModel.__new__(mg.MarginGateLargeLanguageModel)
    seen = {}

    def fake_invoke(self, model, credentials, prompt_messages, model_parameters, tools, stop, stream, user):
        seen.update(model=model, credentials=credentials, params=dict(model_parameters))
        return "ok"

    monkeypatch.setattr(mg.OAICompatLargeLanguageModel, "_invoke", fake_invoke)
    monkeypatch.setattr(mg, "_current_session", lambda: session())
    return m, seen


def test_invoke_sends_to_margingate_and_strips_its_own_parameter(model):
    m, seen = model
    params = {"temperature": 0.2, mg.AGENT_NAME: "Bot", "margingate_run_max_steps": 2}  # last: left by 0.1.0
    assert m._invoke("gpt-4.1-mini", dict(CREDS), [], params, None, None, True, "end-user") == "ok"
    assert seen["credentials"]["endpoint_url"] == "https://api.margingate.dev/v1"
    assert seen["credentials"]["mode"] == "chat"
    assert seen["credentials"]["api_key"] == "sk-provider"
    assert seen["credentials"]["extra_headers"]["X-MarginGate-Agent"] == "Bot"
    assert seen["params"] == {"temperature": 0.2, "max_tokens": mg.DEFAULT_MAX_TOKENS}


def test_invoke_keeps_an_explicit_max_tokens(model):
    m, seen = model
    m._invoke("deepseek-chat", dict(CREDS), [], {"max_tokens": 300}, None, None, False, None)
    assert seen["params"]["max_tokens"] == 300


def test_schema_adds_only_the_agent_name():
    m = mg.MarginGateLargeLanguageModel.__new__(mg.MarginGateLargeLanguageModel)
    entity = m.get_customizable_model_schema("gpt-4.1-mini", dict(CREDS))
    names = [r.name for r in entity.parameter_rules]
    assert names[-1] == mg.AGENT_NAME
    assert not any(n.startswith("margingate_run") for n in names)
    assert "max_tokens" in names


def test_gemini_thought_signature_survives_dify_history():
    """Dify keeps only a tool call's id between turns; the signature rides in it and goes back as sent."""
    from dify_plugin.entities.model.message import AssistantPromptMessage, ToolPromptMessage

    m = mg.MarginGateLargeLanguageModel.__new__(mg.MarginGateLargeLanguageModel)
    extra = {"google": {"thought_signature": "c2ln+/="}}
    raw = [{"id": "function-call-1", "type": "function", "function": {"name": "get_weather", "arguments": '{"city":"Paris"}'}, "extra_content": extra}]
    [call] = m._extract_response_tool_calls(raw)
    assert call.id != "function-call-1" and call.function.name == "get_weather"

    creds = {"function_calling_type": "tool_call"}
    sent = m._convert_prompt_message_to_dict(AssistantPromptMessage(content="", tool_calls=[call]), creds)
    assert sent["tool_calls"][0]["id"] == "function-call-1"
    assert sent["tool_calls"][0]["extra_content"] == extra
    result = m._convert_prompt_message_to_dict(ToolPromptMessage(content="18C", tool_call_id=call.id), creds)
    assert result["tool_call_id"] == "function-call-1"


def test_tool_calls_without_extra_content_are_unchanged():
    from dify_plugin.entities.model.message import AssistantPromptMessage

    m = mg.MarginGateLargeLanguageModel.__new__(mg.MarginGateLargeLanguageModel)
    [call] = m._extract_response_tool_calls([{"id": "call_1", "type": "function", "function": {"name": "f", "arguments": "{}"}}])
    assert call.id == "call_1"
    sent = m._convert_prompt_message_to_dict(AssistantPromptMessage(content="", tool_calls=[call]), {"function_calling_type": "tool_call"})
    assert sent["tool_calls"][0] == {"id": "call_1", "type": "function", "function": {"name": "f", "arguments": "{}"}}
    assert mg.split_extra("call~mgx~not-base64!") == ("call~mgx~not-base64!", None)
