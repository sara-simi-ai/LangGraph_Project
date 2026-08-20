from __future__ import annotations

import asyncio
import os
import uuid
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from langgraph.types import Command

from agent import run_research, run_summary
from studio.audio_graph import audio_graph
from studio.podcast_graph import podcast_graph
from studio.talk_graph import talk_graph

load_dotenv()

app = FastAPI(title="NotebookLM + LangGraph Studio API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

sessions: dict[str, dict] = {}
AUDIO_DIR = Path(os.getenv("AUDIO_DIR", "generated_audio"))
AUDIO_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/audio", StaticFiles(directory=str(AUDIO_DIR)), name="audio")


class StartRequest(BaseModel):
    topic: str = Field(min_length=2, max_length=300)


class ApproveRequest(BaseModel):
    thread_id: str
    approved_indices: list[int]


class StudioStartRequest(BaseModel):
    topic: str = Field(min_length=2, max_length=300)


class StudioResumeRequest(BaseModel):
    thread_id: str
    approved: bool
    feedback: str = ""


class AudioStartRequest(BaseModel):
    script: str = Field(min_length=1)
    speakers: list[str] = Field(default_factory=list)


class AudioResumeRequest(BaseModel):
    thread_id: str
    approved: bool
    feedback: str = ""


def _interrupts(result: dict) -> list[dict]:
    values = result.get("__interrupt__", [])
    output = []
    for item in values:
        value = getattr(item, "value", item)
        item_id = getattr(item, "id", None)
        output.append({"id": item_id, "value": value})
    return output


def _config(thread_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id}}


async def _invoke(graph, payload, config):
    # SqliteSaver is deliberately used because the assignment asks for it.
    # Graph execution is moved off FastAPI's event loop because SqliteSaver is sync.
    return await asyncio.to_thread(graph.invoke, payload, config)


# ─────────────────────────────────────────────────────────────────────────────
# Existing project: research + source-selection workflow
# ─────────────────────────────────────────────────────────────────────────────

@app.post("/start")
async def start_research(req: StartRequest):
    thread_id = str(uuid.uuid4())
    result = await run_research(req.topic, thread_id)
    sessions[thread_id] = {"topic": req.topic, "sources": result["sources"]}
    return {
        "thread_id": thread_id,
        "sources": result["sources"],
        "status": "awaiting_approval",
    }


@app.post("/approve")
async def approve_sources(req: ApproveRequest):
    session = sessions.get(req.thread_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    all_sources = session["sources"]
    approved = [
        all_sources[i]
        for i in req.approved_indices
        if 0 <= i < len(all_sources)
    ]
    if not approved:
        raise HTTPException(status_code=400, detail="No valid sources approved")

    summary = await run_summary(session["topic"], approved, req.thread_id)
    del sessions[req.thread_id]
    return {
        "approved_sources": approved,
        "summary": summary,
        "status": "completed",
    }


@app.get("/session/{thread_id}")
async def get_session(thread_id: str):
    session = sessions.get(thread_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


# ─────────────────────────────────────────────────────────────────────────────
# Stage C: TED Studio
# ─────────────────────────────────────────────────────────────────────────────

@app.post("/studio/talk/start")
async def studio_talk_start(req: StudioStartRequest):
    thread_id = str(uuid.uuid4())
    result = await _invoke(
        talk_graph,
        {"topic": req.topic},
        _config(thread_id),
    )
    return {
        "thread_id": thread_id,
        "interrupts": _interrupts(result),
        "final_script": result.get("final_script"),
        "status": "awaiting_human_approval" if _interrupts(result) else "completed",
    }


@app.post("/studio/talk/resume")
async def studio_talk_resume(req: StudioResumeRequest):
    result = await _invoke(
        talk_graph,
        Command(resume={"approved": req.approved, "feedback": req.feedback}),
        _config(req.thread_id),
    )
    return {
        "thread_id": req.thread_id,
        "interrupts": _interrupts(result),
        "final_script": result.get("final_script"),
        "status": "awaiting_human_approval" if _interrupts(result) else "completed",
        "revision_count": result.get("revision_count", 0),
    }


# ─────────────────────────────────────────────────────────────────────────────
# Stage D: Podcast Studio
# ─────────────────────────────────────────────────────────────────────────────

@app.post("/studio/podcast/start")
async def studio_podcast_start(req: StudioStartRequest):
    thread_id = str(uuid.uuid4())
    result = await _invoke(
        podcast_graph,
        {"topic": req.topic},
        _config(thread_id),
    )
    return {
        "thread_id": thread_id,
        "interrupts": _interrupts(result),
        "final_episode": result.get("final_episode"),
        "episode": result.get("full_episode"),
        "status": "awaiting_human_approval" if _interrupts(result) else "completed",
    }


@app.post("/studio/podcast/resume")
async def studio_podcast_resume(req: StudioResumeRequest):
    result = await _invoke(
        podcast_graph,
        Command(resume={"approved": req.approved, "feedback": req.feedback}),
        _config(req.thread_id),
    )
    return {
        "thread_id": req.thread_id,
        "interrupts": _interrupts(result),
        "final_episode": result.get("final_episode"),
        "episode": result.get("full_episode"),
        "status": "awaiting_human_approval" if _interrupts(result) else "completed",
        "revision_count": result.get("revision_count", 0),
    }


# ─────────────────────────────────────────────────────────────────────────────
# Independent audio graph
# ─────────────────────────────────────────────────────────────────────────────

@app.post("/studio/audio/start")
async def studio_audio_start(req: AudioStartRequest):
    thread_id = str(uuid.uuid4())
    result = await _invoke(
        audio_graph,
        {"script": req.script, "speakers": req.speakers},
        _config(thread_id),
    )
    return {
        "thread_id": thread_id,
        "interrupts": _interrupts(result),
        "audio_url": _audio_url(result.get("combined_audio")),
        "status": "awaiting_human_approval" if _interrupts(result) else "completed",
    }


@app.post("/studio/audio/resume")
async def studio_audio_resume(req: AudioResumeRequest):
    result = await _invoke(
        audio_graph,
        Command(resume={"approved": req.approved, "feedback": req.feedback}),
        _config(req.thread_id),
    )
    return {
        "thread_id": req.thread_id,
        "interrupts": _interrupts(result),
        "audio_url": _audio_url(result.get("combined_audio")),
        "status": "awaiting_human_approval" if _interrupts(result) else "completed",
    }


def _audio_url(path: str | None) -> str | None:
    if not path:
        return None
    return "/audio/" + Path(path).name


@app.get("/studio/health")
async def studio_health():
    return {
        "ted": True,
        "podcast": True,
        "audio": True,
        "tts_provider": os.getenv("TTS_PROVIDER", "elevenlabs"),
        "langsmith_tracing": os.getenv("LANGSMITH_TRACING", "false").lower() == "true",
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("server:app", host="127.0.0.1", port=8000, reload=True)
