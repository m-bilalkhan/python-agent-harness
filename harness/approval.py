import asyncio

async def ask_approval(tool_name: str, args: dict, tracer) -> bool:
    question = f"Allow tool '{tool_name}' with arguments {args}?"
    answer = await asyncio.to_thread(input, question + " [y/N] ")
    approved = answer.strip().lower() in ("y", "yes")
    tracer.approval(question=question, approved=approved)
    return approved