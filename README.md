# Python Agent Harness

An agent harness written from scratch in Python, with no agent framework. It runs a tool-calling loop against an LLM, gets its tools from MCP servers, asks a human before any tool that can change something, keeps the context under a token budget, remembers facts about the user between runs, and writes a JSONL trace of every step.

The harness is shown through one agent: a **research assistant** that searches the web with Tavily, reads the best pages, keeps notes, and writes a report with numbered citations to `workspace/report.md`.

I built it to understand what frameworks like LangGraph do under the hood: the loop, tool routing, approval, context management, memory and tracing.

## Example

```bash
uv run python main.py "When was Python 3.0 released, and what were two major changes that broke compatibility with Python 2?"
```

The agent splits the question into sub-questions, searches, reads the pages, writes notes, and produces a report like this one ([full report](examples/q1/report.md), [notes](examples/q1/notes.md), [trace](examples/q1/20261209T114144Z-b281219f.jsonl)):

> Python 3.0 was released on **December 3, 2008** [1]. Two major changes that broke backward compatibility with Python 2 were the replacement of the `print` statement with a `print()` function [2] and the change of the `/` operator to always perform true division (PEP 238) [3].

Five complete runs, with their reports, notes and traces, are in [`examples/`](examples/).

## How it works

```
main.py
  ├─ loads agents/research/  (system_prompt.md + config.toml)
  ├─ adds saved memory to the system prompt
  ├─ starts each MCP server in config.toml and collects its tools
  ├─ registers local tools (save_memory)
  └─ loop.run(question)
       repeat up to max_turns:
         context.build()        clear old tool results if over budget
         llm_call()             Groq → OpenRouter fallback
         no tool calls?         return the answer
         for each tool call:
           ask approval         unless the tool is read_only
           registry.call()      route to the MCP server or local function
         every step            → traces/<run_id>.jsonl
```

The research agent follows a fixed process from its system prompt: **plan** 2–4 sub-questions → **search** → **read** the 1–2 best pages per sub-question → **take notes** with source URLs in `notes.md` → **write** `report.md` (Summary, Findings, Disagreements and gaps, Sources) → **reply** in at most 5 sentences.

## Results: manual spot check

Five questions, one run each, checked by hand against answer keys from official sources. Each question tests something different. Numbers come from each run's trace.

| # | Question type | Answer | Sources cited | Read in full | Followed process | Model calls (gpt-oss / Nemotron) | Tokens | Time |
|---|---|---|---|---|---|---|---|---|
| [1](examples/q1/) | Simple fact (Python 3.0) | ✅ | 2 | 2 | ✅ | 18 (13 / 5) | 135k | 10m 47s |
| [2](examples/q2/) | Comparison on 3 points (SQLite vs PostgreSQL) | ✅ | 6 | 0 | ❌ no pages read, notes empty | 8 (1 / 7) | 63k | 15m 11s |
| [3](examples/q3/) | Exact numbers (Pakistan 2023 census) | ✅ | 4 | 2 | ⚠️ no official source, notes without URLs | 7 (2 / 5) | 44k | 2m 47s |
| [4](examples/q4/) | Conflicting sources (Mount Everest height) | ✅ | 1 | 1 | ⚠️ whole report from one source | 9 (4 / 5) | 90k | 2m 30s |
| [5](examples/q5/) | False premise ("when did Google buy the PSF?") | ✅ premise rejected | 10 | 0 | ❌ no pages read | 8 (5 / 3) | 60k | 2m 50s |

**Result:** 5/5 answers correct, including the trap question. But only **5 of 23 cited sources were actually read** with `tavily_extract`. The rest were cited from search-result snippets, which the agent's own rules forbid. Average: **78k tokens** per question.

Answers were checked on the key facts in each answer key. Extra details in the reports were not all verified. For example, Q5's sponsorship amounts are not stated in the official PSF announcement.

### What went wrong, and why

- **The fallback model did half the work.** On Groq's free tier, `gpt-oss-20b` hit two limits: "request too large" once the context passed the per-minute token limit, and the daily token limit. The harness then switched to `nemotron-3.5-lightning` (free, on OpenRouter). That happened on 25 of 50 model calls, and Nemotron wrote the report in all five runs.
- **Process discipline depended on the model.** In Q1, where `gpt-oss-20b` did most steps, the agent read every page it cited. In Q2 and Q5, the runs that ended up on Nemotron, no page was read and the report was written straight from search snippets. The answers were still right, but the evidence was weaker than the citations suggest.
- **Source quality:** Q3 cited Wikipedia, Grokipedia and an MCQ quiz site instead of the Pakistan Bureau of Statistics. Q4 used Wikipedia for every claim.
- **Time:** Q1 and Q2 took 11–15 minutes, mostly waiting on rate-limit retries. The gateway retries a rate-limited model before moving to the next one.
- **The trace can't fully prove citations.** Tool results are cut to 500 characters in the trace, so I can confirm which pages were *read*, but not that every snippet-cited URL appeared in the search results. None of them looked invented.

### What I'd change next

1. **Citation guard in the harness:** after the report is written, compare its Sources against the URLs passed to `tavily_extract` in the trace, and send the agent back to read any it skipped.
2. **One model per eval:** wait and retry on rate limits instead of switching models mid-run, so results measure one model.
3. **Log every URL a search returns** in the trace, so citations can be checked automatically.
4. **Prefer official sources:** a short list of preferred domains per topic (e.g. statistics offices, project docs).
5. **Automated eval suite:** answer-key scoring, the citation check from (1), and several runs per question.

## Design decisions

- **No framework.** Every part is visible and small enough to explain: the loop is 90 lines, and the whole harness is about 600 lines of Python.
- **Tools come over MCP.** File tools run in their own MCP server (`tools/mcp_server.py`) and Tavily is a second server. Adding a tool server means editing `config.toml`, not the harness.
- **Approval by risk level.** Each tool has a risk level in the agent's config. `read_only` tools run straight away, everything else asks `y/N`, and tools missing from the config count as `destructive`.
- **The agent only sees its allowed tools.** The file server also has `delete_file`, but the research agent isn't given it, and the registry refuses to call any tool outside the allowed list.
- **`fixed_args` for cost control.** The config can force arguments the model can't override, e.g. `max_results = 5` on every search.
- **File tools are locked to `workspace/`.** Paths are resolved and checked, so `../.env` is refused.
- **Notes as working memory.** Old tool results are cleared to save tokens, so the agent writes findings to `notes.md` as it goes and reads them back for the report.
- **Long-term memory is small and guarded.** Short facts about the user only, never content from web pages or files (to avoid memory poisoning). Saving needs approval and the memory goes into the prompt marked as information, not instructions.
- **Everything is traced.** Every model call, tool call, approval, context trim and provider fallback is a line in a JSONL file, with tokens and timings. The results above come straight from these files.

## Layout

```
main.py                  # entrypoint: wires config, MCP servers, registry, memory, then runs the loop
agents/research/
  config.toml            # max_turns, allowed tools, risk levels, MCP servers to start
  system_prompt.md       # research process, citation rules, report format, memory rules
harness/
  loop.py                # the agent loop
  llm_gateway.py         # Responses API calls with provider fallback and retries
  mcp_client.py          # connects to one or more MCP servers over stdio
  tool_registry.py       # tool cards: collect, set risk, filter, format for the model, route calls
  approval.py            # y/N prompt before a tool runs
  context.py             # message history, result truncation, clearing old results
  memory.py              # long-term memory (memory/<agent>.md) and the save_memory tool
  tracing.py             # JSONL tracer
tools/
  mcp_server.py          # local MCP server: list_files, read_file, write_file, append_file, delete_file
examples/                # five research runs: report, notes and trace for each
workspace/               # the only folder the file tools can touch (git-ignored, created on start)
memory/                  # saved facts, one file per agent (git-ignored)
traces/                  # one .jsonl file per run (git-ignored)
```

## Setup

Requirements: Python 3.11+, [uv](https://docs.astral.sh/uv/) (or `pip`), and Node.js with `npx` for the Tavily MCP server.

```bash
uv sync
```

Or with pip:

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create a `.env` file in the project root (it is git-ignored):

```
GROQ_API_KEY=...
OPEN_ROUTER_KEY=...
TAVILY_API_KEY=...
```

`TAVILY_API_KEY` is required: `main.py` stops with an error if a server in `config.toml` lists an `env` key that isn't set. For the LLM you need at least one of the other two. The gateway tries them in order:

| Order | Provider | Model |
| --- | --- | --- |
| 1 | Groq | `openai/gpt-oss-20b` |
| 2 | OpenRouter | `nvidia/nemotron-3.5-lightning:free` |

A provider with no key is skipped. After a rate limit, timeout, connection error or malformed tool call, the gateway tries the same model once more, then moves to the next provider. On "request too large" it moves on at once. Any other API error ends the run.

## Running

```bash
uv run python main.py "your research question"
```

Before any tool that isn't `read_only` runs, you are asked:

```
Allow tool 'write_file' with arguments {...}? [y/N]
```

If you answer no, the model gets `Error: user denied this tool call` and carries on. The final answer is printed, the report is in `workspace/report.md`, and the run is written to `traces/<run_id>.jsonl`.

## Configuring an agent

Everything about the agent lives in `agents/research/config.toml`:

```toml
max_turns = 50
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

If an allowed tool isn't reported by any server, `main.py` prints a warning.

## Context, memory and traces

- **Context** (`context.py`): each tool result is cut to 10,000 characters. Before each model call the harness estimates tokens (characters / 4). Over 20,000, it replaces older tool results with a placeholder and keeps the 5 most recent. It only clears results the model has already seen, and each trim is written to the trace as a `context_trim` event.
- **Memory** (`memory.py`): `save_memory(fact, replaces="")` stores short facts about the user in `memory/research.md`. The limits are 30 facts and 200 characters each, duplicates are skipped, and `replaces` overwrites an old fact. Saved facts are added to the system prompt at startup.
- **Traces** (`tracing.py`): each line is one event: `run_start`, `model_call` (model, tokens, duration, decision, any fallbacks), `tool_call` (arguments, ok, result cut to 500 characters), `approval`, `context_trim`, and `run_end` (stop reason and totals). The stop reason is one of `final_answer`, `max_turns`, `cancelled`, `interrupted` or `error: ...`.

## Limitations

- Five questions with one run each is a spot check, not a benchmark.
- Tokens are estimated from character counts, not counted with a tokenizer.
- Free-tier models and limits: results change with whichever model ends up answering (see Results).
- One agent and one user at a time, run from the command line. Approval is a terminal prompt.