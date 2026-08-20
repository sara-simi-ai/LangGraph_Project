from __future__ import annotations

from .schemas import CritiqueResult, EpisodeBrief, SegmentBrief, TalkBrief


def plan_talk_prompt(topic: str) -> str:
    return f"""
תכנן הרצאת TED בנושא "{topic}".
החזר JSON בלבד לפי TalkBrief.
בחר 3-5 נקודות מפתח, קהל יעד וטון.
אל תחשב target_words: הקוד מחשב אותו לפי דקות.
""".strip()


def gather_talk_prompt(brief: TalkBrief) -> str:
    points = "\n".join(f"- {p}" for p in brief.key_points)
    return f"""
מצא מידע אמין ורלוונטי להרצאה בנושא "{brief.topic}".
נקודות:
{points}
החזר עובדות, נתונים ודוגמאות שימושיות עם הקשר ברור.
""".strip()


def write_talk_prompt(
    brief: TalkBrief,
    context: str,
    previous_script: str = "",
    critique_feedback: str = "",
    human_feedback: str = "",
) -> str:
    return f"""
כתוב תסריט מלא להרצאת TED בנושא "{brief.topic}".
קהל: {brief.target_audience}
טון: {brief.tone}
נקודות חובה: {", ".join(brief.key_points)}

מחקר:
{context}

גרסה קודמת:
{previous_script}

הערות critic:
{critique_feedback}

משוב אדם:
{human_feedback}

החזר רק את גוף התסריט. פתח ב-hook, פתח את הרעיונות עם דוגמאות וסיים
במסר ברור/קריאה לפעולה. אל תסתמך על הפרומפט כדי לעמוד בתקציב המילים;
הקוד אוכף אותו.
""".strip()


def critique_talk_prompt(brief: TalkBrief, script: str, length_note: str) -> str:
    return f"""
אתה critic מקצועי להרצאות TED.
בדוק את התסריט בנושא "{brief.topic}".
בדוק hook, זרימה, כיסוי נקודות, התאמה לקהל, סיום וחזרות.
הערת אורך שנבדקה בקוד:
{length_note}

החזר JSON בלבד לפי CritiqueResult:
approved, score (1-10), issues, suggestions, summary.

תסריט:
{script}
""".strip()


def plan_episode_prompt(topic: str) -> str:
    return f"""
תכנן פרק פודקאסט דו-שיח בנושא "{topic}".
החזר JSON בלבד לפי EpisodeBrief.
צור 3-5 segments. לכל segment: index, title, focus, weight.
הקוד יחלק את תקציב המילים, לכן target_words של segment אינו נקבע על ידך.
""".strip()


def research_segment_prompt(topic: str, segment: SegmentBrief) -> str:
    return f"""
מצא מידע אמין עבור קטע "{segment.title}" בפרק על "{topic}".
מיקוד: {segment.focus}
החזר עובדות, נתונים ודוגמאות שאפשר לשלב בשיחה.
""".strip()


def write_segment_prompt(
    topic: str,
    segment: SegmentBrief,
    research_notes: str,
    speakers: list[str],
    critique_feedback: str = "",
) -> str:
    names = " ו-".join(speakers[:2])
    return f"""
כתוב את הקטע "{segment.title}" בפרק פודקאסט על "{topic}".
מיקוד: {segment.focus}
תקציב: {segment.target_words} מילים.
מחקר:
{research_notes}
הערות תיקון:
{critique_feedback}

כתוב כדיאלוג טבעי בין {names}, עם שורות בפורמט:
{speakers[0]}: ...
{speakers[1]}: ...
אל תסתמך על המודל כדי לעמוד באורך; הקוד יבדוק ויחתוך חריגה.
""".strip()


def critique_episode_prompt(
    brief: EpisodeBrief, full_episode: str, length_note: str
) -> str:
    return f"""
אתה עורך פודקאסטים. בדוק את הפרק השלם בנושא "{brief.topic}".
בדוק זרימה בין קטעים, מעברים, חזרות, עקביות הדוברים, פתיחה וסיום.
אורך שנבדק בקוד:
{length_note}

החזר JSON בלבד לפי CritiqueResult.

פרק:
{full_episode}
""".strip()
