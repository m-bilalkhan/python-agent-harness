import json

MAX_RESULT_CHARS = 10000
TOKEN_BUDGET = 20000
KEEP_RECENT_RESULTS = 3
CLEARED = "[older tool result removed to save space]"


class Context:
    def __init__(self, system_prompt: str, question: str,
                 token_budget: int = TOKEN_BUDGET,
                 keep_recent: int = KEEP_RECENT_RESULTS,
                 max_result_chars: int = MAX_RESULT_CHARS):
        self.system_prompt = system_prompt
        self.messages: list[dict] = [{"role": "user", "content": question}]
        self.token_budget = token_budget
        self.keep_recent = keep_recent
        self.max_result_chars = max_result_chars
        self._sent = 0

    def add_tool_call(self, call):
        self.messages.append({
            "type": "function_call",
            "call_id": call.call_id,
            "name": call.name,
            "arguments": call.arguments,
        })

    def add_tool_result(self, call_id: str, output: str):
        if len(output) > self.max_result_chars:
            note = f"\n[cut: showing the first {self.max_result_chars} of {len(output)} characters]"
            output = output[:self.max_result_chars] + note

        self.messages.append({
            "type": "function_call_output",
            "call_id": call_id,
            "output": output,
        })

    def estimate_tokens(self) -> int:
        return (len(self.system_prompt) + len(json.dumps(self.messages))) // 4 #avg charachter per token

    # Replace old results with placeholder to avoid hallucination 
    def _clear_old_results(self) -> int:
        results = [i for i, m in enumerate(self.messages)
                   if m.get("type") == "function_call_output"]
        old = results[:-self.keep_recent] if self.keep_recent else results

        cleared = 0
        for i in old:
            if i >= self._sent:
                continue  # the model hasn't seen this
            if len(self.messages[i]["output"]) <= len(CLEARED):
                continue  # already tiny, or already cleared
            
            self.messages[i]["output"] = CLEARED
            cleared += 1
        return cleared

    # Call before every model call - so it estimates token and adjust context window
    def build(self) -> tuple[list[dict], dict | None]:
        trim = None
        before = self.estimate_tokens()
        if before > self.token_budget:
            cleared = self._clear_old_results()
            if cleared:
                trim = {"tokens_before": before,
                        "tokens_after": self.estimate_tokens(),
                        "cleared": cleared}
        self._sent = len(self.messages)
        return self.messages, trim