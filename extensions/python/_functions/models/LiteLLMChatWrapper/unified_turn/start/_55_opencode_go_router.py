from helpers.context import get_context_data
from helpers.extension import Extension
from usr.plugins.opencode_go_router.helpers import routing


class OpenCodeGoTurnRoute(Extension):
    """Route wrappers built outside Agent.get_*_model, such as browser or compaction models."""

    def execute(self, data: dict | None = None, **kwargs):
        if not isinstance(data, dict):
            return
        args = data.get("args")
        if isinstance(args, (list, tuple)) and args:
            routing.route_wrapper(args[0], str(get_context_data("agent_context_id") or ""))
