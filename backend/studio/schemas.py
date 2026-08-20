from __future__ import annotations

from pydantic import BaseModel, Field


class TalkBrief(BaseModel):
    topic: str
    target_audience: str = "general"
    target_minutes: float = 6.0
    target_words: int = 780
    key_points: list[str] = Field(default_factory=list)
    tone: str = "מעורר השראה, בסגנון TED"


class CritiqueResult(BaseModel):
    approved: bool
    score: int = Field(ge=1, le=10)
    issues: list[str] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)
    summary: str = ""


class SegmentBrief(BaseModel):
    index: int
    title: str
    focus: str
    weight: float = 1.0
    target_words: int = 0


class EpisodeBrief(BaseModel):
    topic: str
    target_minutes: float = 20.0
    target_words: int = 2600
    speakers: list[str] = Field(default_factory=lambda: ["Host", "Guest"])
    num_segments: int = 4
    segments: list[SegmentBrief] = Field(default_factory=list)


class SegmentDraft(BaseModel):
    index: int
    title: str
    script: str
    word_count: int
    research_notes: str = ""


class SpeakerLine(BaseModel):
    index: int
    speaker: str
    text: str


class AudioApproval(BaseModel):
    approved: bool
    feedback: str = ""
