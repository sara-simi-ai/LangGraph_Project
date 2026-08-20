from __future__ import annotations

import os
import re
import sqlite3
from pathlib import Path
from typing import Optional, TypedDict

from dotenv import load_dotenv
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from .schemas import AudioApproval, SpeakerLine
from .tts import get_default_provider, voice_for_speaker

load_dotenv()

DB_PATH = os.getenv("STUDIO_CHECKPOINT_DB", "studio_checkpoints.sqlite")
AUDIO_DIR = Path(os.getenv("AUDIO_DIR", "generated_audio"))


class AudioState(TypedDict, total=False):
    script: str
    speakers: list[str]
    lines: list[SpeakerLine]
    audio_files: list[str]
    combined_audio: str
    approval: AudioApproval
    human_feedback: str
    approved: Optional[bool]


def parse_speaker_lines(script: str) -> list[SpeakerLine]:
    result: list[SpeakerLine] = []
    current_speaker = "Narrator"
    current: list[str] = []

    def flush():
        if current:
            result.append(
                SpeakerLine(
                    index=len(result),
                    speaker=current_speaker,
                    text=" ".join(current).strip(),
                )
            )
            current.clear()

    for raw in script.splitlines():
        text = raw.strip()
        if not text:
            continue
        match = re.match(r"^([^:]{1,50}):\s*(.+)$", text)
        if match:
            flush()
            current_speaker = match.group(1).strip()
            current.append(match.group(2).strip())
        else:
            current.append(text)
    flush()

    return result or [SpeakerLine(index=0, speaker="Narrator", text=script.strip())]


def prepare_audio(state: AudioState) -> dict:
    return {"lines": parse_speaker_lines(state["script"]), "human_feedback": ""}


def synthesize_audio(state: AudioState) -> dict:
    provider = get_default_provider()
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    files: list[str] = []

    for line in state.get("lines", []):
        safe = re.sub(r"[^a-zA-Z0-9_-]+", "_", line.speaker).strip("_") or "speaker"
        out = AUDIO_DIR / f"{safe}_{line.index}.mp3"
        files.append(provider.synthesize(line.text, voice_for_speaker(line.speaker), str(out)))

    combined = AUDIO_DIR / f"combined_{abs(hash(state.get('script', '')))}.mp3"
    data = b""
    for i, filename in enumerate(files):
        chunk = Path(filename).read_bytes()
        if i:
            chunk = _strip_id3(chunk)
        data += chunk
    combined.write_bytes(data)

    return {"audio_files": files, "combined_audio": str(combined)}


def _strip_id3(data: bytes) -> bytes:
    if not data.startswith(b"ID3") or len(data) < 10:
        return data
    size = 0
    for byte in data[6:10]:
        size = (size << 7) | (byte & 0x7F)
    return data[10 + size :]


def human_audio_review(state: AudioState) -> dict:
    answer = interrupt(
        {
            "type": "audio_approval",
            "message": "בדוק את האודיו ואשר אותו.",
            "audio_url": state.get("combined_audio", ""),
            "audio_files": state.get("audio_files", []),
        }
    )
    approval = AudioApproval(
        approved=bool(answer.get("approved", False)),
        feedback=str(answer.get("feedback", "")),
    )
    return {
        "approval": approval,
        "approved": approval.approved,
        "human_feedback": approval.feedback,
    }


def route_after_review(state: AudioState) -> str:
    return END if state.get("approved") else "synthesize_audio"


def build_audio_graph():
    builder = StateGraph(AudioState)
    builder.add_node("prepare_audio", prepare_audio)
    builder.add_node("synthesize_audio", synthesize_audio)
    builder.add_node("human_audio_review", human_audio_review)
    builder.add_edge(START, "prepare_audio")
    builder.add_edge("prepare_audio", "synthesize_audio")
    builder.add_edge("synthesize_audio", "human_audio_review")
    builder.add_conditional_edges(
        "human_audio_review",
        route_after_review,
        {"synthesize_audio": "synthesize_audio", END: END},
    )
    return builder


def make_audio_graph():
    connection = sqlite3.connect(DB_PATH, check_same_thread=False)
    return build_audio_graph().compile(checkpointer=SqliteSaver(connection))


audio_graph = make_audio_graph()
