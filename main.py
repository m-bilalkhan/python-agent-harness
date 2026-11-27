import asyncio
import sys
import tomllib
from pathlib import Path

from harness.loop import run
from harness.mcp_client import MCPClient
from harness.tool_registry import ToolRegistry
from harness.tracing import Tracer
from harness.memory import Memory, SAVE_MEMORY_SCHEMA


ROOT = Path(__file__).resolve().parent
AGENT_DIR = ROOT / "agents" / "research"


async def main():
    system_prompt = (AGENT_DIR / "system_prompt.md").read_text(encoding="utf-8")
    with open(AGENT_DIR / "config.toml", "rb") as f:
        config = tomllib.load(f)

    memory = Memory("research")
    system_prompt = f"{system_prompt}\n\n{memory.inject_memory_via_prompt()}".strip()
    question = " ".join(sys.argv[1:])
    # question = "HEY how many files are in my workspace?"

    async with MCPClient() as mcp:
        server = ROOT / "tools" / "mcp_server.py"
        await mcp.connect(sys.executable, [str(server)])

        registry = ToolRegistry()
        registry.register_mcp(mcp)
        registry.register_local(memory.save_memory, SAVE_MEMORY_SCHEMA)


        print(await run(
            question,
            system_prompt,
            registry,
            Tracer(),
            allowed_tools=config["allowed_tools"],
            max_turns=config["max_turns"],
        ))


if __name__ == "__main__":
    asyncio.run(main())