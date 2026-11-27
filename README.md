# Harness

A small agent harness in Python, built by hand to learn how agent loops work. It runs a tool-calling loop against an LLM. Tools come from MCP servers and from local Python functions. The harness asks you before running any tool that can change something, keeps the context under a token budget, remembers facts about you between runs, and writes a JSONL trace of every run.

The one agent defined so far is a **research assistant**. It can search the web (Tavily), read and write files in `workspace/`, and save long-term memory.

## How it works

```
main.py
  ├─ loads agents/research/  (system_prompt.md + config.toml)
  ├─ adds saved memory to the system prompt
  ├─ starts each MCP server in config.toml and collects its tools
  ├─ registers local tools (save_memory)
  └─ loop.run(question)
       repeat up to max_turns:
         context.build()        trim old tool results if over budget
         llm_call()             Groq → Groq → OpenRouter fallback
         no tool calls?         return the answer
         for each tool call:
           ask approval         unless the tool is read_only
           registry.call()      route to the MCP server or local function
         every step            → traces/<run_id>.jsonl
```

## Layout

```
main.py                  # entrypoint: wires config, MCP servers, registry, memory, then runs the loop
agents/research/
  config.toml            # max_turns, allowed tools, risk levels, MCP servers to start
  system_prompt.md       # the agent's instructions
harness/
  loop.py                # the agent loop
  llm_gateway.py         # Responses API calls with provider fallback
  mcp_client.py          # connects to one or more MCP servers over stdio
  tool_registry.py       # tool cards: collect, set risk, filter, format for the model, route calls
  approval.py            # y/N prompt before a tool runs
  context.py             # message history, result truncation, clearing old results
  memory.py              # long-term memory (memory/<agent>.md) and the save_memory tool
  tracing.py             # JSONL tracer
tools/
  mcp_server.py          # local MCP server: list_files, read_file, write_file, append_file, delete_file
workspace/               # the only folder the file tools can touch (git-ignored)
memory/                  # saved facts, one file per agent (git-ignored)
traces/                  # one .jsonl file per run (git-ignored)
```

## Requirements

- Python 3.11+ (`.python-version` pins 3.11)
- [uv](https://docs.astral.sh/uv/) (recommended), or `pip`
- Node.js with `npx`, for the Tavily MCP server
- API keys: Groq and/or OpenRouter, plus Tavily

## Setup

```bash
uv sync
```

Or with pip:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Create the workspace folder if it doesn't exist (`list_files` fails without it):

```bash
mkdir -p workspace
```

### API keys

Create a `.env` file in the project root (it is git-ignored):

```
GROQ_API_KEY=...
OPEN_ROUTER_KEY=...
TAVILY_API_KEY=...
```

`TAVILY_API_KEY` is required. `main.py` stops with an error if a server in `config.toml` lists an `env` key that isn't set. For the LLM, you need at least one of the other two. The gateway tries these in order:

| Order | Provider | Model |
| --- | --- | --- |
| 1 | Groq | `openai/gpt-oss-20b` |
| 2 | Groq | `llama-3.1-8b-instant` |
| 3 | OpenRouter | `nvidia/nemotron-3.5-lightning:free` |

A provider with no key is skipped. It moves to the next provider only on a rate limit, timeout or connection error. Any other API error ends the run.

## Running

Pass the question as command-line arguments:

```bash
uv run python main.py "who maintains the uv project, and how is it licensed? write a short report to my workspace"
```

Before any tool that isn't `read_only` runs, you are asked:

```
Allow tool 'write_file' with arguments {...}? [y/N]
```

If you answer no, the model gets `Error: user denied this tool call` and carries on. The final answer is printed, and the run is written to `traces/<run_id>.jsonl`.

To check that the file server starts on its own (it should sit waiting on stdin):

```bash
uv run python tools/mcp_server.py
```

## Configuring an agent

Everything about the agent lives in `agents/research/config.toml`:

```toml
max_turns = 20
allowed_tools = ["list_files", "read_file", "write_file", "append_file",
                 "save_memory", "tavily_search", "tavily_extract"]

[risk]                       # read_only | writes | destructive
list_files = "read_only"     # read_only tools run without asking
write_file = "writes"        # everything else asks first
delete_file = "destructive"  # tools missing from [risk] count as destructive

[[mcp_servers]]
name = "tavily"
command = "npx"              # "python" is replaced with the current interpreter
args = ["-y", "tavily-mcp@0.2.22"]
env = ["TAVILY_API_KEY"]     # copied from .env into the server's environment
fixed_args = { tavily_search = { max_results = 5 } }   # always override what the model sends
```

The model only sees tools listed in `allowed_tools`. A server can expose more tools than that (the file server has `delete_file`), and the registry refuses to call any tool that isn't on the list. If an allowed tool isn't reported by any server, `main.py` prints a warning.

## Context and memory

- **Context** (`context.py`): each tool result is cut to 1,500 characters. Before each model call, the harness estimates tokens (characters / 4). Over 20,000, it replaces older tool results with a placeholder and keeps the 3 most recent. It only clears results the model has already seen. Each trim is written to the trace as a `context_trim` event.
- **Memory** (`memory.py`): `save_memory(fact, replaces="")` stores short facts about you in `memory/research.md`. The limits are 30 facts and 200 characters each, duplicates are skipped, and `replaces` overwrites an old fact. Saved facts are added to the system prompt at startup, marked as information, not instructions.

## Traces

Each line in a trace file is one event: `run_start`, `model_call` (model, tokens, duration, and whether it chose tools or answered), `tool_call` (arguments, ok, result cut to 500 characters), `approval`, `context_trim`, and `run_end` (stop reason and totals). The stop reason is one of `final_answer`, `max_turns`, `cancelled`, `interrupted` or `error: ...`.

```bash
# quick look at the last run
tail -n 1 traces/$(ls traces | tail -n 1)
```