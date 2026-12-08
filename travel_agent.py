"""Coordinator Agent, Critic Agent, and Budget Re-Planning workflow via MCP."""

from __future__ import annotations

import asyncio
import json
import time
import warnings
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

from langchain.agents import create_agent
from langchain_core._api import LangChainBetaWarning
from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from google.genai.errors import APIError
from pydantic import BaseModel, Field

warnings.filterwarnings("ignore", category=LangChainBetaWarning)

from langchain.mcp import MCPAdapter  # noqa: E402

from config import (  # noqa: E402
    DEFAULT_MODEL,
    MCP_SERVER_SPECS,
    build_mcp_config,
    get_google_api_key,
)

GEMINI_MAX_ATTEMPTS = 2


@dataclass
class ToolCallRecord:
    """Captured record of a single MCP tool execution."""

    round_num: int
    server_name: str
    tool_name: str
    args: dict[str, Any]
    output: str
    duration_ms: int


class CriticVerdict(BaseModel):
    """Structured itinerary validation produced by the Critic Agent."""

    approved: bool = Field(
        description="True only if itinerary is complete, weather-aware, accurate, and within any budget limit."
    )
    budget_within_limit: bool = Field(
        description="True if within max_budget (or if no max_budget was requested)."
    )
    estimated_total_in_currency: float | None = Field(
        default=None,
        description="Total estimated cost extracted from the plan in the requested currency.",
    )
    currency: str = Field(
        default="USD",
        description="3-letter currency code of estimated_total_in_currency.",
    )
    weather_aligned: bool = Field(
        description="True if planned outdoor/indoor activities match the weather data."
    )
    issues: list[str] = Field(
        default_factory=list,
        description="Specific factual, budget, or weather problems found in the draft.",
    )
    revision_instructions: str = Field(
        default="",
        description="Actionable instructions for the Coordinator Agent to fix any issues.",
    )
    summary: str = Field(
        description="One-sentence overall assessment of the itinerary."
    )


@dataclass
class TravelPlanResult:
    """Final output and execution trace of a travel planning run."""

    final_plan: str
    tool_calls: list[ToolCallRecord] = field(default_factory=list)
    critic_reviews: list[CriticVerdict] = field(default_factory=list)
    revisions_used: int = 0
    transport_mode: str = "stdio"
    connected_servers: list[str] = field(default_factory=list)
    elapsed_seconds: float = 0.0
    model_name: str = DEFAULT_MODEL


EventCallback = Callable[[dict[str, Any]], None]


def format_agent_error(exc: Exception) -> str:
    """Return a concise, actionable message for known Gemini availability errors."""
    current: BaseException | None = exc
    while current is not None:
        if isinstance(current, APIError) and current.code == 503:
            return (
                "Google Gemini is temporarily unavailable (HTTP 503). "
                f"The request was attempted at most {GEMINI_MAX_ATTEMPTS} times "
                f"(one retry). Wait a moment and try again; no model was changed."
            )
        current = current.__cause__ or current.__context__
    return f"Agent error: {exc}"


def extract_text(content: Any) -> str:
    """Normalize LangChain / Gemini message content into clean plain text."""
    if content is None:
        return ""
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                if "text" in item and isinstance(item["text"], str):
                    parts.append(item["text"])
                elif "content" in item and isinstance(item["content"], str):
                    parts.append(item["content"])
        return "\n".join(p for p in parts if p).strip()
    return str(content).strip()


def _split_server_and_tool(prefixed_name: str) -> tuple[str, str]:
    for server_name in MCP_SERVER_SPECS:
        prefix = f"{server_name}_"
        if prefixed_name.startswith(prefix):
            return server_name, prefixed_name[len(prefix) :]
    return "mcp-server", prefixed_name


def _build_coordinator_prompt(
    preferred_currency: str,
    max_budget: float | None,
) -> str:
    budget_clause = (
        f"Enforce a strict maximum total budget of {max_budget:,.2f} {preferred_currency}. "
        f"If standard pricing exceeds {max_budget:,.2f} {preferred_currency}, lower the travel_style "
        "to 'budget', select free or lower-cost activities, and recalculate exact totals."
        if max_budget is not None and max_budget > 0
        else "No strict maximum budget ceiling was set, so provide a realistic itemized estimate."
    )
    return (
        "You are an autonomous Agentic Travel Planning Coordinator connected to external MCP servers.\n"
        "You MUST gather facts by calling the available MCP tools instead of guessing numbers or attractions:\n"
        "1. Destination Search (`search_destination`): discover attractions, landmarks, indoor/outdoor options, and ticket prices.\n"
        "2. Weather (`get_weather_forecast`): check expected weather for the destination/dates and adapt outdoor vs. indoor activities accordingly.\n"
        "3. Budget Calculator (`estimate_budget`): estimate itemized costs in USD (`budget`, `standard`, or `luxury`).\n"
        f"4. Currency Converter (`convert_currency`): convert USD totals into {preferred_currency} when {preferred_currency} != USD (or when requested).\n"
        "5. Calculator (`calculate`, `sum_expenses`): compute exact sums, daily averages, or remaining budget instead of doing mental math.\n\n"
        f"Preferred currency: {preferred_currency}.\n"
        f"Budget constraint: {budget_clause}\n\n"
        "Output format:\n"
        "- Weather & planning assumptions\n"
        "- Day-by-day itinerary tailored to weather and budget\n"
        f"- Itemized budget table in USD and {preferred_currency}\n"
        "- Practical cost/logistics tips"
    )


def _format_tool_evidence(records: list[ToolCallRecord]) -> str:
    if not records:
        return "No MCP tools were invoked."
    lines: list[str] = []
    for idx, rec in enumerate(records, start=1):
        lines.append(
            f"{idx}. [{rec.server_name}] {rec.tool_name}({json.dumps(rec.args)}) -> {rec.output}"
        )
    return "\n".join(lines)


async def _run_coordinator_round(
    agent: Any,
    messages: list[dict[str, str]],
    round_num: int,
    on_event: EventCallback | None = None,
) -> tuple[str, list[ToolCallRecord]]:
    pending_calls: dict[str, tuple[str, str, dict[str, Any], float]] = {}
    round_records: list[ToolCallRecord] = []
    final_text = ""

    async for chunk in agent.astream({"messages": messages}, stream_mode="updates"):
        if not isinstance(chunk, dict):
            continue
        for update in chunk.values():
            if not isinstance(update, dict):
                continue
            chunk_messages = update.get("messages") or []
            for msg in chunk_messages:
                if isinstance(msg, AIMessage):
                    if msg.tool_calls:
                        for tc in msg.tool_calls:
                            call_id = str(tc.get("id") or f"{tc.get('name')}_{len(pending_calls)}")
                            raw_name = str(tc.get("name") or "unknown_tool")
                            server_name, tool_name = _split_server_and_tool(raw_name)
                            args = tc.get("args") or {}
                            if not isinstance(args, dict):
                                args = {"input": args}
                            pending_calls[call_id] = (
                                server_name,
                                tool_name,
                                args,
                                time.perf_counter(),
                            )
                            if on_event:
                                on_event(
                                    {
                                        "type": "tool_start",
                                        "round": round_num,
                                        "server": server_name,
                                        "tool": tool_name,
                                        "args": args,
                                    }
                                )
                    else:
                        text = extract_text(msg.content)
                        if text:
                            final_text = text
                elif isinstance(msg, ToolMessage):
                    call_id = str(getattr(msg, "tool_call_id", ""))
                    if call_id in pending_calls:
                        server_name, tool_name, args, t0 = pending_calls.pop(call_id)
                        duration_ms = int((time.perf_counter() - t0) * 1000)
                    else:
                        server_name, tool_name = _split_server_and_tool(str(msg.name or "tool"))
                        args = {}
                        duration_ms = 0
                    output = extract_text(msg.content)
                    record = ToolCallRecord(
                        round_num=round_num,
                        server_name=server_name,
                        tool_name=tool_name,
                        args=args,
                        output=output,
                        duration_ms=duration_ms,
                    )
                    round_records.append(record)
                    if on_event:
                        on_event(
                            {
                                "type": "tool_end",
                                "round": round_num,
                                "record": record,
                            }
                        )
                elif isinstance(msg, BaseMessage):
                    text = extract_text(msg.content)
                    if text and msg.type == "ai":
                        final_text = text

    return final_text, round_records


async def _run_critic(
    llm: ChatGoogleGenerativeAI,
    user_request: str,
    draft_plan: str,
    tool_records: list[ToolCallRecord],
    preferred_currency: str,
    max_budget: float | None,
) -> CriticVerdict:
    critic_llm = llm.with_structured_output(CriticVerdict)
    budget_rule = (
        f"STRICT BUDGET LIMIT: {max_budget:,.2f} {preferred_currency}. "
        f"If estimated total in {preferred_currency} exceeds {max_budget:,.2f}, "
        "you MUST set budget_within_limit=False and approved=False."
        if max_budget is not None and max_budget > 0
        else "No strict budget limit was specified; set budget_within_limit=True unless costs look missing or nonsensical."
    )
    prompt = (
        "You are a strict Travel Itinerary Critic Agent.\n"
        "Validate the Coordinator Agent's draft travel plan against the user's request, "
        "the observed MCP tool outputs, weather suitability, arithmetic accuracy, and budget limits.\n\n"
        f"User Request:\n{user_request}\n\n"
        f"Preferred Currency: {preferred_currency}\n"
        f"{budget_rule}\n\n"
        f"Observed MCP Tool Outputs:\n{_format_tool_evidence(tool_records)}\n\n"
        f"Draft Itinerary:\n{draft_plan}"
    )
    verdict = await critic_llm.ainvoke(prompt)
    if not isinstance(verdict, CriticVerdict):
        verdict = CriticVerdict.model_validate(verdict)
    if max_budget is not None and max_budget > 0 and verdict.estimated_total_in_currency is not None:
        if (
            verdict.currency.upper() == preferred_currency.upper()
            and verdict.estimated_total_in_currency > max_budget
        ):
            verdict.budget_within_limit = False
            verdict.approved = False
            if not any("budget" in issue.lower() for issue in verdict.issues):
                verdict.issues.append(
                    f"Estimated cost ({verdict.estimated_total_in_currency:,.2f} {verdict.currency}) "
                    f"exceeds maximum budget ({max_budget:,.2f} {preferred_currency})."
                )
    return verdict


async def plan_trip(
    user_request: str,
    *,
    chat_history: list[dict[str, str]] | None = None,
    model_name: str = DEFAULT_MODEL,
    preferred_currency: str = "USD",
    max_budget: float | None = None,
    enable_critic: bool = True,
    max_revisions: int = 2,
    transport_mode: Literal["auto", "http", "stdio"] = "auto",
    on_event: EventCallback | None = None,
) -> TravelPlanResult:
    """Run the Coordinator Agent (+ optional Critic & automatic budget re-planner)."""
    api_key = get_google_api_key()
    if not api_key:
        raise RuntimeError(
            "GOOGLE_API_KEY is missing. Open the `.env` file in your workspace root "
            "and paste your Google AI Studio API key after `GOOGLE_API_KEY=`."
        )

    t_start = time.perf_counter()
    mcp_config, active_transport = build_mcp_config(transport_mode)
    connected_servers = list(mcp_config["mcpServers"].keys())

    if on_event:
        on_event(
            {
                "type": "mcp_connecting",
                "transport": active_transport,
                "servers": connected_servers,
            }
        )

    llm = ChatGoogleGenerativeAI(
        model=model_name,
        google_api_key=api_key,
        temperature=0,
        retries=GEMINI_MAX_ATTEMPTS,
    )

    all_tool_calls: list[ToolCallRecord] = []
    critic_reviews: list[CriticVerdict] = []
    revisions_used = 0
    draft_plan = ""

    async with MCPAdapter(mcp_config) as adapter:
        tools = await adapter.list_tools()
        if on_event:
            on_event(
                {
                    "type": "mcp_ready",
                    "transport": active_transport,
                    "tool_count": len(tools),
                }
            )

        system_prompt = _build_coordinator_prompt(preferred_currency, max_budget)
        agent = create_agent(
            model=llm,
            tools=tools,
            system_prompt=system_prompt,
        )

        conversation: list[dict[str, str]] = []
        if chat_history:
            for msg in chat_history[-6:]:
                role = msg.get("role", "")
                content = msg.get("content", "")
                if role in ("user", "assistant") and content:
                    conversation.append({"role": role, "content": content})
        conversation.append({"role": "user", "content": user_request})

        total_rounds = 1 + (max_revisions if enable_critic else 0)
        for round_num in range(1, total_rounds + 1):
            if on_event:
                on_event({"type": "coordinator_start", "round": round_num})

            draft_plan, round_records = await _run_coordinator_round(
                agent,
                conversation,
                round_num=round_num,
                on_event=on_event,
            )
            all_tool_calls.extend(round_records)

            if not enable_critic:
                break

            if on_event:
                on_event({"type": "critic_start", "round": round_num})

            verdict = await _run_critic(
                llm=llm,
                user_request=user_request,
                draft_plan=draft_plan,
                tool_records=all_tool_calls,
                preferred_currency=preferred_currency,
                max_budget=max_budget,
            )
            critic_reviews.append(verdict)

            if on_event:
                on_event({"type": "critic_end", "round": round_num, "verdict": verdict})

            if verdict.approved:
                break

            if round_num < total_rounds:
                revisions_used += 1
                if on_event:
                    on_event(
                        {
                            "type": "replan_start",
                            "round": round_num + 1,
                            "issues": verdict.issues,
                        }
                    )
                conversation.append({"role": "assistant", "content": draft_plan})
                feedback_prompt = (
                    "CRITIC VALIDATION FAILED — RE-PLAN REQUIRED.\n"
                    f"Issues found: {'; '.join(verdict.issues) or verdict.summary}\n"
                    f"Instructions: {verdict.revision_instructions}\n"
                    "Use your MCP tools again (for example `estimate_budget` with `travel_style='budget'`, "
                    "`search_destination` for free/low-cost or weather-appropriate activities, "
                    "`convert_currency`, and `calculate`) and produce a complete revised travel plan."
                )
                conversation.append({"role": "user", "content": feedback_prompt})

    if (
        enable_critic
        and critic_reviews
        and not critic_reviews[-1].approved
        and max_budget is not None
        and not critic_reviews[-1].budget_within_limit
    ):
        last = critic_reviews[-1]
        draft_plan = (
            f"> **Budget Alert (Critic Agent):** Even after {revisions_used} automatic revision(s), "
            f"the estimated total ({last.estimated_total_in_currency} {last.currency}) could not fit "
            f"within {max_budget:,.2f} {preferred_currency}. Consider reducing trip days or travel style.\n\n"
            + draft_plan
        )

    return TravelPlanResult(
        final_plan=draft_plan,
        tool_calls=all_tool_calls,
        critic_reviews=critic_reviews,
        revisions_used=revisions_used,
        transport_mode=active_transport,
        connected_servers=connected_servers,
        elapsed_seconds=round(time.perf_counter() - t_start, 2),
        model_name=model_name,
    )


def plan_trip_sync(**kwargs: Any) -> TravelPlanResult:
    """Synchronous wrapper around `plan_trip` for Streamlit and CLI callers."""
    return asyncio.run(plan_trip(**kwargs))
