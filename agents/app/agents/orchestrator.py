import time
import uuid
from typing import Any, Callable

from app.agents.base import AgentContext


class Orchestrator:
    """
    Sequences multi-agent workflows with retry, idempotency keys, and full logging to agent_runs.
    """

    def __init__(self, max_retries: int = 1) -> None:
        self.max_retries = max_retries
        self._completed_keys: set[str] = set()

    def new_workflow_id(self) -> str:
        return str(uuid.uuid4())

    def run_step(
        self,
        ctx: AgentContext,
        agent_name: str,
        fn: Callable[..., dict[str, Any]],
        input_refs: dict[str, Any],
        idempotency_key: str | None = None,
        **kwargs: Any,
    ) -> dict[str, Any]:
        if idempotency_key and idempotency_key in self._completed_keys:
            return {"skipped": True, "reason": "idempotent_replay"}

        last_err: Exception | None = None
        start = time.perf_counter()

        for attempt in range(self.max_retries + 1):
            try:
                result = fn(ctx, **kwargs)
                duration_ms = int((time.perf_counter() - start) * 1000)
                is_demo = bool(result.get("is_demo", False))
                model_or_mode = str(result.get("model_or_mode", "demo" if is_demo else "gemini"))

                summary = {k: v for k, v in result.items() if k not in ("raw_bytes", "embedding")}
                self._log_run(
                    ctx=ctx,
                    agent_name=agent_name,
                    input_refs=input_refs,
                    output_summary=summary,
                    model_or_mode=model_or_mode,
                    is_demo=is_demo,
                    duration_ms=duration_ms,
                    status="completed",
                    error_message=None,
                )
                if idempotency_key:
                    self._completed_keys.add(idempotency_key)
                return result
            except Exception as exc:
                last_err = exc
                if attempt < self.max_retries:
                    continue

        duration_ms = int((time.perf_counter() - start) * 1000)
        self._log_run(
            ctx=ctx,
            agent_name=agent_name,
            input_refs=input_refs,
            output_summary={},
            model_or_mode="error",
            is_demo=False,
            duration_ms=duration_ms,
            status="failed",
            error_message=str(last_err) if last_err else "Unknown error",
        )
        raise last_err  # type: ignore[misc]

    def _log_run(
        self,
        ctx: AgentContext,
        agent_name: str,
        input_refs: dict[str, Any],
        output_summary: dict[str, Any],
        model_or_mode: str,
        is_demo: bool,
        duration_ms: int,
        status: str,
        error_message: str | None,
    ) -> None:
        if ctx.db is None:
            return
        try:
            ctx.db.table("agent_runs").insert(
                {
                    "institution_id": ctx.institution_id,
                    "workflow_id": ctx.workflow_id,
                    "agent_name": agent_name,
                    "input_refs": input_refs,
                    "output_summary": output_summary,
                    "model_or_mode": model_or_mode,
                    "is_demo": is_demo,
                    "duration_ms": duration_ms,
                    "status": status,
                    "error_message": error_message,
                }
            ).execute()
        except Exception:
            # Never fail a user workflow if telemetry insert fails in degraded state
            pass
