# OpenCode Go Router for Agent Zero

Adds [OpenCode Go](https://opencode.ai/docs/go/) as a single **OpenCode Go** model provider in Agent Zero. You pick any Go model by its id, and the plugin sends it to that model's native API:

| Native API | Example models | Request |
| --- | --- | --- |
| Chat Completions | `glm-5.3-flash`, `kimi-k3`, `deepseek-v4-pro`, `mimo-v2.6-pro`, `minimax-m4` | `POST https://opencode.ai/inference/go/openai/v1/chat/completions` |
| Responses | `grok-4.7`, `gpt-6-luna`, `muse-spark-1.3-contributor` | `POST https://opencode.ai/inference/go/openai/v1/responses` |
| Anthropic Messages | `qwen3.8-max`, `minimax-m3`, `claude-haiku-5-5` | `POST https://opencode.ai/inference/go/anthropic/v1/messages` |

The route table is in [`conf/routes.yaml`](conf/routes.yaml). It was built from `recommended_api` in OpenCode's public model catalog. Unlisted models go by prefix (`grok-`, `gpt-`, `muse-spark-` use Responses; `claude-`, `qwen` use Messages) and otherwise use Chat Completions. OpenCode translates every text model across its APIs, so a model missing from the table still works; it just doesn't use its native API.

Every request also carries the client identification that [OpenCode asks Go clients to send](https://opencode.ai/docs/go/#where-can-i-use-it):

- `User-Agent: agent-zero/<version> opencode_go_router/<plugin version>`. This identifies Agent Zero as itself and doesn't borrow another client's user agent.
- `x-opencode-session: a0-<hash>`, which is stable for each Agent Zero chat. It is a one-way SHA-256 hash of the chat id, so the raw Agent Zero context id never leaves the machine.

Routing applies to the Main, Utility, Vision and Browser model slots, plus models built for chat compaction.

## Requirements

- Agent Zero with the current plugin system (implicit `@extensible` hooks under `extensions/python/_functions/`).
- An [OpenCode Go](https://opencode.ai/docs/go/) subscription and an OpenCode API key.
- No extra Python packages. The plugin uses only Agent Zero's own LiteLLM transport.

## Install

Install it from **Plugins → Plugin Hub** after it is listed, or from its Git URL:

```bash
git clone https://github.com/dhruvbhavsar0612/agent-zero-opencode-go-router.git \
  /a0/usr/plugins/opencode_go_router
```

The plugin has no install step. Agent Zero picks up the provider and hooks once the plugin is enabled.

## Configure

1. Open **Settings → Model Configuration**.
2. Choose **OpenCode Go** as the provider for the Main and/or Utility model.
3. Enter your OpenCode API key in the provider's API key field. Agent Zero stores it as `API_KEY_OPENCODE` in its usual `.env`. Alternatively, set `OPENCODE_API_KEY` in the environment. The plugin never stores, logs or ships a key.
4. Pick a model id from the list (loaded live from `https://opencode.ai/inference/go/v1/models`) or type one, for example `glm-5.3-flash`.

Use the bare model id. Don't add the `opencode-go/` prefix that OpenCode's own config uses.

Anything you set yourself for a model wins over the routed defaults:

| Setting | Effect |
| --- | --- |
| `a0_api_mode` in the model kwargs | Forces `chat` or `responses`. |
| `a0_responses_fallback: true` | Allows Agent Zero's Responses → Chat Completions fallback. The plugin turns it off by default so a failed Responses call is not silently re-sent, and billed, a second time. |
| API base | Used for every route as-is. Messages models append `/v1/messages`. |
| `extra_headers` containing `User-Agent` or `x-opencode-session` | Your value is kept. |

## External service, costs and data

Requests go to `opencode.ai` and count against your OpenCode Go allowance (or Extra Usage credits). Model availability, data retention and training terms are set per model by OpenCode. Some models need workspace privacy settings to be enabled; see [OpenCode Go privacy](https://opencode.ai/docs/go/#privacy) before you send sensitive data. The plugin sends only what Agent Zero already sends to a model provider, plus the two headers above.

## Limitations

- Agent Zero's model list shows every id the catalog returns. The three decision models (`jev-1.14`, `gemini-decision-1`, `gpt-6-luna-decision`) are listed but are not chat models, and won't work in a chat slot.
- Embedding models are not registered. Use another embedding provider.
- `gemini-4-argon`'s native API (Google Interactions) has no Agent Zero transport, so it uses Chat Completions.

## Remove

Disable or delete the plugin in **Plugins**. It creates no files, services or dependencies outside its own folder. Your key stays in Agent Zero's `.env` until you clear it in Model Configuration.

## Relation to `a0_opencode_go`

The Plugin Hub already lists [`a0_opencode_go`](https://github.com/3clyp50/a0_opencode_go). That plugin adds four providers (Go and Zen, each split into an OpenAI-compatible and an Anthropic-compatible entry), so the user picks the matching provider per model family. This plugin instead covers Go only, with one provider that routes per model, including the Responses API. It also identifies itself as Agent Zero instead of borrowing the OpenCode CLI's user agent. Both can be installed together. Provider ids and extension file names don't collide, and both read the same `OPENCODE_API_KEY`.

## Development

Tests need an Agent Zero checkout (framework runtime, Python 3.12+), with this repository copied or cloned to `usr/plugins/opencode_go_router`:

```bash
cd /path/to/agent-zero
python -m pytest usr/plugins/opencode_go_router/tests -q
```

The tests use no network and no real keys. HTTP routing is checked against a loopback server through the installed LiteLLM, OpenAI and Anthropic SDK code paths.

## License

MIT
