# agent.py
# ========
# שלב א' + ב': הגדרת Agent
# עם Gemini כמודל ו-TavilySearch ככלי חיפוש

import os                                               # גישה למשתני סביבה
import re                                               # ביטויים רגולריים לחילוץ URLs
import asyncio                                          # הרצה אסינכרונית

from langchain.agents import create_agent              # הפונקציה שהמורה לימדה
from langchain_google_genai import ChatGoogleGenerativeAI  # מודל Gemini
from langchain_tavily import TavilySearch              # כלי חיפוש Tavily
from langgraph.checkpoint.memory import InMemorySaver  # שמירת זיכרון בין פניות (checkpointer)
from langchain_core.messages import HumanMessage       # הודעת משתמש

from dotenv import load_dotenv
from prompts import build_research_prompt, build_summary_prompt

load_dotenv()  # טוען את משתני הסביבה מקובץ .env

# ─── פונקציית עזר: הגנה מפני שגיאת 429 (Resource Exhausted) ──────────────────
async def invoke_with_retry(agent_instance, input_data, config, max_attempts=5, delay=15):
    for attempt in range(max_attempts):
        try:
            # ניסיון להריץ את ה-Agent
            return await agent_instance.ainvoke(input_data, config=config)
        except Exception as e:

            print(f"❌ The exact error is: {str(e)}")

            # אם נתקלנו בחסימת קצב של המסלול החינמי
            if "429" in str(e) or "RESOURCE_EXHAUSTED" in str(e):
                print(f"⚠️ Free trial limit reached. Waiting {delay} seconds (attempt {attempt + 1}/{max_attempts})...")
                await asyncio.sleep(delay)
            else:
                # שגיאה אחרת - תקרוס כדי שנדע מה היא
                raise e
    raise RuntimeError("Max retry attempts reached. Please check your API usage and limits.")

# ─── System Prompts moved to prompts.py ────────────────────────────────────────


# ─── יצירת ה-Agent (שלב א') ──────────────────────────────────────────────────

def create_research_agent(topic: str):
    """
    מחזיר agent מוכן להרצה עם system prompt מותאם לנושא.
    כל פעם שמתחיל חיפוש חדש, ניצור Agent חדש עם checkpointer ריק.
    
    Args:
        topic: הנושא לחיפוש (משמש לבנייה של ה-system prompt)
    """
    # הגדרת המודל — Gemini-2.5-flash-lite הוא מהיר וחסכוני, מתאים ל-HITL
    model = ChatGoogleGenerativeAI(
        model="gemini-2.5-flash-lite",                      # מודל מהיר וחסכוני
        google_api_key=os.environ["GOOGLE_API_KEY"],   # מפתח API ממשתנה סביבה
        max_retries=6,              # אם יש שגיאה, הוא ינסה שוב עד 6 פעמים
        timeout=60,                 # זמן מקסימלי להמתנה לבקשה
    )

    # הגדרת כלי החיפוש — TavilySearch עם הגדרות מתקדמות לחיפוש מעמיק
    tavily_tool = TavilySearch(
        max_results=3,                                 # עד 3 תוצאות לחיפוש
        search_depth="advanced",                       # חיפוש מעמיק
        tavily_api_key=os.environ["TAVILY_API_KEY"],   # מפתח API ממשתנה סביבה
    )

    # בנייה של system prompt מותאם לנושא
    system_prompt = build_research_prompt(topic)

    # יצירת ה-Agent עם המודל והכלי, ו-checkpointer בזיכרון
    agent = create_agent(
        model,                                         # המודל
        tools=[tavily_tool],                           # רשימת הכלים
        system_prompt=system_prompt,                   # prompt מותאם לנושא
        checkpointer=InMemorySaver(),                  # checkpointer לניהול זיכרון
    )

    return agent, tavily_tool   # מחזיר גם את הכלי לשימוש חוזר


# ─── פונקציה: חילוץ מקורות מהטקסט ───────────────────────────────────────────

def extract_sources(text: str) -> list[dict]:
    """
    מחלץ מקורות מובנים מהתשובה של ה-Agent.
    מחפש דפוס: Title / URL / Summary שה-Agent מחזיר.
    """
    sources = []
    lines = text.split("\n")               # פיצול לשורות
    current = None                          # מקור שנבנה כרגע

    for line in lines:
        line = line.strip()
        if not line:
            continue                        # דלג על שורות ריקות

        # זיהוי שורת כותרת (Title:)
        if re.match(r"^(Title:|^\d+\.|[-*])", line, re.IGNORECASE):
            if current:
                sources.append(current)    # שמור מקור קודם
            title = re.sub(r"^(Title:|\d+\.|[-*])\s*", "", line, flags=re.IGNORECASE).strip()
            current = {"title": title, "url": "", "summary": ""}

        # זיהוי שורת URL
        elif re.match(r"^(URL:|https?://)", line, re.IGNORECASE):
            if current:
                url_match = re.search(r"https?://[^\s\)\"\']+", line)
                if url_match:
                    current["url"] = url_match.group(0).rstrip(".,;)")

        # זיהוי שורת סיכום (Summary:)
        elif re.match(r"^Summary:", line, re.IGNORECASE):
            if current:
                current["summary"] = re.sub(r"^Summary:\s*", "", line, flags=re.IGNORECASE).strip()

        # שורה המכילה URL בלבד (fallback)
        elif current and not current["url"]:
            url_match = re.search(r"https?://[^\s\)\"\']+", line)
            if url_match:
                current["url"] = url_match.group(0).rstrip(".,;)")

    if current:                             # אל תשכח את המקור האחרון
        sources.append(current)

    # fallback: אם לא נמצא מבנה מסודר — חלץ URLs ישירות
    if not sources:
        urls = re.findall(r"https?://[^\s\)\"\']+", text)
        sources = [{"title": url, "url": url, "summary": ""} for url in urls]

    return sources


# ─── פונקציה: הרצת Agent חיפוש (שלב א') ─────────────────────────────────────

async def run_research(topic: str, thread_id: str) -> dict:
    """
    מריץ את ה-Agent לחיפוש מקורות בנושא נתון.
    מקבל את הנושא ומזהה השיחה (thread_id) לשמירת state.
    מחזיר את הטקסט הגולמי של ה-Agent ורשימת המקורות שחולצו ממנו.
    """
    agent, _ = create_research_agent(topic)    # יצירת agent חדש לכל חיפוש עם topic-specific prompt

    # config עם thread_id — ה-checkpointer ישתמש בו לשמירת state
    config = {"configurable": {"thread_id": thread_id}}

    # # הרצת ה-Agent — ainvoke = async invoke
    # result = await agent.ainvoke(
    #     {"messages": [HumanMessage(content=f"Research the topic: {topic}")]},
    #     config=config,
    # )

    # החלפת השורה הישנה בפונקציית העזר המוגנת:
    result = await invoke_with_retry(
        agent_instance=agent,
        input_data={"messages": [HumanMessage(content=f"Research the topic: {topic}")]},
        config=config
    )

    # חילוץ ההודעה האחרונה (תשובת ה-Agent)
    last_message = result["messages"][-1]
    raw_text = last_message.content       # טקסט התשובה

    # חילוץ מקורות מהטקסט
    sources = extract_sources(raw_text)

    return {
        "raw_text": raw_text,             # טקסט גולמי לצורך debug
        "sources": sources,               # מקורות מפורמטים
    }


# ─── פונקציה: הרצת Agent סיכום (שלב ב' — אחרי HITL) ─────────────────────────

async def run_summary(topic: str, approved_sources: list[dict], thread_id: str) -> str:
    """
    מריץ Agent שני לסיכום המקורות המאושרים.
    מקבל רשימת מקורות שהמשתמש אישר ומחזיר סיכום.

    כאן מסתיים שלב ב' — אחרי שהמשתמש בחר מה לכלול.
    """
    model = ChatGoogleGenerativeAI(
        model="gemini-2.5-flash-lite",
        google_api_key=os.environ["GOOGLE_API_KEY"],
    )

    # בנייה של system prompt מותאם לנושא מה-prompts module
    system_prompt = build_summary_prompt(topic)

    # Agent ייעודי לסיכום — ללא כלי חיפוש, רק LLM
    summary_agent = create_agent(
        model,
        tools=[],                                      # אין כלים — רק LLM
        system_prompt=system_prompt,                   # prompt מותאם לנושא
        checkpointer=InMemorySaver(),                  # checkpointer נפרד לסיכום
    )

    # בניית רשימת המקורות להודעת המשתמש
    sources_text = "\n".join(
        f"{i+1}. Title: {s['title']}\n   URL: {s['url']}\n   Summary: {s.get('summary', '')}"
        for i, s in enumerate(approved_sources)
    )

    config = {"configurable": {"thread_id": f"{thread_id}_summary"}}  # thread נפרד לסיכום


    # החלפת השורה הישנה בפונקציית העזר המוגנת גם כאן:
    result = await invoke_with_retry(
        agent_instance=summary_agent,
        input_data={"messages": [HumanMessage(content=f"Summarize these approved sources:\n\n{sources_text}")]},
        config=config
    )

    return result["messages"][-1].content             # תשובת הסיכום
