from helpers.extension import Extension
from usr.plugins.opencode_go_router.helpers import routing


class OpenCodeGoUtilityModelRoute(Extension):
    def execute(self, data: dict | None = None, **kwargs):
        if isinstance(data, dict):
            routing.route_wrapper(data.get("result"), _context_id(self.agent))


def _context_id(agent) -> str:
    return str(getattr(getattr(agent, "context", None), "id", "") or "")
