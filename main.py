import asyncio
import sys
import os
import tomllib
from pathlib import Path

from dotenv import load_dotenv

from harness.loop import run
from harness.mcp_client import MCPClient
from harness.tool_registry import ToolRegistry, Risk
from harness.tracing import Tracer
from harness.memory import Memory, SAVE_MEMORY_SCHEMA


ROOT = Path(__file__).resolve().parent
AGENT_DIR = ROOT / "agents" / "research"

async def connect_servers(mcp: MCPClient, servers: list[dict]):
    for server in servers:
        command = sys.executable if server["command"] == "python" else server["command"]

        env = {}
        for key in server.get("env", []):
            value = os.environ.get(key)
            if not value:
                raise SystemExit(f"MCP server '{server['name']}' needs {key} in .env")
            env[key] = value

        await mcp.connect(
            command,
            server.get("args", []),
            env=env,
            cwd=str(ROOT),
            fixed_args=server.get("fixed_args", {}),
        )

async def main():
    load_dotenv(ROOT / ".env")
    system_prompt = (AGENT_DIR / "system_prompt.md").read_text(encoding="utf-8")
    with open(AGENT_DIR / "config.toml", "rb") as f:
        config = tomllib.load(f)

    memory = Memory("research")
    system_prompt = f"{system_prompt}\n\n{memory.inject_memory_via_prompt()}".strip()
    question = " ".join(sys.argv[1:])

    risk = {name: Risk(level) for name, level in config.get("risk", {}).items()}

    ## Make sure the notes.md doesn't exists in the workspace
    file_path = Path(__file__).resolve() / "harness" / "workspace" / "notes.md"
    if file_path.exists():
        file_path.unlink()

    async with MCPClient() as mcp:
        await connect_servers(mcp, config["mcp_servers"])

        registry = ToolRegistry(risk)
        registry.register_mcp(mcp)
        registry.register_local(memory.save_memory, SAVE_MEMORY_SCHEMA)

        missing = set(config["allowed_tools"]) - registry.names()
        if missing:
            print(f"Warning: allowed tools not reported by any server: {sorted(missing)}",file=sys.stderr)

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