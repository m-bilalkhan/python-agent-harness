import os
import sys
from dotenv import load_dotenv
from openai import AsyncOpenAI, BadRequestError, APIConnectionError, APITimeoutError, RateLimitError, APIStatusError

load_dotenv()

providers = [
  ("https://api.groq.com/openai/v1", "openai/gpt-oss-20b", os.environ.get("GROQ_API_KEY")),
  ("https://openrouter.ai/api/v1", "nvidia/nemotron-3.5-lightning:free", os.environ.get("OPEN_ROUTER_KEY")),
  ("https://api.anthropic.com/v1", "anthropic/claude-haiku-5-5", os.environ.get("ANTHROPIC_API_KEY")),
]

_clients = {}

for url, model, key in providers:
    if key:
        _clients[url] = AsyncOpenAI(
            base_url=url,
            api_key=key,
            timeout=30,
            max_retries=2
        )

async def llm_call(messages: list[str], system_message: str, tools=None):
    errors = []
    for url, model, key in providers:
        if not key:
            errors.append(f"{model}: missing key")
            continue

        for attempt in range(2):
            try:
                print(f"[llm] calling {model} (attempt {attempt+1}/2)", file=sys.stderr)
                kwargs = {"model": model, "instructions": system_message, "input": messages}
                if tools:
                    kwargs["tools"] = tools
                response = await _clients[url].responses.create(**kwargs)
                return response, errors
            except BadRequestError as e:
                body = e.body if isinstance(e.body, dict) else {}
                if body.get("code") != "tool_use_failed":
                    raise
                errors.append(f"{model}: bad tool call: {body.get('failed_generation')}")
                print(f"[llm] {model} bad tool call, retrying: {body.get('failed_generation')}", file=sys.stderr)
            except (RateLimitError, APITimeoutError, APIConnectionError) as e:
                errors.append(f"{model}: {type(e).__name__}: {e}")
                print(f"[llm] {model} failed ({type(e).__name__}), trying next provider", file=sys.stderr)
            except APIStatusError as e:
                if e.status_code != 413:
                    raise
                errors.append(f"{model}: request too large")
                print(f"[llm] {model} request too large, trying next provider", file=sys.stderr)
                break
    raise RuntimeError("All providers failed: " + "; ".join(errors))

# print(response.usage.completion_tokens)
#         print(response.usage.prompt_tokens)
#         print(response.usage.total_tokens)