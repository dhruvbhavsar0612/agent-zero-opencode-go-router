# Draft Plugin Hub PR

Open this against `agent0ai/a0-plugins` from the index branch `cursor/opencode-go-router-index-8986` of `dhruvbhavsar0612/a0-plugins`. That branch adds only `plugins/opencode_go_router/index.yaml`. This file lives in the plugin repository because the Index CI rejects any extra file in a submission.

## Title

Add opencode_go_router: OpenCode Go provider with per-model API routing

## Body

Adds **OpenCode Go Router** to the index: https://github.com/dhruvbhavsar0612/agent-zero-opencode-go-router

This is the community-plugin version of agent0ai/agent-zero#1964, as suggested in that PR. Nothing in core changes.

**What it does**

- Registers one `opencode` chat provider (OpenCode Go) through the plugin's `conf/model_providers.yaml`. The model list is loaded live from `https://opencode.ai/inference/go/v1/models`.
- Sends each model to its native API, using `recommended_api` from OpenCode's catalog:
  - Chat Completions: GLM, Kimi, DeepSeek, MiMo and others.
  - Responses: Grok, GPT Luna and Muse Spark. Chat fallback is off, so failed calls are not sent twice.
  - Anthropic Messages: Qwen, MiniMax M3 and Claude Haiku.

  Unknown models fall back by prefix, then to Chat Completions, which OpenCode translates for every text model.
- Sends the client identification OpenCode asks Go clients for. The `User-Agent` is `agent-zero/<version> opencode_go_router/<version>`, not a borrowed CLI user agent. The `x-opencode-session` value is stable per chat and is a SHA-256 hash of the chat id, so the raw context id is never sent.
- Covers the Main, Utility, Vision and Browser model slots and compaction models. Anything the user configured for a model (`a0_api_mode`, `a0_responses_fallback`, API base, `extra_headers`) is left as configured.

**How it hooks in (no core changes)**

| Existing `@extensible` point | Use |
| --- | --- |
| `agent/Agent/get_chat_model/end`, `agent/Agent/get_utility_model/end` | Route the built wrapper before history formatting and native-tool selection read `a0_api_mode`. |
| `models/LiteLLMChatWrapper/unified_call/start`, `.../unified_turn/start` | Route wrappers built outside the agent (vision, compaction). |

**Relation to `a0_opencode_go`**

`a0_opencode_go` adds four providers (Go and Zen, each split into OpenAI-compatible and Anthropic-compatible entries), so the user picks the provider that matches each model family. This plugin covers Go only, with a single provider that routes per model and adds the Responses route. The two can be installed side by side: provider ids and hook filenames differ, and both read `OPENCODE_API_KEY`. If you'd rather have per-model routing upstreamed into `a0_opencode_go` instead of a second listing, I'm happy to do that.

**Security and safety**

- No credentials in the repository. Keys come only from Agent Zero's Model Configuration (`API_KEY_OPENCODE`) or `OPENCODE_API_KEY`.
- No new dependencies, no `hooks.py`/`execute.py`, and no files, services or network calls outside the model requests Agent Zero already makes.
- MIT licensed.

**Tests**

The tests run from an Agent Zero checkout with the plugin at `usr/plugins/opencode_go_router`, using `python -m pytest usr/plugins/opencode_go_router/tests -q`. They need no network and no keys. They cover:

- Route classification.
- That user-configured values win over routed defaults.
- Idempotence and session hashing.
- Loopback HTTP through the installed LiteLLM, OpenAI and Anthropic SDKs for all three endpoints, plus no Responses → chat retry.
- Real plugin discovery, provider merge, and both hook types firing through Agent Zero's extension loader.

Checked against agent-zero `main` at `a6e41ca5`:

- **Plugin tests:** 42 passed.
- **Core tests with the plugin installed:** 3,555 passed. The 11 failures fail identically without the plugin (browser, editor and prompt-budget tests), and the Telegram tests need `aiogram`.
- **Index validator:** `scripts/validate_plugin_submission.py` passes for this entry.
- **Real OpenCode endpoints:** with an invalid key, all three routes get OpenCode's own `401 Invalid credential`, while an unknown path gets `404`.
- **Live WebUI chat:** the Main model `qwen3.8-max` streamed over `/inference/go/anthropic/v1/messages` and the Utility model `glm-5.3-flash` used `/inference/go/openai/v1/chat/completions`. Both carried the Agent Zero user agent and the same hashed session id. A local stand-in server was used, so no paid usage.

**Core hook note**

No missing hook blocks this plugin; it works with the extension points above. One part is a workaround, though. Agent Zero picks the LiteLLM provider in `models._merge_provider_defaults`, which doesn't receive the model name. So for Messages models the plugin rewrites `provider` and `model_name` on the already-built `LiteLLMChatWrapper` instead of choosing the transport before construction. If you'd like a cleaner extension surface for per-model provider plugins, the minimal change would be to pass the model name into the existing extensible function:

```python
@extensible
def _merge_provider_defaults(
    provider_type: ProviderModelType,
    original_provider: str,
    kwargs: dict,
    model_name: str = "",
) -> tuple[str, dict]: ...

# get_chat_model / get_embedding_model:
provider_name, kwargs = _merge_provider_defaults("chat", orig, kwargs, model_name=name)
```

An `end` hook could then return `("anthropic", kwargs)` for one model, while API-key lookup still uses the original provider id. The default argument keeps existing callers and hooks working. This is optional; the plugin doesn't depend on it.
