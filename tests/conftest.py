"""Run from an Agent Zero checkout with this plugin at usr/plugins/opencode_go_router:

    python -m pytest usr/plugins/opencode_go_router/tests -q
"""

from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread
from types import SimpleNamespace

import pytest
import yaml

PLUGIN_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture
def provider_definitions():
    return yaml.safe_load((PLUGIN_DIR / "conf" / "model_providers.yaml").read_text(encoding="utf-8"))


@pytest.fixture
def opencode_models(monkeypatch, provider_definitions):
    """models.get_chat_model with this plugin's provider entry and a fake key."""
    import models

    from usr.plugins.opencode_go_router.helpers import routing

    monkeypatch.setattr(
        models, "get_provider_config", lambda kind, pid: provider_definitions.get(kind, {}).get(pid)
    )
    monkeypatch.setattr(models, "get_api_key", lambda pid: "test-key")
    monkeypatch.setattr(routing, "user_agent", lambda: "agent-zero/test opencode_go_router/test")

    def build(model_name: str, provider: str = "opencode", api_base: str = "", **kwargs):
        conf = models.ModelConfig(
            type=models.ModelType.CHAT,
            provider=provider,
            name=model_name,
            api_base=api_base,
            kwargs=dict(kwargs),
        )
        return models.get_chat_model(provider, model_name, model_config=conf, **conf.build_kwargs())

    return build


@pytest.fixture
def loopback():
    """Loopback HTTP server recording requests, as in Agent Zero's tests/test_litellm_sdk.py."""
    from helpers.litellm_transport import clear_transport_capability_cache

    state = SimpleNamespace(replies=deque(), requests=[], headers=[])

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            state.requests.append((self.command, self.path, json.loads(body) if body else {}))
            state.headers.append({key.lower(): value for key, value in self.headers.items()})
            status, reply = state.replies.popleft() if state.replies else (500, {"error": "Unexpected request"})
            payload = json.dumps(reply).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *_args):
            pass

    clear_transport_capability_cache()
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    state.origin = f"http://127.0.0.1:{server.server_port}"
    state.call_kwargs = {"num_retries": 0, "timeout": 5, "drop_params": True}
    try:
        yield state
        assert not state.replies, "An expected provider request was never sent"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
        clear_transport_capability_cache()
