# NotebookLM + LangGraph Studio

הפרויקט המקורי נשמר ומורחב כך שהוא כולל את ה-Studio הנדרש:

- Research + Human-in-the-loop לבחירת מקורות — שלבי א'/ב' הקיימים.
- **TED Studio** — graph ב-LangGraph עם writer↔critic, `interrupt()` ואישור אנושי, ואחסון checkpoints ב-SQLite.
- **Podcast Studio** — graph שונה מבנית: `Send` fan-out למחקר מקבילי, תקציב מילים דינמי, כתיבה לפי קטעים, critique/revise לפרק השלם ואישור אנושי.
- **Audio graph נפרד** — parsing של דוברים, TTS רב-דוברים ב-ElevenLabs ואישור אודיו עצמאי.
- FastAPI API + React UI.
- LangGraph Studio דרך `langgraph.json`.
- LangSmith tracing אופציונלי.

## עלויות

הקוד אינו דורש חשבון PRO.

הפרויקט משתמש בממשקי Free Tier:
- Gemini 2.5 Flash-Lite — Free tier.
- Tavily — Free Researcher tier.
- ElevenLabs — Free tier.
- LangSmith — חשבון חינמי מספיק לתצפית מקומית.

לכל השירותים יש מכסות. אין בקוד חיוב אוטומטי.

## מבנה

```text
LangGraph_Project/
├── backend/
│   ├── agent.py
│   ├── prompts.py
│   ├── server.py
│   ├── requirements.txt
│   ├── .env.example
│   ├── langgraph.json
│   └── studio/
│       ├── schemas.py
│       ├── word_utils.py
│       ├── prompts.py
│       ├── talk_graph.py
│       ├── podcast_graph.py
│       ├── audio_graph.py
│       └── tts.py
└── frontend/
    └── React + Vite
```

## התקנה

### Backend

```bash
cd backend
python -m venv .venv
```

Windows:

```bash
.venv\Scripts\activate
```

Linux/macOS:

```bash
source .venv/bin/activate
```

```bash
pip install -r requirements.txt
copy .env.example .env
```

פתח את `.env` והכנס את המפתחות שלך.

### Frontend

בטרמינל נוסף:

```bash
cd frontend
npm install
npm run dev
```

פתח:

```text
http://localhost:5173
```

### Backend

```bash
cd backend
python server.py
```

API:

```text
http://127.0.0.1:8000/docs
```

## מפתחות חינמיים

### Gemini

צור API key ב-Google AI Studio והכנס:

```text
GOOGLE_API_KEY=...
```

המודל ברירת המחדל הוא:

```text
gemini-2.5-flash-lite
```

### Tavily

צור API key בחשבון החינמי והכנס:

```text
TAVILY_API_KEY=...
```

הקוד משתמש ב-`basic` כברירת מחדל כדי לחסוך מכסה.

### ElevenLabs

צור API key בחשבון החינמי והכנס:

```text
ELEVENLABS_API_KEY=...
```

הספק מוסתר מאחורי `TTSProvider`, והברירת מחדל היא ElevenLabs.

אם Voice ID מסוים אינו זמין בחשבון שלך, החלף אותו ב-`.env`:

```text
ELEVENLABS_HOST_VOICE_ID=...
ELEVENLABS_GUEST_VOICE_ID=...
ELEVENLABS_NARRATOR_VOICE_ID=...
```

## TED Studio

הגרף:

```text
START
  ↓
plan_talk
  ↓
gather_context
  ↓
write_talk
  ↓
critique_script
  ├── approved → human_review
  └── rejected  → revise → write_talk
                         ↑
                         └── loop
  ↓
human approval
  ├── approve → END
  └── reject  → revise
```

אורך התסריט נבדק בקוד באמצעות `count_words` ו-`in_range`, ולא רק באמצעות prompt.

האישור האנושי נעשה באמצעות `interrupt()`.

## Podcast Studio

הארכיטקטורה בכוונה שונה מה-TED:

```text
plan_episode
      ↓
 Send fan-out
  ↙  ↓  ↘
research_segment ...
  ↘  ↓  ↙
 Send fan-out
  ↙  ↓  ↘
write_segment ...
      ↓
assemble_episode
      ↓
critique_episode
      ↓
revise_episode ↺
      ↓
human_review
```

תקציב המילים מחושב בקוד לפי משקל כל קטע:

```text
dynamic_segment_budget(...)
```

ולא נמסר למודל כאילו הוא אחראי לעמוד בתקציב.

## Audio graph

זה graph עצמאי:

```text
prepare_audio
      ↓
synthesize_audio
      ↓
human_audio_review
      ├── approve → END
      └── reject  → synthesize_audio
```

הגרף מפרק תסריט רב-דוברים לשורות ומייצר TTS עם Voice ID שונה לכל דובר.

## LangGraph Studio

מתוך `backend`:

```bash
langgraph dev
```

הקונפיגורציה נמצאת ב:

```text
backend/langgraph.json
```

היא חושפת שלושה graphs:

- `ted_studio`
- `podcast_studio`
- `audio_studio`

LangGraph Studio הוא כלי פיתוח/הדגמה; אין צורך לפרוס את הפרויקט לענן כדי להציג את הגרפים.

## LangSmith

LangSmith אינו חובה להרצת האפליקציה.

כדי להפעיל tracing:

```text
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=...
LANGSMITH_PROJECT=langgraph-studio-project
```

ללא המפתחות האלה הגרפים עדיין עובדים.

## דרישות הפרויקט מול הקוד

| דרישה | מימוש |
|---|---|
| Python + FastAPI | `backend/server.py` |
| LangGraph | שלושת הגרפים תחת `backend/studio/` |
| TED linear graph | `talk_graph.py` |
| `TalkBrief` | `schemas.py` |
| `CritiqueResult` | `schemas.py` |
| writer ↔ critic loop | `talk_graph.py` |
| `count_words` | `word_utils.py` |
| אכיפת אורך בקוד | `talk_graph.py` + `word_utils.py` |
| `interrupt()` | TED + Podcast + Audio |
| SQLite checkpointer | `SqliteSaver` |
| TTS Protocol | `tts.py` |
| ElevenLabs | `ElevenLabsProvider` |
| Podcast `Send` fan-out | `podcast_graph.py` |
| dynamic word budget | `dynamic_segment_budget` |
| `write_segment` | `podcast_graph.py` |
| whole-episode critique/revise | `podcast_graph.py` |
| independent audio graph | `audio_graph.py` |
| multi-speaker TTS | `audio_graph.py` + `tts.py` |
| LangGraph Studio | `langgraph.json` |
| LangSmith | environment-based tracing |
| React UI | `frontend/` |

## בדיקה מהירה לפני הגשה

1. הפעל backend.
2. הפעל frontend.
3. בחר `Studio`.
4. הרץ TED.
5. ודא שמתקבל תסריט ומופיע מסך אישור.
6. אשר אותו.
7. הפק אודיו.
8. אשר את האודיו.
9. הרץ Podcast.
10. פתח `langgraph dev` והראה את שלושת הגרפים.
11. אם יש LangSmith key, הפעל tracing והראה trace.

## אבטחה

`.env` אינו חלק מההגשה. השתמש ב-`.env.example`.

אין להעלות API keys ל-GitHub או ל-ZIP. אם מפתח שהיה בקובץ המקורי כבר נחשף, יש לבטל/להחליף אותו וליצור מפתח חדש.


### הערת מכסת TTS

ברירת המחדל של הדוגמאות קצרה יחסית (`TED_TARGET_MINUTES=4`, `PODCAST_TARGET_MINUTES=5`) כדי לא לבזבז את מכסת ה-TTS החינמית. אפשר להגדיל את הערכים ב-`.env` אם נשארה מכסה.
