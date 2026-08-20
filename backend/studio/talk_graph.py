from __future__ import annotations

import os
import sqlite3
from typing import Optional, TypedDict

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_tavily import TavilySearch
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from .prompts import (
    critique_talk_prompt,
    gather_talk_prompt,
    plan_talk_prompt,
    write_talk_prompt,
)
from .schemas import CritiqueResult, TalkBrief
from .word_utils import (
    clamp_text_to_word_budget,
    count_words,
    in_range,
    words_per_minute_estimate,
)

load_dotenv()

MAX_REVISIONS = 3
DB_PATH = os.getenv("STUDIO_CHECKPOINT_DB", "studio_checkpoints.sqlite")


class TalkState(TypedDict, total=False):
    topic: str
    brief: TalkBrief
    context: str
    script: str
    critique: CritiqueResult
    length_note: str
    revision_count: int
    max_revisions: int
    human_feedback: str
    human_approved: Optional[bool]
    final_script: str


def _model(structured_schema=None):
    model = ChatGoogleGenerativeAI(
        model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite"),
        google_api_key=os.environ["GOOGLE_API_KEY"],
        max_retries=3,
        timeout=90,
    )
    return model.with_structured_output(structured_schema) if structured_schema else model


def _search() -> TavilySearch:
    return TavilySearch(
        max_results=3,
        search_depth=os.getenv("TAVILY_SEARCH_DEPTH", "basic"),
        tavily_api_key=os.environ["TAVILY_API_KEY"],
    )


def plan_talk(state: TalkState) -> dict:
    partial: TalkBrief = _model(TalkBrief).invoke(
        [HumanMessage(content=plan_talk_prompt(state["topic"]))]
    )
    minutes = float(os.getenv("TED_TARGET_MINUTES", "4"))
    return {
        "brief": TalkBrief(
            topic=state["topic"],
            target_audience=partial.target_audience,
            target_minutes=minutes,
            target_words=words_per_minute_estimate(minutes),
            key_points=partial.key_points[:5] or [state["topic"]],
            tone=partial.tone,
        ),
        "revision_count": 0,
        "max_revisions": state.get("max_revisions", MAX_REVISIONS),
    }


def gather_context(state: TalkState) -> dict:
    brief = state["brief"]
    search = _search()
    chunks = []
    for point in brief.key_points:
        try:
            result = search.invoke({"query": f"{brief.topic} {point}"})
            chunks.append(f"### {point}\n{result}")
        except Exception as exc:
            chunks.append(f"### {point}\nSearch failed: {exc}")

    raw = "\n\n".join(chunks)
    model = _model()
    summary = model.invoke(
        [HumanMessage(content=f"{gather_talk_prompt(brief)}\n\nSearch results:\n{raw}")]
    )
    return {"context": str(summary.content)}


def write_talk(state: TalkState) -> dict:
    brief = state["brief"]
    critique = state.get("critique")
    critique_feedback = ""
    if critique and not critique.approved:
        critique_feedback = "\n".join(
            [*critique.issues, *critique.suggestions]
        )

    result = _model().invoke(
        [
            HumanMessage(
                content=write_talk_prompt(
                    brief,
                    state.get("context", ""),
                    state.get("script", ""),
                    critique_feedback,
                    state.get("human_feedback", ""),
                )
            )
        ]
    )
    script, changed, note = clamp_text_to_word_budget(
        str(result.content), brief.target_words
    )
    return {
        "script": script,
        "length_note": note,
        "human_feedback": "",
    }


def critique_script(state: TalkState) -> dict:
    brief = state["brief"]
    script = state["script"]
    wc = count_words(script)
    ok = in_range(wc, brief.target_words)
    note = (
        f"אורך: {wc} מילים; יעד: {brief.target_words}; "
        f"טווח מותר: {round(brief.target_words*.85)}-{round(brief.target_words*1.15)}; "
        f"{'תקין' if ok else 'לא תקין'}."
    )

    critique: CritiqueResult = _model(CritiqueResult).invoke(
        [HumanMessage(content=critique_talk_prompt(brief, script, note))]
    )
    if not ok:
        critique.approved = False
        critique.issues.append(note)
    return {"critique": critique, "length_note": note}


def route_after_critique(state: TalkState) -> str:
    critique = state.get("critique")
    revisions = state.get("revision_count", 0)
    maximum = state.get("max_revisions", MAX_REVISIONS)
    if critique and critique.approved:
        return "human_review"
    if revisions >= maximum:
        return "human_review"
    return "revise"


def revise(state: TalkState) -> dict:
    return {"revision_count": state.get("revision_count", 0) + 1}


def human_review(state: TalkState) -> dict:
    answer = interrupt(
        {
            "type": "talk_approval",
            "message": "אשר את תסריט ה-TED או החזר אותו לתיקון.",
            "script": state["script"],
            "critique": (
                state["critique"].model_dump()
                if state.get("critique")
                else None
            ),
            "revision_count": state.get("revision_count", 0),
        }
    )
    approved = bool(answer.get("approved", False))
    feedback = str(answer.get("feedback", ""))
    if approved:
        return {
            "human_approved": True,
            "final_script": state["script"],
            "human_feedback": "",
        }
    return {"human_approved": False, "human_feedback": feedback}


def route_after_human(state: TalkState) -> str:
    return END if state.get("human_approved") else "revise"


def build_talk_graph():
    builder = StateGraph(TalkState)
    builder.add_node("plan_talk", plan_talk)
    builder.add_node("gather_context", gather_context)
    builder.add_node("write_talk", write_talk)
    builder.add_node("critique_script", critique_script)
    builder.add_node("revise", revise)
    builder.add_node("human_review", human_review)

    builder.add_edge(START, "plan_talk")
    builder.add_edge("plan_talk", "gather_context")
    builder.add_edge("gather_context", "write_talk")
    builder.add_edge("write_talk", "critique_script")
    builder.add_conditional_edges(
        "critique_script",
        route_after_critique,
        {"revise": "revise", "human_review": "human_review"},
    )
    builder.add_edge("revise", "write_talk")
    builder.add_conditional_edges(
        "human_review",
        route_after_human,
        {"revise": "revise", END: END},
    )
    return builder


def make_talk_graph():
    """Compiled graph used by FastAPI and LangGraph Studio."""
    connection = sqlite3.connect(DB_PATH, check_same_thread=False)
    return build_talk_graph().compile(checkpointer=SqliteSaver(connection))


talk_graph = make_talk_graph()
