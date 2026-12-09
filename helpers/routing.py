from __future__ import annotations

import hashlib
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

PROVIDER_ID = "opencode"
ANTHROPIC_BASE = "https://opencode.ai/inference/go/anthropic"

CHAT = "chat"
RESPONSES = "responses"
MESSAGES = "messages"
ROUTES = (RESPONSES, MESSAGES, CHAT)

PLUGIN_DIR = Path(__file__).resolve().parents[1]
ROUTES_FILE = PLUGIN_DIR / "conf" / "routes.yaml"

USER_AGENT_HEADER = "User-Agent"
SESSION_HEADER = "x-opencode-session"


def classify_model(model_name: str) -> str:
    """Return chat, responses or messages for an OpenCode Go model id."""
    name = str(model_name or "").strip().lower()
    catalog = load_catalog()
    for route in ROUTES:
        if name in catalog["ids"][route]:
            return route
    for route in (RESPONSES, MESSAGES):
        if any(name.startswith(prefix) for prefix in catalog["prefixes"][route]):
            return route
    return CHAT


def is_opencode_wrapper(wrapper: Any) -> bool:
    conf = getattr(wrapper, "a0_model_conf", None)
    return str(getattr(conf, "provider", "") or "").strip().lower() == PROVIDER_ID


def route_wrapper(wrapper: Any, context_id: str = "") -> bool:
    """Point a built OpenCode Go chat wrapper at its model's native API.

    Values the user configured for the model (kwargs, API base, headers) win
    over routed defaults. Safe to apply repeatedly to the same wrapper.
    """
    if not is_opencode_wrapper(wrapper):
        return False

    conf = wrapper.a0_model_conf
    configured = dict(getattr(conf, "kwargs", None) or {})
    model = str(getattr(conf, "name", "") or "").strip()
    route = classify_model(model)
    kwargs = dict(getattr(wrapper, "kwargs", None) or {})

    if "a0_api_mode" not in configured:
        kwargs["a0_api_mode"] = RESPONSES if route == RESPONSES else CHAT
    if route == RESPONSES and "a0_responses_fallback" not in configured:
        kwargs["a0_responses_fallback"] = False

    if route == MESSAGES:
        wrapper.provider = "anthropic"
        wrapper.model_name = f"anthropic/{model}"
        if not _has_custom_api_base(conf):
            kwargs["api_base"] = ANTHROPIC_BASE

    kwargs["extra_headers"] = _client_headers(
        kwargs.get("extra_headers"), configured.get("extra_headers"), context_id
    )
    wrapper.kwargs = kwargs
    return True


def session_id(context_id: str) -> str:
    """Stable per-chat session id that does not expose the Agent Zero context id."""
    value = str(context_id or "").strip()
    if not value:
        return ""
    return "a0-" + hashlib.sha256(value.encode("utf-8")).hexdigest()[:32]


@lru_cache(maxsize=1)
def user_agent() -> str:
    return f"agent-zero/{_agent_zero_version()} opencode_go_router/{_plugin_version()}"


@lru_cache(maxsize=1)
def load_catalog() -> dict:
    ids: dict[str, frozenset[str]] = {route: frozenset() for route in ROUTES}
    prefixes: dict[str, tuple[str, ...]] = {RESPONSES: (), MESSAGES: ()}
    data = yaml.safe_load(ROUTES_FILE.read_text(encoding="utf-8")) or {}

    for route in ROUTES:
        ids[route] = frozenset(_clean_list(data.get(route)))
    raw_prefixes = data.get("prefixes") or {}
    for route in prefixes:
        prefixes[route] = tuple(_clean_list(raw_prefixes.get(route)))
    return {"ids": ids, "prefixes": prefixes}


def _client_headers(current: Any, configured: Any, context_id: str) -> dict:
    headers = dict(current or {})
    pinned = {str(key).lower() for key in dict(configured or {})}

    if USER_AGENT_HEADER.lower() not in pinned:
        _drop_header(headers, USER_AGENT_HEADER)
        headers[USER_AGENT_HEADER] = user_agent()
    if SESSION_HEADER not in pinned:
        _drop_header(headers, SESSION_HEADER)
        sid = session_id(context_id)
        if sid:
            headers[SESSION_HEADER] = sid
    return headers


def _drop_header(headers: dict, name: str) -> None:
    for key in [key for key in headers if str(key).lower() == name.lower()]:
        del headers[key]


def _has_custom_api_base(conf: Any) -> bool:
    configured = dict(getattr(conf, "kwargs", None) or {})
    return bool(str(getattr(conf, "api_base", "") or configured.get("api_base") or "").strip())


def _clean_list(values: Any) -> list[str]:
    if not isinstance(values, list):
        return []
    return [str(item).strip().lower() for item in values if str(item).strip()]


def _agent_zero_version() -> str:
    try:
        from helpers import git

        return str(git.get_version() or "").strip() or "unknown"
    except Exception:
        return "unknown"


def _plugin_version() -> str:
    try:
        data = yaml.safe_load((PLUGIN_DIR / "plugin.yaml").read_text(encoding="utf-8")) or {}
        return str(data.get("version") or "").strip() or "unknown"
    except Exception:
        return "unknown"
