# OpenCode Go Router Plugin

## Purpose

- Own the standalone Agent Zero community plugin that adds OpenCode Go as one chat provider with per-model API routing.

## Ownership

- `plugin.yaml` owns identity and version; its `name` must equal the Plugin Index folder `opencode_go_router`.
- `conf/model_providers.yaml` owns the `opencode` chat provider entry; `conf/routes.yaml` owns the model-to-API table.
- `helpers/routing.py` owns routing, client headers and session ids. The four `_55_opencode_go_router.py` hooks only call it.
- `README.md` owns user setup, costs, limitations and removal; `docs/plugin-hub-pr.md` owns the drafted Index PR text.

## Local Contracts

- No core changes: route only through existing `@extensible` points (`Agent.get_chat_model`/`get_utility_model` end, `LiteLLMChatWrapper.unified_call`/`unified_turn` start).
- Routing must be idempotent and must never override values the user configured in the model's kwargs, API base or `extra_headers`.
- Identify as `agent-zero/<version> opencode_go_router/<version>`; never borrow another client's user agent. Session ids are hashed chat ids.
- Keep hook filenames unique across plugins; Agent Zero keeps only the first extension file with a given name.
- No credentials, runtime state or new dependencies in the repository. Keys come from Agent Zero settings or `OPENCODE_API_KEY`.
- No `hooks.py` or `execute.py`: the plugin has no setup, dependencies or cleanup.

## Verification

- From an Agent Zero checkout with this repo at `usr/plugins/opencode_go_router`: `python -m pytest usr/plugins/opencode_go_router/tests -q` and `git diff --check`.
- When OpenCode's catalog changes, refresh `conf/routes.yaml` from `recommended_api` at `https://opencode.ai/inference/go/v1/models`.

## Child DOX Index

No child DOX files.
