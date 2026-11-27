# Harness

A small agent harness in Python. It runs a tool-calling loop against an LLM, with tools served over MCP, a human approval step before each tool call, and JSONL tracing of each run.

> **Status: work in progress. `loop.py` does not run end-to-end yet.** See [Known issues](#known-issues-blocking-a-full-run).

## Layout

```
harness/
  loop.py          # entrypoint: agent loop (LLM call -> tool calls -> repeat)
  llm_gateway.py   # LLM calls with provider fallback (Groq -> Gemini -> Claude)
  mcp_client.py    # connects to an MCP server over stdio and exposes its tools
  approval.py      # asks the user y/N before running a tool
  tracing.py       # writes one JSONL trace file per run to traces/
  system_message.md, context.py, memory.py, tool_registry.py   # empty placeholders
tools/
  mcp_server.py    # MCP server: list_files, read_file, write_file, delete_file
workspace/         # the only directory the file tools operate on
traces/            # run traces (created by the tracer)
evals/             # empty
```

## Requirements

- Python 3.11+ (`.python-version` pins 3.11)
- [uv](https://docs.astral.sh/uv/) (recommended), or plain `pip`
- At least one API key (see below)

## Setup

With uv:

```powershell
uv sync
```

Or with pip:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### API keys

Create a `.env` file in the project root:

```
GROQ_API_KEY=...
GEMINI_API_KEY=...
CLAUDE_API_KEY=...
```

`llm_gateway.py` tries the providers in this order and falls back to the next one on an API error. A provider with no key is skipped. You only need one key.

| Order | Provider | Model |
| --- | --- | --- |
| 1 | Groq | `openai/gpt-oss-20b` |
| 2 | Gemini | `gemini-3.5-flash-lite` |
| 3 | Anthropic | `claude-haiku-5-5` |

**Do not commit `.env`.** It is currently not listed in `.gitignore`.

## Running

Start the agent from the project root:

```powershell
uv run python harness/loop.py
# or, with the venv activated:
python harness/loop.py
```

`loop.py` starts the MCP server in `tools/mcp_server.py` as a subprocess, sends one hardcoded prompt (`"HEY how many files are in my workspace?"`, set in `main()`), and prints the answer. Before each tool call, the harness asks `Allow tool '<name>' with arguments {...}? [y/N]`. Run traces are written to `traces/<run_id>.jsonl`.

To check that the tool server starts on its own (it should sit waiting on stdin):

```powershell
uv run python tools/mcp_server.py
```

## Known issues (blocking a full run)

Running `python harness/loop.py` currently crashes with `MCPError: Connection closed`. These are the problems found, roughly in the order you would hit them:

1. **Wrong server path** (`loop.py`, `main()`): it builds `Path(__file__).parent / "tools/mcp_server.py"`, which resolves to `harness/tools/mcp_server.py`. That file does not exist. The server is at `tools/mcp_server.py` in the project root, so the path needs `.parent.parent`. This causes the `Connection closed` crash.
2. **`Tracer` never sets `self.dir`** (`tracing.py`): `__init__` uses `self.dir` but never assigns it, and the `traces_dir` it computes is unused. Creating a `Tracer` raises `AttributeError`.
3. **`question` is undefined** (`loop.py`, `run()`): `tracer.run_start(question=question, ...)` refers to a variable that doesn't exist.
4. **Provider unpacking mismatch** (`loop.py`): `for _url, model in llm_gateway.providers` unpacks 2 values, but each provider is a 3-tuple `(url, model, key)`.
5. **Tools are never sent to the model**: `llm_call(...)` is called without `tools=`, and `SYSTEM_PROMPT` is an empty string (`system_message.md` is empty and never read). `MCPClient.tools` uses the Chat Completions format (`{"function": {...}}`), but `llm_gateway` calls the Responses API, which expects a flat format.
6. **Approval is bypassed**: `ask_approval` is `async`, but `loop.py` calls it without `await`. A coroutine object is always truthy, so every tool call, including `delete_file`, runs without asking.
7. **Provider compatibility is untested**: the gateway uses `client.responses.create` against each provider's OpenAI-compatible endpoint. Anthropic's compatibility endpoint does not support the Responses API, and `CLAUDE_API_KEY` is not in the current `.env`. Check each provider before relying on the fallback.

Also worth knowing: the file tools in `tools/mcp_server.py` do not stop paths like `../` from escaping `workspace/`, so keep the approval step working before pointing this at anything real.
