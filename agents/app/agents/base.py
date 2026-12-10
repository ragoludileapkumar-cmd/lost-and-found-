from dataclasses import dataclass, field
from typing import Any


@dataclass
class AgentContext:
    institution_id: str
    workflow_id: str
    user_id: str | None = None
    db: Any = None
    extra: dict[str, Any] = field(default_factory=dict)


class BaseAgent:
    name: str = "base"

    def run(self, ctx: AgentContext, **kwargs: Any) -> dict[str, Any]:
        raise NotImplementedError
