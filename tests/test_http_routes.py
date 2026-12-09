"""Send routed requests through the installed LiteLLM/OpenAI/Anthropic SDKs to a loopback server."""

import pytest

from helpers.litellm_transport import LiteLLMTransport
from usr.plugins.opencode_go_router.helpers import routing

CHAT_REPLY = {
    "id": "chatcmpl-test", "object": "chat.completion", "created": 1, "model": "glm-5.3-flash",
    "usage": {"prompt_tokens": 10, "completion_tokens": 1, "total_tokens": 11},
    "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": "Hello"}}],
}
RESPONSES_REPLY = {
    "id": "resp_test", "object": "response", "created_at": 1, "status": "completed", "model": "grok-4.7",
    "output": [{"type": "message", "id": "msg_test", "status": "completed", "role": "assistant",
                "content": [{"type": "output_text", "text": "Hello", "annotations": []}]}],
    "usage": {"input_tokens": 10, "output_tokens": 1, "total_tokens": 11},
}
MESSAGES_REPLY = {
    "id": "msg_test", "type": "message", "role": "assistant", "model": "qwen3.8-max",
    "content": [{"type": "text", "text": "Hello"}], "stop_reason": "end_turn", "stop_sequence": None,
    "usage": {"input_tokens": 10, "output_tokens": 1},
}


def _loopback_base(wrapper, loopback) -> str:
    """Keep the routed path suffix but send it to the loopback origin."""
    return wrapper.kwargs["api_base"].replace("https://opencode.ai", loopback.origin)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "model,path,reply,auth_header",
    [
        ("glm-5.3-flash", "/inference/go/openai/v1/chat/completions", CHAT_REPLY, "authorization"),
        ("grok-4.7", "/inference/go/openai/v1/responses", RESPONSES_REPLY, "authorization"),
        ("qwen3.8-max", "/inference/go/anthropic/v1/messages", MESSAGES_REPLY, "x-api-key"),
    ],
)
async def test_each_route_reaches_its_native_endpoint(opencode_models, loopback, model, path, reply, auth_header):
    wrapper = opencode_models(model)
    routing.route_wrapper(wrapper, "chat-9")
    loopback.replies.append((200, reply))

    transport = LiteLLMTransport(
        model=wrapper.model_name,
        messages=[{"role": "user", "content": "Hello"}],
        kwargs={**wrapper.kwargs, **loopback.call_kwargs, "api_base": _loopback_base(wrapper, loopback)},
    )
    await transport.acomplete()

    method, request_path, body = loopback.requests[0]
    headers = loopback.headers[0]
    assert method == "POST"
    assert request_path == path
    assert body["model"] == model
    assert not any(str(key).startswith("a0_") for key in body)
    assert headers["user-agent"] == "agent-zero/test opencode_go_router/test"
    assert headers["x-opencode-session"] == routing.session_id("chat-9")
    assert "test-key" in headers[auth_header]


@pytest.mark.asyncio
async def test_responses_route_does_not_retry_as_chat(opencode_models, loopback):
    wrapper = opencode_models("grok-4.7")
    routing.route_wrapper(wrapper, "chat-9")
    loopback.replies.append(
        (404, {"error": {"message": "Responses endpoint not found", "type": "invalid_request_error"}})
    )

    transport = LiteLLMTransport(
        model=wrapper.model_name,
        messages=[{"role": "user", "content": "Hello"}],
        kwargs={**wrapper.kwargs, **loopback.call_kwargs, "api_base": _loopback_base(wrapper, loopback)},
    )
    with pytest.raises(Exception):
        await transport.acomplete()
    assert [row[1] for row in loopback.requests] == ["/inference/go/openai/v1/responses"]
