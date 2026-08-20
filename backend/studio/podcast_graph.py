from __future__ import annotations

import operator
import os
import sqlite3
from typing import Annotated, Optional, TypedDict

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_tavily import TavilySearch
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Send, interrupt

from .prompts import (
    critique_episode_prompt,
    plan_episode_prompt,
    research_segment_prompt,
    write_segment_prompt,
)
from .schemas import CritiqueResult, EpisodeBrief, SegmentBrief, SegmentDraft
from .word_utils import (
    clamp_text_to_word_budget,
    count_words,
    in_range,
    dynamic_segment_budget,
    words_per_minute_estimate,
)

load_dotenv()

DB_PATH = os.getenv("STUDIO_CHECKPOINT_DB", "studio_checkpoints.sqlite")
MAX_REVISIONS = 3


class SegmentState(TypedDict, total=False):
    topic: str
    segment: SegmentBrief
    speakers: list[str]
    research_notes: str
    critique_feedback: str
    research: list[dict]
    drafts: list[SegmentDraft]


class EpisodeState(TypedDict, total=False):
    topic: str
    brief: EpisodeBrief
    segments: list[SegmentBrief]
    research: Annotated[list[dict], operator.add]
    drafts: Annotated[list[SegmentDraft], operator.add]
    full_episode: str
    critique: CritiqueResult
    length_note: str
    revision_count: int
    max_revisions: int
    human_feedback: str
    human_approved: Optional[bool]
    final_episode: str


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


def plan_episode(state: EpisodeState) -> dict:
    partial: EpisodeBrief = _model(EpisodeBrief).invoke(
        [HumanMessage(content=plan_episode_prompt(state["topic"]))]
    )
    segments = partial.segments[:5]
    if not segments:
        segments = [
            SegmentBrief(index=i, title=f"קטע {i+1}", focus="היבט מרכזי בנושא")
            for i in range(max(3, min(5, partial.num_segments)))
        ]

    minutes = float(os.getenv("PODCAST_TARGET_MINUTES", "5"))
    total_words = words_per_minute_estimate(minutes)
    budgets = dynamic_segment_budget(
        total_words, [max(0.1, s.weight) for s in segments]
    )
    normalized = [
        s.model_copy(update={"index": i, "target_words": budgets[i]})
        for i, s in enumerate(segments)
    ]
    brief = partial.model_copy(
        update={
            "target_minutes": minutes,
            "target_words": total_words,
            "num_segments": len(normalized),
            "segments": normalized,
        }
    )
    return {
        "brief": brief,
        "segments": normalized,
        "research": [],
        "drafts": [],
        "revision_count": 0,
        "max_revisions": MAX_REVISIONS,
    }


def fan_out_research(state: EpisodeState):
    return [
        Send(
            "research_segment",
            {
                "topic": state["topic"],
                "segment": segment,
                "speakers": state["brief"].speakers,
            },
        )
        for segment in state["segments"]
    ]


def research_segment(state: SegmentState) -> dict:
    segment = state["segment"]
    try:
        result = _search().invoke(
            {"query": f"{state['topic']} {segment.title} {segment.focus}"}
        )
        notes = str(result)
    except Exception as exc:
        notes = f"Research failed: {exc}"
    return {
        "research": [
            {
                "index": segment.index,
                "title": segment.title,
                "notes": notes,
            }
        ]
    }


def research_complete(state: EpisodeState) -> dict:
    return {}


def fan_out_writing(state: EpisodeState):
    by_index = {item["index"]: item["notes"] for item in state.get("research", [])}
    return [
        Send(
            "write_segment",
            {
                "topic": state["topic"],
                "segment": segment,
                "speakers": state["brief"].speakers,
                "research_notes": by_index.get(segment.index, ""),
                "critique_feedback": state.get("human_feedback", ""),
            },
        )
        for segment in sorted(state["segments"], key=lambda x: x.index)
    ]


def write_segment(state: SegmentState) -> dict:
    segment = state["segment"]
    speakers = state["speakers"][:2] or ["Host", "Guest"]
    result = _model().invoke(
        [
            HumanMessage(
                content=write_segment_prompt(
                    state["topic"],
                    segment,
                    state.get("research_notes", ""),
                    speakers,
                    state.get("critique_feedback", ""),
                )
            )
        ]
    )
    script, _, _ = clamp_text_to_word_budget(
        str(result.content), segment.target_words
    )
    return {
        "drafts": [
            SegmentDraft(
                index=segment.index,
                title=segment.title,
                script=script,
                word_count=count_words(script),
                research_notes=state.get("research_notes", ""),
            )
        ]
    }


def assemble_episode(state: EpisodeState) -> dict:
    drafts = sorted(state.get("drafts", []), key=lambda d: d.index)
    full = "\n\n".join(
        f"### {d.title}\n{d.script}" for d in drafts
    )
    return {"full_episode": full, "human_feedback": ""}


def critique_episode(state: EpisodeState) -> dict:
    brief = state["brief"]
    full = state.get("full_episode", "")
    wc = count_words(full)
    ok = in_range(wc, brief.target_words)
    note = (
        f"אורך הפרק: {wc} מילים; יעד: {brief.target_words}; "
        f"טווח מותר: {round(brief.target_words*.85)}-{round(brief.target_words*1.15)}; "
        f"{'תקין' if ok else 'לא תקין'}."
    )
    critique: CritiqueResult = _model(CritiqueResult).invoke(
        [HumanMessage(content=critique_episode_prompt(brief, full, note))]
    )
    if not ok:
        critique.approved = False
        critique.issues.append(note)
    return {"critique": critique, "length_note": note}


def route_after_critique(state: EpisodeState) -> str:
    if state.get("critique") and state["critique"].approved:
        return "human_review"
    if state.get("revision_count", 0) >= state.get("max_revisions", MAX_REVISIONS):
        return "human_review"
    return "revise_episode"


def revise_episode(state: EpisodeState) -> dict:
    # On revision we rebuild all segments with the same deterministic budgets.
    return {
        "revision_count": state.get("revision_count", 0) + 1,
        "drafts": [],
        "research": [],
    }


def human_review(state: EpisodeState) -> dict:
    answer = interrupt(
        {
            "type": "podcast_approval",
            "message": "אשר את פרק הפודקאסט או בקש סבב תיקון.",
            "episode": state.get("full_episode", ""),
            "critique": (
                state["critique"].model_dump()
                if state.get("critique")
                else None
            ),
        }
    )
    if bool(answer.get("approved", False)):
        return {
            "human_approved": True,
            "final_episode": state["full_episode"],
            "human_feedback": "",
        }
    return {
        "human_approved": False,
        "human_feedback": str(answer.get("feedback", "")),
    }


def route_after_human(state: EpisodeState) -> str:
    return END if state.get("human_approved") else "revise_episode"


def build_podcast_graph():
    builder = StateGraph(EpisodeState)
    builder.add_node("plan_episode", plan_episode)
    builder.add_node("research_segment", research_segment)
    builder.add_node("research_complete", research_complete)
    builder.add_node("write_segment", write_segment)
    builder.add_node("assemble_episode", assemble_episode)
    builder.add_node("critique_episode", critique_episode)
    builder.add_node("revise_episode", revise_episode)
    builder.add_node("human_review", human_review)

    builder.add_edge(START, "plan_episode")
    builder.add_conditional_edges("plan_episode", fan_out_research)
    builder.add_edge("research_segment", "research_complete")
    builder.add_conditional_edges("research_complete", fan_out_writing)
    builder.add_edge("write_segment", "assemble_episode")
    builder.add_edge("assemble_episode", "critique_episode")
    builder.add_conditional_edges(
        "critique_episode",
        route_after_critique,
        {"revise_episode": "revise_episode", "human_review": "human_review"},
    )
    builder.add_edge("revise_episode", "plan_episode")
    builder.add_conditional_edges(
        "human_review",
        route_after_human,
        {"revise_episode": "revise_episode", END: END},
    )
    return builder


def make_podcast_graph():
    connection = sqlite3.connect(DB_PATH, check_same_thread=False)
    return build_podcast_graph().compile(checkpointer=SqliteSaver(connection))


podcast_graph = make_podcast_graph()
