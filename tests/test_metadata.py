import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
HOOK_FILE = "_55_opencode_go_router.py"
HOOK_POINTS = (
    "agent/Agent/get_chat_model/end",
    "agent/Agent/get_utility_model/end",
    "models/LiteLLMChatWrapper/unified_call/start",
    "models/LiteLLMChatWrapper/unified_turn/start",
)


def test_manifest_matches_plugin_hub_rules():
    manifest = yaml.safe_load((ROOT / "plugin.yaml").read_text(encoding="utf-8"))
    assert re.fullmatch(r"[a-z0-9_]+", manifest["name"])
    assert not manifest["name"].startswith("_")
    assert manifest["name"] == "opencode_go_router"
    for field in ("title", "description", "version"):
        assert str(manifest[field]).strip()
    assert (ROOT / "LICENSE").is_file()
    assert (ROOT / "README.md").is_file()


def test_hooks_use_the_current_deep_extension_layout():
    found = sorted(
        str(path.parent.relative_to(ROOT / "extensions/python/_functions"))
        for path in (ROOT / "extensions").rglob("*.py")
    )
    assert found == sorted(HOOK_POINTS)
    for point in HOOK_POINTS:
        assert (ROOT / "extensions/python/_functions" / point / HOOK_FILE).is_file()


def test_provider_has_no_credentials_and_no_embedding_entry():
    data = yaml.safe_load((ROOT / "conf/model_providers.yaml").read_text(encoding="utf-8"))
    assert set(data) == {"chat"}
    assert set(data["chat"]) == {"opencode"}
    assert "api_key" not in data["chat"]["opencode"].get("kwargs", {})


def test_no_secrets_or_private_paths_in_tracked_text():
    pattern = re.compile(
        r"(sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{20,}|xox[abp]-[A-Za-z0-9-]{10,}"
        r"|api[_-]?key\s*[:=]\s*['\"][^'\"\s]{8,}['\"]|/home/[a-z]|/Users/[A-Za-z])",
        re.IGNORECASE,
    )
    for path in ROOT.rglob("*"):
        if not path.is_file() or ".git" in path.parts or "__pycache__" in path.parts:
            continue
        if path.suffix not in {".py", ".yaml", ".yml", ".md", ".txt", ""}:
            continue
        assert not pattern.search(path.read_text(encoding="utf-8")), path
