from contextlib import AsyncExitStack
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

class MCPClient:
    def __init__(self):
        self._stack = AsyncExitStack()
        self.tool_to_session: dict[str, ClientSession] = {}
        self.tools: list = []
        self.fixed_args: dict[str, dict] = {}

    async def connect(self, command: str, args: list[str], env: dict[str, str] | None = None, cwd: str | None = None, fixed_args: dict[str, dict] | None = None):
        params = StdioServerParameters(command=command, args=args, env=env, cwd=cwd)
        read, write = await self._stack.enter_async_context(stdio_client(params))
        session = await self._stack.enter_async_context(ClientSession(read, write))
        await session.initialize()

        for tool in (await session.list_tools()).tools:
            if tool.name in self.tool_to_session:
                raise ValueError(f"Two servers expose the tool '{tool.name}'")
            self.tool_to_session[tool.name] = session
            self.tools.append(tool)
        self.fixed_args.update(fixed_args or {})

    async def call_tool(self, name: str, args: dict) -> str:
        session = self.tool_to_session.get(name)
        if session is None:
            return f"Error: unknown tool '{name}'"
        try:
            args = {**args, **self.fixed_args.get(name, {})} 
            result = await session.call_tool(name, args)
        except Exception as e:
            return f"Error calling {name}: {e}"
        text = "\n".join(c.text for c in result.content if c.type == "text")
        return f"Error: {text}" if result.is_error else text

    async def close(self):
        await self._stack.aclose()

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        await self.close()
