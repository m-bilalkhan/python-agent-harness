import json
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

MAX_RESULT_CHARS = 500

def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")

def _new_run_id() -> str:
    """Generating new run id"""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"{stamp}-{uuid.uuid4().hex[:8]}"

def elapsed_ms(start: float) -> int:
    """Milliseconds since start"""
    return round((time.perf_counter() - start) * 1000)

def shorten(text: str, limit: int = MAX_RESULT_CHARS) -> str:
    """Truncate result."""
    if len(text) <= limit:
        return text
    return text[:limit] + f"…[truncated, {len(text)} chars total]"

class Tracer:
 
    def __init__(self, traces_dir: str | Path | None = None):
        if traces_dir is None:
            traces_dir = Path(__file__).resolve().parent.parent / "traces"
        self.dir = Path(traces_dir)
        self.dir.mkdir(parents=True, exist_ok=True)

        self.run_id = _new_run_id()
        self.path = self.dir / f"{self.run_id}.jsonl"

        self._seq = 0
        self._start = time.perf_counter()
        self._ended = False

        self.model_calls = 0
        self.tokens_in = 0
        self.tokens_out = 0
        self.tool_calls = 0
        self.tool_errors = 0
        self.approvals_granted = 0
        self.approvals_denied = 0

        self.fallbacks = 0

    def run_start(self, question: str, model) -> None:
        self._write("run_start", question=question, model=model)

    def model_call(
        self,
        step: int,
        tokens_in: int | None,
        tokens_out: int | None,
        duration_ms: int,
        decision: str,
        model: str | None = None,
        tool_names: list[str] | None = None,
        error: str | None = None,
        fallbacks: list[str] | None = None,
    ) -> None:
        tokens_in = tokens_in or 0
        tokens_out = tokens_out or 0

        self.model_calls += 1
        self.tokens_in += tokens_in
        self.tokens_out += tokens_out

        event = {
            "step": step,
            "model": model,
            "tokens_in": tokens_in,
            "tokens_out": tokens_out,
            "duration_ms": duration_ms,
            "decision": decision,
        }
        if tool_names:
            event["tool_names"] = tool_names

        if fallbacks:
            self.fallbacks += 1
            event["fallbacks"] = [shorten(f, 200) for f in fallbacks]

        if error:
            event["error"] = shorten(error)
        self._write("model_call", **event)

    def tool_call(
        self,
        step: int,
        name: str,
        arguments,
        ok: bool,
        result,
        duration_ms: int,
        error: str | None = None,
    ) -> None:
        self.tool_calls += 1
        if not ok:
            self.tool_errors += 1

        event = {
            "step": step,
            "name": name,
            "arguments": arguments,
            "ok": ok,
            "result": shorten(result),
            "duration_ms": duration_ms,
        }
        if error:
            event["error"] = shorten(error)
        self._write("tool_call", **event)

    def context_trim(self, step: int, tokens_before: int, tokens_after: int, cleared: int) -> None:
        self._write("context_trim", step=step, tokens_before=tokens_before, tokens_after=tokens_after, cleared=cleared)

    def approval(self, question: str, approved: bool) -> None:
        approved = bool(approved)
        if approved:
            self.approvals_granted += 1
        else:
            self.approvals_denied += 1
        self._write("approval", question=question, approved=approved)

    def run_end(self, stop_reason: str) -> None:
        if self._ended:
            return
        self._ended = True
        self._write(
            "run_end",
            stop_reason=stop_reason,
            duration_ms=elapsed_ms(self._start),
            model_calls=self.model_calls,
            total_tokens_in=self.tokens_in,
            total_tokens_out=self.tokens_out,
            total_tokens=self.tokens_in + self.tokens_out,
            tool_calls=self.tool_calls,
            tool_errors=self.tool_errors,
            approvals_granted=self.approvals_granted,
            approvals_denied=self.approvals_denied,
            fallbacks=self.fallbacks,
        )

    def _write(self, event_type: str, **fields) -> None:
        self._seq += 1
        event = {
            "run_id": self.run_id,
            "seq": self._seq,
            "ts": _now_iso(),
            "type": event_type,
            **fields,
        }
        try:
            line = json.dumps(event, default=str, ensure_ascii=False)
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except Exception as e:
            print(f"[tracing] failed to write {event_type} event: {e}", file=sys.stderr)