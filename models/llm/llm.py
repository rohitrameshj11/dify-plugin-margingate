"""MarginGate chat models for Dify.

Every call goes to MarginGate's OpenAI-compatible endpoint with the user's own
provider key (Authorization) and their MarginGate key (X-MarginGate-Key), named
with X-MarginGate-Agent so the dashboard shows cost per app.

No run headers: Dify gives model plugins only a user id and an app id (no
message or conversation id), so the calls of one answer cannot be grouped
into a MarginGate run. The key's own limits apply to every call.

Gemini 3 tool calls carry a thought signature (extra_content.google) that
must come back with the call on the next request, or Google refuses it.
Dify keeps a tool call's id between turns but drops every other field, so
the signature travels inside the id and is put back before sending.
"""

from __future__ import annotations

import base64
import json
import re
from collections.abc import Generator
from typing import Any

from dify_plugin.entities.model import AIModelEntity, I18nObject, ParameterRule, ParameterType
from dify_plugin.entities.model.llm import LLMResult
from dify_plugin.entities.model.message import AssistantPromptMessage, PromptMessage, PromptMessageTool
from dify_plugin.interfaces.model.openai_compatible.llm import OAICompatLargeLanguageModel

DEFAULT_URL = "https://api.margingate.dev"
DEFAULT_MAX_TOKENS = 4096  # without a limit, each call reserves the model's full output maximum
USER_AGENT = "dify-plugin-margingate/0.2.0"

AGENT_NAME = "margingate_agent_name"
# Between a tool call's own id and the provider data carried with it.
CARRY = "~mgx~"


def carry_extra(call_id: str, extra: Any) -> str:
    """The id Dify stores for a tool call: its own id plus the provider's extra_content."""
    if not isinstance(extra, dict) or not extra:
        return call_id
    packed = base64.urlsafe_b64encode(json.dumps(extra, separators=(",", ":")).encode()).decode()
    return f"{call_id}{CARRY}{packed}"


def split_extra(stored_id: Any) -> tuple[Any, dict | None]:
    """The provider's own id and extra_content, from an id made by carry_extra."""
    if not isinstance(stored_id, str) or CARRY not in stored_id:
        return stored_id, None
    call_id, packed = stored_id.split(CARRY, 1)
    try:
        extra = json.loads(base64.urlsafe_b64decode(packed.encode()))
    except ValueError:
        return stored_id, None
    return call_id, extra if isinstance(extra, dict) else None


def gateway_v1(credentials: dict) -> str:
    base = str(credentials.get("margingate_url") or DEFAULT_URL).strip().rstrip("/")
    return base if base.endswith("/v1") else f"{base}/v1"


def agent_name(raw: Any, app_id: str | None) -> str:
    """Printable ASCII, 1-128 characters; defaults to the Dify app."""
    s = re.sub(r"[^ -~]", "-", str(raw or "")).strip()[:128].strip()
    if s:
        return s
    return f"dify-app-{app_id[:8]}" if app_id else "dify-app"


def margingate_headers(credentials: dict, params: dict, session: Any | None) -> dict[str, str]:
    """The headers one call sends to MarginGate (the provider key goes in Authorization)."""
    app_id = getattr(session, "app_id", None) if session is not None else None
    return {
        "X-MarginGate-Key": str(credentials.get("margingate_key") or "").strip(),
        "X-MarginGate-Agent": agent_name(params.get(AGENT_NAME), app_id),
        "User-Agent": USER_AGENT,
    }


def _current_session() -> Any | None:
    try:
        from dify_plugin import get_current_session

        return get_current_session()
    except Exception:  # never let attribution break a call
        return None


class MarginGateLargeLanguageModel(OAICompatLargeLanguageModel):
    def _gateway_credentials(self, credentials: dict, params: dict, session: Any | None) -> dict:
        return {
            **credentials,
            "endpoint_url": gateway_v1(credentials),
            "mode": "chat",
            "extra_headers": margingate_headers(credentials, params, session),
        }

    def _invoke(
        self,
        model: str,
        credentials: dict,
        prompt_messages: list[PromptMessage],
        model_parameters: dict,
        tools: list[PromptMessageTool] | None = None,
        stop: list[str] | None = None,
        stream: bool = True,
        user: str | None = None,
    ) -> LLMResult | Generator:
        # Our settings (and any left from older versions) are for MarginGate, not the provider.
        own = {k: model_parameters.pop(k) for k in [k for k in model_parameters if k.startswith("margingate_")]}
        if not model_parameters.get("max_tokens"):
            model_parameters["max_tokens"] = DEFAULT_MAX_TOKENS
        return super()._invoke(
            model,
            self._gateway_credentials(credentials, own, _current_session()),
            prompt_messages,
            model_parameters,
            tools,
            stop,
            stream,
            user,
        )

    def _extract_response_tool_calls(self, response_tool_calls: list[dict]) -> list[AssistantPromptMessage.ToolCall]:
        calls = super()._extract_response_tool_calls(response_tool_calls)
        named = [c for c in response_tool_calls or [] if c.get("function")]
        for call, raw in zip(calls, named):
            if call.id:
                call.id = carry_extra(call.id, raw.get("extra_content"))
        return calls

    def _convert_prompt_message_to_dict(self, message: PromptMessage, credentials: dict | None = None) -> dict:
        message_dict = super()._convert_prompt_message_to_dict(message, credentials)
        for call in message_dict.get("tool_calls") or []:
            call["id"], extra = split_extra(call.get("id"))
            if extra:
                call["extra_content"] = extra
        if "tool_call_id" in message_dict:
            message_dict["tool_call_id"], _ = split_extra(message_dict["tool_call_id"])
        return message_dict

    def validate_credentials(self, model: str, credentials: dict) -> None:
        # Dify's check is a tiny call outside any app, named dify-app.
        return super().validate_credentials(model, self._gateway_credentials(credentials, {}, None))

    def get_customizable_model_schema(self, model: str, credentials: dict) -> AIModelEntity:
        entity = super().get_customizable_model_schema(model, {**credentials, "mode": "chat"})
        entity.parameter_rules.append(
            ParameterRule(
                name=AGENT_NAME,
                label=I18nObject(en_US="Agent name"),
                help=I18nObject(en_US="How this app appears on the MarginGate dashboard. Default: dify-app-<app id>."),
                type=ParameterType.STRING,
                required=False,
            )
        )
        return entity
