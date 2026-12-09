"""Exercise discovery and the real @extensible hooks of the Agent Zero checkout this plugin is installed in."""

from pathlib import Path

import pytest

from helpers import cache, plugins, providers
from helpers.context import clear_context_data, set_context_data
from helpers.extension import call_extensions_sync
from usr.plugins.opencode_go_router.helpers import routing

PLUGIN_NAME = "opencode_go_router"
MESSAGES_REPLY = {
    "id": "msg_test", "type": "message", "role": "assistant", "model": "qwen3.8-max",
    "content": [{"type": "text", "text": "Hello"}], "stop_reason": "end_turn", "stop_sequence": None,
    "usage": {"input_tokens": 10, "output_tokens": 1},
}


@pytest.fixture
def installed_plugin():
    plugin_dir = plugins.find_plugin_dir(PLUGIN_NAME)
    if not plugin_dir:
        pytest.skip("install this plugin at usr/plugins/opencode_go_router in an Agent Zero checkout")
    plugins.clear_plugin_cache([PLUGIN_NAME])
    providers.reload_providers()
    yield Path(plugin_dir)
    plugins.clear_plugin_cache([PLUGIN_NAME])
    providers.reload_providers()


def test_plugin_is_discovered_from_its_manifest(installed_plugin):
    assert installed_plugin.name == PLUGIN_NAME
    assert Path(routing.PLUGIN_DIR).resolve() == installed_plugin.resolve()
    assert PLUGIN_NAME in plugins.get_enabled_plugins(None)


def test_provider_entry_merges_into_chat_providers(installed_plugin):
    cfg = providers.get_provider_config("chat", "opencode")
    assert cfg["name"] == "OpenCode Go"
    assert cfg["litellm_provider"] == "openai"
    assert cfg["kwargs"]["api_base"] == "https://opencode.ai/inference/go/openai/v1"
    assert providers.get_provider_config("embedding", "opencode") is None
    assert {"value": "opencode", "label": "OpenCode Go"} in providers.get_providers("chat")


def test_model_search_resolves_live_catalog_endpoint(installed_plugin):
    from plugins._model_config.api.model_search import ModelSearch

    cfg = providers.get_provider_config("chat", "opencode")
    url, fmt = ModelSearch._resolve_url(cfg["models_list"], "")
    assert (url, fmt) == ("https://opencode.ai/inference/go/v1/models", "openai")
    handler = ModelSearch.__new__(ModelSearch)
    listed = handler._parse(
        {"object": "list", "data": [{"id": "glm-5.3-flash"}, {"id": "qwen3-embedding-8b"}]}, fmt
    )
    assert handler._filter_models(listed, "chat") == ["glm-5.3-flash"]


def test_agent_model_end_hooks_route_built_wrappers(installed_plugin, opencode_models):
    for point in ("get_chat_model", "get_utility_model"):
        wrapper = opencode_models("grok-4.7")
        data = {"args": (), "kwargs": {}, "result": wrapper}
        call_extensions_sync(f"_functions/agent/Agent/{point}/end", agent=None, data=data)
        assert data["result"].kwargs["a0_api_mode"] == "responses"
        assert data["result"].kwargs["a0_responses_fallback"] is False


@pytest.mark.asyncio
async def test_unified_call_start_hook_routes_a_wrapper_built_elsewhere(
    installed_plugin, opencode_models, loopback
):
    wrapper = opencode_models("qwen3.8-max", api_base=f"{loopback.origin}/inference/go/anthropic")
    wrapper.kwargs.update(loopback.call_kwargs)
    assert wrapper.model_name == "openai/qwen3.8-max"
    loopback.replies.append((200, MESSAGES_REPLY))

    set_context_data("agent_context_id", "chat-42")
    try:
        response, _ = await wrapper.unified_call(user_message="Hello")
    finally:
        clear_context_data()
        cache.clear("*(extensions)*")

    assert response == "Hello"
    assert wrapper.model_name == "anthropic/qwen3.8-max"
    method, path, body = loopback.requests[0]
    assert (method, path, body["model"]) == ("POST", "/inference/go/anthropic/v1/messages", "qwen3.8-max")
    assert loopback.headers[0]["x-opencode-session"] == routing.session_id("chat-42")
    assert loopback.headers[0]["user-agent"] == "agent-zero/test opencode_go_router/test"
