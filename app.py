"""Streamlit GUI for the Agentic Travel Planning Assistant (LangChain + MCP)."""

from __future__ import annotations

import json
import time
import uuid
from typing import TYPE_CHECKING, Any, Literal, cast

import streamlit as st

import config
from config import AVAILABLE_MODELS, DEFAULT_MODEL

if TYPE_CHECKING:
    import travel_agent

st.set_page_config(
    page_title="Agentic travel planner (MCP)",
    page_icon=":material/travel_explore:",
    layout="centered",
)

Message = dict[str, Any]

SUGGESTIONS: dict[str, str] = {
    ":blue[:material/explore:] Barcelona 5-day plan": (
        "Plan a 5-day trip to Barcelona with an estimated budget and suggested activities."
    ),
    ":green[:material/savings:] Tokyo under 800 USD": (
        "Plan a 4-day trip to Tokyo under 800 USD with weather-adapted activities."
    ),
    ":violet[:material/rainy:] Paris in November (GBP)": (
        "Plan a 3-day trip to Paris in November with budget converted to GBP and indoor backups."
    ),
}

CURRENCIES = ["USD", "EUR", "GBP", "JPY", "CAD", "AUD", "CHF", "TRY", "THB"]


def _new_id() -> str:
    return uuid.uuid4().hex[:8]


def _chats() -> dict[str, list[Message]]:
    return st.session_state.setdefault("chats", {})


def _chat_id() -> str:
    return st.session_state.setdefault("chat_id", _new_id())


def _messages() -> list[Message]:
    return _chats().setdefault(_chat_id(), [])


def _chat_title(history: list[Message]) -> str:
    if not history:
        return "New trip"
    return str(history[0]["content"])[:46]


def _new_chat() -> None:
    if _messages():
        st.session_state.chat_id = _new_id()


def _open_chat(target: str) -> None:
    st.session_state.chat_id = target


def _retry() -> None:
    st.session_state.retry = True


def _thank_for_feedback(message_id: str) -> None:
    if st.session_state.get(f"feedback_{message_id}") is not None:
        st.toast("Thanks for the feedback.", icon=":material/thumb_up:")


def _step_label_for_seconds(seconds: int, tool_count: int) -> str:
    unit = "second" if seconds == 1 else "seconds"
    return f"Planned in {seconds} {unit} using {tool_count} MCP tool call(s)"


def _transcript(history: list[Message]) -> str:
    lines: list[str] = []
    for msg in history:
        if msg["role"] == "user":
            lines.append(f"## User\n\n{msg['content']}")
        else:
            lines.append(f"## Assistant\n\n{msg['content']}")
    return "\n\n".join(lines)


def _render_saved_steps(message: Message) -> None:
    steps = message.get("steps") or []
    if not steps:
        return
    seconds = int(message.get("seconds", 1))
    tool_count = int(message.get("tool_count", 0))
    label = _step_label_for_seconds(seconds, tool_count)
    with st.status(label, type="compact", state="complete"):
        for step in steps:
            step_state = step.get("state", "complete")
            with st.status(step["label"], type="step", state=step_state):
                st.markdown(step["detail"])


def _render_audit_expander(message: Message) -> None:
    tool_rows = message.get("tool_rows") or []
    critic_rows = message.get("critic_rows") or []
    if not tool_rows and not critic_rows:
        return

    msg_id = message["id"]
    expander = st.expander(
        "Tool calls and critic audit",
        icon=":material/fact_check:",
        on_change="rerun",
        key=f"audit_{msg_id}",
    )
    if expander.open:
        with expander:
            if tool_rows:
                import pandas as pd

                df = pd.DataFrame(tool_rows)
                st.dataframe(
                    df,
                    hide_index=True,
                    alt=f"MCP tool execution log with {len(tool_rows)} calls across servers",
                )
            if critic_rows:
                for idx, review in enumerate(critic_rows, start=1):
                    status_text = "Approved" if review["approved"] else "Revision requested"
                    st.markdown(
                        f"**Critic review {idx} — {status_text}:** {review['summary']}"
                    )
                    if review["issues"]:
                        for issue in review["issues"]:
                            st.markdown(f"- Issue: {issue}")


def _render_assistant_message(message: Message) -> None:
    with st.chat_message("assistant", avatar=":material/travel_explore:"):
        _render_saved_steps(message)
        if message.get("error"):
            st.error(message["content"], title="Unable to complete travel plan")
        else:
            st.markdown(message["content"])
            _render_audit_expander(message)
            st.feedback(
                "thumbs",
                key=f"feedback_{message['id']}",
                persist_state="session",
                on_change=_thank_for_feedback,
                args=(message["id"],),
            )


def _execute_travel_agent(
    prompt: str,
    chat_history: list[dict[str, str]],
) -> Message:
    import travel_agent

    message_id = _new_id()
    steps: list[dict[str, str]] = []
    started = time.monotonic()

    model_name: str = st.session_state.get("model_name", DEFAULT_MODEL)
    preferred_currency: str = st.session_state.get("preferred_currency", "USD")
    enforce_budget: bool = bool(st.session_state.get("enforce_budget", False))
    max_budget_val: float | None = (
        float(st.session_state.get("max_budget", 900.0)) if enforce_budget else None
    )
    enable_critic: bool = bool(st.session_state.get("enable_critic", True))
    max_revisions: int = int(st.session_state.get("max_revisions", 2))
    transport_mode = cast(
        Literal["auto", "http", "stdio"],
        st.session_state.get("transport_mode", "auto"),
    )

    with st.chat_message("assistant", avatar=":material/travel_explore:"):
        if not config.get_google_api_key():
            error_msg = (
                "No Google API key was found. Open `.env` in the workspace root "
                "and paste your Google AI Studio key after `GOOGLE_API_KEY=`."
            )
            st.error(error_msg, title="Google API key missing")
            return {
                "id": message_id,
                "role": "assistant",
                "content": error_msg,
                "error": True,
                "steps": [],
                "seconds": 0,
                "tool_count": 0,
            }

        thinking = st.status(
            ":shimmer[Planning itinerary via MCP tools]",
            type="compact",
            expanded=True,
        )
        active_step = None

        def on_event(event: dict[str, Any]) -> None:
            nonlocal active_step
            etype = event.get("type")

            if etype == "mcp_ready":
                step_label = (
                    f"Connected to 5 MCP servers ({event['transport']}) — "
                    f"{event['tool_count']} tools discovered"
                )
                s = thinking.status(step_label, type="step", state="complete")
                s.markdown(f"Transport: `{event['transport']}`")
                steps.append(
                    {
                        "label": step_label,
                        "detail": f"Transport: `{event['transport']}`",
                        "state": "complete",
                    }
                )
            elif etype == "tool_start":
                label = f"Round {event['round']}: calling {event['server']} -> {event['tool']}"
                active_step = thinking.status(
                    f":shimmer[{label}]",
                    type="step",
                    expanded=True,
                )
            elif etype == "tool_end":
                rec: travel_agent.ToolCallRecord = event["record"]
                label = (
                    f"Round {rec.round_num}: {rec.server_name} -> "
                    f"{rec.tool_name} ({rec.duration_ms} ms)"
                )
                detail = (
                    f"**Arguments**\n```json\n{json.dumps(rec.args, indent=2)}\n```\n"
                    f"**Output**\n```text\n{rec.output}\n```"
                )
                if active_step is None:
                    active_step = thinking.status(label, type="step")
                active_step.markdown(detail)
                active_step.update(label=label, state="complete", expanded=False)
                steps.append({"label": label, "detail": detail, "state": "complete"})
                active_step = None
            elif etype == "critic_start":
                active_step = thinking.status(
                    f":shimmer[Round {event['round']}: critic validating itinerary]",
                    type="step",
                    expanded=True,
                )
            elif etype == "critic_end":
                verdict: travel_agent.CriticVerdict = event["verdict"]
                status_word = "Approved" if verdict.approved else "Re-plan required"
                label = f"Round {event['round']} critic verdict: {status_word}"
                issues_md = (
                    "\n".join(f"- {item}" for item in verdict.issues)
                    if verdict.issues
                    else "- No issues found."
                )
                detail = (
                    f"**Summary:** {verdict.summary}\n\n"
                    f"**Budget within limit:** {verdict.budget_within_limit} "
                    f"(estimated: {verdict.estimated_total_in_currency} {verdict.currency})\n\n"
                    f"**Weather aligned:** {verdict.weather_aligned}\n\n"
                    f"**Findings:**\n{issues_md}"
                )
                state: Literal["complete", "error"] = (
                    "complete" if verdict.approved else "error"
                )
                if active_step is None:
                    active_step = thinking.status(label, type="step")
                active_step.markdown(detail)
                active_step.update(label=label, state=state, expanded=not verdict.approved)
                steps.append({"label": label, "detail": detail, "state": state})
                active_step = None

        try:
            result = travel_agent.plan_trip_sync(
                user_request=prompt,
                chat_history=chat_history,
                model_name=model_name,
                preferred_currency=preferred_currency,
                max_budget=max_budget_val,
                enable_critic=enable_critic,
                max_revisions=max_revisions,
                transport_mode=transport_mode,
                on_event=on_event,
            )
        except Exception as exc:
            thinking.update(label="Agent execution failed", state="error", expanded=True)
            err_text = travel_agent.format_agent_error(exc)
            st.error(err_text, title="Travel planning failed")
            return {
                "id": message_id,
                "role": "assistant",
                "content": err_text,
                "error": True,
                "steps": steps,
                "seconds": max(1, round(time.monotonic() - started)),
                "tool_count": 0,
            }

        seconds = max(1, round(time.monotonic() - started))
        thinking.update(
            label=_step_label_for_seconds(seconds, len(result.tool_calls)),
            state="complete",
            expanded=False,
        )

        st.markdown(result.final_plan)
        tool_rows = [
            {
                "Round": rec.round_num,
                "MCP Server": rec.server_name,
                "Tool": rec.tool_name,
                "Duration (ms)": rec.duration_ms,
                "Arguments": json.dumps(rec.args),
            }
            for rec in result.tool_calls
        ]
        critic_rows = [
            {
                "approved": rev.approved,
                "summary": rev.summary,
                "issues": rev.issues,
            }
            for rev in result.critic_reviews
        ]

        msg: Message = {
            "id": message_id,
            "role": "assistant",
            "content": result.final_plan,
            "error": False,
            "steps": steps,
            "seconds": seconds,
            "tool_count": len(result.tool_calls),
            "tool_rows": tool_rows,
            "critic_rows": critic_rows,
            "meta": {
                "model": result.model_name,
                "transport": result.transport_mode,
                "revisions": result.revisions_used,
            },
        }
        _render_audit_expander(msg)
        st.feedback(
            "thumbs",
            key=f"feedback_{message_id}",
            persist_state="session",
            on_change=_thank_for_feedback,
            args=(message_id,),
        )
        return msg


with st.sidebar:
    st.button(
        "New trip chat",
        icon=":material/edit_square:",
        width="stretch",
        on_click=_new_chat,
    )

    api_configured = config.get_google_api_key() is not None
    if api_configured:
        st.success(
            "Loaded from `.env` or environment.",
            title="Google API key ready",
            icon=":material/key:",
        )
    else:
        st.warning(
            "Paste your key in `.env` after `GOOGLE_API_KEY=`.",
            title="Google API key missing",
            icon=":material/key:",
        )

    with st.container(border=True):
        st.caption("Model and agent settings")
        st.selectbox(
            "Gemini model",
            AVAILABLE_MODELS,
            index=0,
            key="model_name",
        )
        st.selectbox(
            "Preferred currency",
            CURRENCIES,
            index=0,
            key="preferred_currency",
        )
        enforce = st.toggle(
            "Enforce budget limit",
            value=False,
            key="enforce_budget",
        )
        if enforce:
            st.number_input(
                "Maximum total budget",
                min_value=50.0,
                value=900.0,
                step=50.0,
                key="max_budget",
            )
        enable_critic = st.toggle(
            "Enable critic & auto re-plan",
            value=True,
            key="enable_critic",
        )
        if enable_critic:
            st.number_input(
                "Max automatic revisions",
                min_value=0,
                max_value=4,
                value=2,
                step=1,
                key="max_revisions",
            )
        st.segmented_control(
            "MCP transport",
            ["auto", "stdio", "http"],
            default="auto",
            key="transport_mode",
        )

    servers_exp = st.expander(
        "MCP tool servers (5)",
        icon=":material/dns:",
        on_change="rerun",
        key="mcp_servers_panel",
    )
    if servers_exp.open:
        with servers_exp:
            statuses = config.get_server_statuses()
            for name, info in statuses.items():
                badge = "HTTP online" if info["http_running"] else "Auto stdio"
                st.markdown(f"**{name}** (`:{info['port']}`) — {badge}")
            st.caption(
                "Run `python run_servers.py` in another terminal to use persistent HTTP mode."
            )

    recent = [(cid, chat) for cid, chat in reversed(_chats().items()) if chat]
    if recent:
        with st.container(gap="xsmall"):
            st.caption("Recent trip chats")
            with st.container(gap=None):
                for cid, chat in recent:
                    label = _chat_title(chat)
                    st.button(
                        f"**{label}**" if cid == _chat_id() else label,
                        type="tertiary",
                        wrap=False,
                        key=f"chat_{cid}",
                        on_click=_open_chat,
                        args=(cid,),
                    )


submission = st.chat_input(
    "Describe your trip (destination, days, dates, budget, currency)",
    submit_mode="disable",
)
history = _messages()
latest = history[-1] if history else None
retrying = (
    bool(st.session_state.pop("retry", False))
    and latest is not None
    and latest["role"] == "user"
)
prompt = submission or (latest["content"] if retrying and latest else None)

suggestion_key = f"suggestion_{_chat_id()}"
if prompt is None and not history and (picked := st.session_state.get(suggestion_key)):
    prompt = SUGGESTIONS[picked]

if not history and prompt is None:
    st.space("medium")
    with st.container(horizontal_alignment="center", gap="small"):
        st.title(
            "Agentic travel planner (MCP)",
            anchor=False,
            text_alignment="center",
        )
        st.markdown(
            ":gray[Powered by LangChain, Google Gemini, and 5 external MCP tool servers "
            "(destination search, budget, weather, currency, calculator) with critic validation.]",
            text_alignment="center",
        )
        st.space("small")
        st.pills(
            "Sample trip requests",
            list(SUGGESTIONS),
            label_visibility="collapsed",
            key=suggestion_key,
        )
elif history:
    with st.container(
        horizontal=True,
        horizontal_alignment="distribute",
        vertical_alignment="center",
    ):
        st.markdown(f"**{_chat_title(history)}**", width="content")
        st.download_button(
            "",
            _transcript(history),
            file_name="travel_plan_chat.md",
            mime="text/markdown",
            icon=":material/download:",
            type="tertiary",
            on_click="ignore",
            help="Download conversation as Markdown",
        )

    for message in history:
        if message["role"] == "user":
            with st.chat_message("user"):
                st.markdown(message["content"])
        else:
            _render_assistant_message(message)

    if history[-1]["role"] == "user" and prompt is None:
        with st.chat_message("assistant", avatar=":material/travel_explore:"):
            with st.container(horizontal=True, vertical_alignment="center"):
                st.caption("This response was interrupted.")
                st.button(
                    "Try again",
                    icon=":material/refresh:",
                    type="tertiary",
                    on_click=_retry,
                )

if prompt is not None:
    _chats()[_chat_id()] = _chats().pop(_chat_id())
    prior_history = [
        {"role": m["role"], "content": m["content"]}
        for m in history
        if not m.get("error")
    ]
    if not retrying:
        history.append({"id": _new_id(), "role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
    assistant_msg = _execute_travel_agent(prompt, prior_history)
    history.append(assistant_msg)
    st.rerun()
