import hashlib

import pytest

from usr.plugins.opencode_go_router.helpers import routing
from usr.plugins.opencode_go_router.helpers.routing import (
    ANTHROPIC_BASE,
    CHAT,
    MESSAGES,
    RESPONSES,
    classify_model,
)

OPENAI_BASE = "https://opencode.ai/inference/go/openai/v1"


@pytest.mark.parametrize(
    "model,route",
    [
        ("glm-5.3-flash", CHAT),
        ("kimi-k3", CHAT),
        ("deepseek-v4-pro", CHAT),
        ("minimax-m3.1-flash", CHAT),
        ("minimax-m4", CHAT),
        ("gemini-4-argon", CHAT),
        ("grok-4.7", RESPONSES),
        ("gpt-6-luna", RESPONSES),
        ("muse-spark-1.2-contributor", RESPONSES),
        ("subq-savant-1.4-free", RESPONSES),
        ("qwen3.8-max", MESSAGES),
        ("claude-haiku-5-5", MESSAGES),
        ("minimax-m3", MESSAGES),
        ("  Qwen3.8-Max ", MESSAGES),
        ("grok-5", RESPONSES),
        ("qwen5-plus", MESSAGES),
        ("claude-sonnet-6", MESSAGES),
        ("glm-6", CHAT),
        ("brand-new-model", CHAT),
        ("", CHAT),
    ],
)
def test_classify_documented_prefixed_and_unknown_models(model, route):
    assert classify_model(model) == route


def test_route_catalog_lists_each_model_once():
    catalog = routing.load_catalog()
    seen = [name for route in routing.ROUTES for name in catalog["ids"][route]]
    assert len(seen) == len(set(seen))
    assert all(seen)


def test_chat_route_keeps_openai_base_and_adds_client_headers(opencode_models):
    wrapper = opencode_models("glm-5.3-flash")
    assert routing.route_wrapper(wrapper, "chat-9") is True

    assert wrapper.model_name == "openai/glm-5.3-flash"
    assert wrapper.kwargs["api_base"] == OPENAI_BASE
    assert wrapper.kwargs["api_key"] == "test-key"
    assert wrapper.kwargs["a0_api_mode"] == CHAT
    assert "a0_responses_fallback" not in wrapper.kwargs
    headers = wrapper.kwargs["extra_headers"]
    assert headers["User-Agent"] == "agent-zero/test opencode_go_router/test"
    assert headers["x-opencode-session"] == routing.session_id("chat-9")


def test_responses_route_disables_silent_chat_fallback(opencode_models):
    wrapper = opencode_models("grok-4.7")
    routing.route_wrapper(wrapper, "chat-9")

    assert wrapper.model_name == "openai/grok-4.7"
    assert wrapper.kwargs["api_base"] == OPENAI_BASE
    assert wrapper.kwargs["a0_api_mode"] == RESPONSES
    assert wrapper.kwargs["a0_responses_fallback"] is False


def test_messages_route_switches_to_anthropic_transport(opencode_models):
    wrapper = opencode_models("qwen3.8-max")
    routing.route_wrapper(wrapper, "chat-9")

    assert wrapper.provider == "anthropic"
    assert wrapper.model_name == "anthropic/qwen3.8-max"
    assert wrapper.kwargs["api_base"] == ANTHROPIC_BASE
    assert wrapper.kwargs["api_key"] == "test-key"
    assert wrapper.kwargs["a0_api_mode"] == CHAT


def test_configured_values_win_over_routed_defaults(opencode_models):
    wrapper = opencode_models(
        "qwen3.8-max",
        api_base="https://proxy.example/go",
        a0_api_mode="responses",
        extra_headers={"user-agent": "custom/1", "X-OpenCode-Session": "mine"},
    )
    routing.route_wrapper(wrapper, "chat-9")

    assert wrapper.model_name == "anthropic/qwen3.8-max"
    assert wrapper.kwargs["api_base"] == "https://proxy.example/go"
    assert wrapper.kwargs["a0_api_mode"] == "responses"
    assert wrapper.kwargs["extra_headers"] == {"user-agent": "custom/1", "X-OpenCode-Session": "mine"}

    fallback = opencode_models("grok-4.7", a0_responses_fallback=True)
    routing.route_wrapper(fallback, "")
    assert fallback.kwargs["a0_responses_fallback"] is True


def test_routing_is_idempotent_and_follows_the_current_chat(opencode_models):
    wrapper = opencode_models("qwen3.8-max")
    routing.route_wrapper(wrapper, "chat-1")
    first = (wrapper.provider, wrapper.model_name, dict(wrapper.kwargs))
    routing.route_wrapper(wrapper, "chat-1")
    assert (wrapper.provider, wrapper.model_name, dict(wrapper.kwargs)) == first

    routing.route_wrapper(wrapper, "chat-2")
    assert wrapper.kwargs["extra_headers"]["x-opencode-session"] == routing.session_id("chat-2")

    routing.route_wrapper(wrapper, "")
    assert "x-opencode-session" not in wrapper.kwargs["extra_headers"]


def test_other_providers_and_missing_values_are_untouched(opencode_models):
    wrapper = opencode_models("gpt-6-luna", provider="openai")
    before = dict(wrapper.kwargs)
    assert routing.route_wrapper(wrapper, "chat-9") is False
    assert wrapper.kwargs == before
    assert wrapper.model_name == "openai/gpt-6-luna"

    assert routing.route_wrapper(None, "chat-9") is False
    assert routing.route_wrapper(object(), "chat-9") is False


def test_session_id_is_stable_and_does_not_expose_context_id():
    sid = routing.session_id("context-abc")
    assert sid == routing.session_id("context-abc")
    assert sid != routing.session_id("context-abd")
    assert "context-abc" not in sid
    assert sid == "a0-" + hashlib.sha256(b"context-abc").hexdigest()[:32]
    assert routing.session_id("") == ""


def test_user_agent_identifies_agent_zero_and_plugin():
    import yaml

    version = yaml.safe_load((routing.PLUGIN_DIR / "plugin.yaml").read_text())["version"]
    routing.user_agent.cache_clear()
    try:
        value = routing.user_agent()
    finally:
        routing.user_agent.cache_clear()
    product, plugin = value.split(" ")
    assert product.startswith("agent-zero/")
    assert plugin == f"opencode_go_router/{version}"
