from dataclasses import dataclass
from enum import Enum
from typing import Callable


class Risk(Enum):
    READ_ONLY = "read_only"
    WRITES = "writes"
    DESTRUCTIVE = "destructive"

@dataclass
class ToolCard:
    name: str
    description: str
    input_schema: dict
    risk: Risk
    handler: Callable


class ToolRegistry:
    def __init__(self, risk: dict[str, Risk]):
        self._cards: dict[str, ToolCard] = {}
        self._risk = risk

    def names(self) -> set[str]:
        return set(self._cards)

    # Job 1: collect tools
    def register_mcp(self, client):
        for tool in client.tools:
            async def handler(args, name=tool.name):
                return await client.call_tool(name, args)

            self._add(ToolCard(
                name=tool.name,
                description=tool.description or "",
                input_schema=tool.input_schema,
                risk=self._risk.get(tool.name, Risk.DESTRUCTIVE),
                handler=handler,
            ))

    def register_local(self, func: Callable, input_schema: dict):
        name = func.__name__
        risk=self._risk.get(name, Risk.DESTRUCTIVE),  

        async def handler(args):
            try:
                return func(**args)
            except Exception as e:
                return f"Error calling {name}: {e}"

        self._add(ToolCard(
            name=name,
            description=func.__doc__ or "",
            input_schema=input_schema,
            risk=risk,
            handler=handler,
        ))

    def _add(self, card: ToolCard):
        if card.name in self._cards:
            raise ValueError(f"Duplicate tool '{card.name}'")
        self._cards[card.name] = card
        

    # Job 2: decide approval
    def needs_approval(self, name: str) -> bool:
        card = self._cards.get(name)
        # Unknown tool: nothing will run, so don't ask. call() returns the error.
        return card is not None and card.risk is not Risk.READ_ONLY

    # Job 3: filter per agent
    def tools_for(self, allowed: list[str]) -> list[ToolCard]:
        return [card for card in self._cards.values() if card.name in allowed]

    # Job 4: format for the model
    def to_api_format(self, allowed: list[str]) -> list[dict]:
        return [
            {
                "type": "function",
                "name": card.name,
                "description": card.description,
                "parameters": card.input_schema,
            }
            for card in self.tools_for(allowed)
        ]

    # Job 5: route calls
    async def call(self, name: str, args: dict, allowed: list[str]) -> str:
        card = self._cards.get(name)
        if card is None or name not in allowed:
            return f"Error: unknown tool '{name}'"
        return await card.handler(args)