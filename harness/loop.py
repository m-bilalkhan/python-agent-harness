import asyncio, json, time
from harness import llm_gateway
from harness.tracing import Tracer, elapsed_ms
from harness.approval import ask_approval
from harness.tool_registry import ToolRegistry
from harness.context import Context

async def run(message: str, system_prompt: str, registry: ToolRegistry, tracer: Tracer, allowed_tools: list[str], cancel_event: asyncio.Event | None = None, max_turns: int = 20) -> str:
    providers = [model for _url, model, key in llm_gateway.providers]
    tracer.run_start(question=message, model=providers)
    stop_reason = "unknown"

    try:
        context = Context(system_prompt, message)
        for turn in range(max_turns):
            if cancel_event and cancel_event.is_set():
                stop_reason = "cancelled"
                return "Execution cancelled by user."
    
            ##LLM Call
            messages, trim = context.build()
            if trim:
                tracer.context_trim(step=turn, **trim)
            start = time.perf_counter()
            try:
                api_tools = registry.to_api_format(allowed_tools)
                print("Number of tools:", len(api_tools))

                for tool in api_tools:
                    print(
                        f"Tool: {tool['name']}, "
                        f"Description length: {len(tool.get('description', ''))}"
                    )                

                print("Messages:", len(messages))
                print("System prompt length:", len(system_prompt))
                response, fallbacks = await llm_gateway.llm_call(messages=messages, system_message=system_prompt, tools=registry.to_api_format(allowed_tools))
            except Exception as e:
                tracer.model_call(step=turn, tokens_in=0, tokens_out=0,duration_ms=elapsed_ms(start), decision="error", error=f"{type(e).__name__}: {e}")
                raise

            function_calls = [item for item in response.output if item.type == "function_call"]
            usage = response.usage
            
            tracer.model_call(
                step=turn,
                tokens_in=getattr(usage, "input_tokens", 0),
                tokens_out=getattr(usage, "output_tokens", 0),
                duration_ms=elapsed_ms(start),
                decision="tool_calls" if function_calls else "final_answer",
                model=response.model,
                tool_names=[c.name for c in function_calls],
                fallbacks=fallbacks,
            )

            if not function_calls:
                stop_reason = "final_answer"
                return response.output_text

            
            ##Calling Tools
            for call in function_calls:
                start = time.perf_counter()
                tool_call_id = call.call_id
                tool_name = call.name
                context.add_tool_call(call)
                try:
                    tool_args = json.loads(call.arguments or "{}")
                except json.JSONDecodeError as e:
                    result = f"Error: invalid JSON arguments: {e}"
                    tracer.tool_call(step=turn, name=call.name, arguments=call.arguments,
                                     ok=False, result=result, duration_ms=elapsed_ms(start), error=str(e))
                    context.add_tool_result(tool_call_id, result)
                    continue

                ## Human Approval
                if tool_name in allowed_tools and registry.needs_approval(tool_name) and not await ask_approval(tool_name, tool_args, tracer):
                    result = "Error: user denied this tool call"
                    tracer.tool_call(step=turn, name=tool_name, arguments=tool_args, ok=False,
                        result=result, duration_ms=elapsed_ms(start), error="denied")
                    context.add_tool_result(tool_call_id, result)
                    continue

                result = await registry.call(tool_name, tool_args, allowed_tools)
                ok = not result.startswith("Error")
                tracer.tool_call(step=turn, name=tool_name, arguments=tool_args, ok=ok,
                                 result=result, duration_ms=elapsed_ms(start),
                                 error=None if ok else result)
                context.add_tool_result(tool_call_id, result)

        stop_reason = "max_turns"
        return "Stopped: reached max_turns without a final answer."
    
    except (KeyboardInterrupt, asyncio.CancelledError):
        stop_reason = "interrupted"
        raise
    except Exception as e:
        stop_reason = f"error: {type(e).__name__}"
        raise
    finally:
        tracer.run_end(stop_reason)