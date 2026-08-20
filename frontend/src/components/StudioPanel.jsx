import { useState } from "react";

const API_BASE = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

export default function StudioPanel() {
  const [mode, setMode] = useState("talk");
  const [topic, setTopic] = useState("");
  const [threadId, setThreadId] = useState(null);
  const [draft, setDraft] = useState("");
  const [result, setResult] = useState("");
  const [audioUrl, setAudioUrl] = useState(null);
  const [status, setStatus] = useState("idle");
  const [error, setError] = useState("");

  const start = async () => {
    if (!topic.trim()) return;
    setStatus("loading");
    setError("");
    setResult("");
    setAudioUrl(null);

    try {
      const endpoint = mode === "talk" ? "/studio/talk/start" : "/studio/podcast/start";
      const res = await fetch(`${API_BASE}${endpoint}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ topic }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || `Server error ${res.status}`);

      setThreadId(data.thread_id);
      const interrupt = data.interrupts?.[0]?.value;
      setDraft(interrupt?.script || interrupt?.episode || data.episode || "");
      setStatus(data.status);
      if (data.final_script || data.final_episode) {
        setResult(data.final_script || data.final_episode);
      }
    } catch (e) {
      setError(e.message);
      setStatus("idle");
    }
  };

  const resume = async (approved) => {
    if (!threadId) return;
    setStatus("loading");
    setError("");

    try {
      const endpoint =
        mode === "talk" ? "/studio/talk/resume" : "/studio/podcast/resume";
      const res = await fetch(`${API_BASE}${endpoint}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          thread_id: threadId,
          approved,
          feedback: approved ? "" : "שפר את התסריט לפי הערות ה-critic והמשתמש.",
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || `Server error ${res.status}`);

      const interrupt = data.interrupts?.[0]?.value;
      setDraft(interrupt?.script || interrupt?.episode || data.episode || "");
      setStatus(data.status);
      if (data.final_script || data.final_episode) {
        setResult(data.final_script || data.final_episode);
      }
    } catch (e) {
      setError(e.message);
      setStatus("awaiting_human_approval");
    }
  };

  const createAudio = async () => {
    const script = result || draft;
    if (!script.trim()) return;
    setStatus("audio_loading");
    setError("");

    try {
      const res = await fetch(`${API_BASE}/studio/audio/start`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          script,
          speakers: mode === "podcast" ? ["Host", "Guest"] : ["Narrator"],
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || `Server error ${res.status}`);

      setThreadId(data.thread_id);
      setAudioUrl(data.audio_url ? `${API_BASE}${data.audio_url}` : null);
      setStatus(data.status);
    } catch (e) {
      setError(e.message);
      setStatus("completed");
    }
  };

  const resumeAudio = async (approved) => {
    if (!threadId) return;
    setStatus("audio_loading");

    try {
      const res = await fetch(`${API_BASE}/studio/audio/resume`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          thread_id: threadId,
          approved,
          feedback: approved ? "" : "הפק את האודיו מחדש.",
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || `Server error ${res.status}`);
      setAudioUrl(data.audio_url ? `${API_BASE}${data.audio_url}` : null);
      setStatus(data.status);
    } catch (e) {
      setError(e.message);
      setStatus("audio_loading");
    }
  };

  const isApproval = status === "awaiting_human_approval";
  const isAudioApproval = status === "awaiting_human_approval" && audioUrl;

  return (
    <div className="studio-panel">
      <div className="studio-header">
        <div>
          <h2>🎙️ Studio</h2>
          <p>הרצאת TED ופודקאסט — LangGraph עם אישור אנושי ו-TTS</p>
        </div>
        <div className="studio-tabs">
          <button className={mode === "talk" ? "active" : ""} onClick={() => setMode("talk")}>
            TED
          </button>
          <button className={mode === "podcast" ? "active" : ""} onClick={() => setMode("podcast")}>
            Podcast
          </button>
        </div>
      </div>

      <div className="studio-start">
        <input
          value={topic}
          onChange={(e) => setTopic(e.target.value)}
          placeholder="נושא ליצירה..."
          disabled={status === "loading" || status === "audio_loading"}
        />
        <button onClick={start} disabled={!topic.trim() || status === "loading"}>
          צור {mode === "talk" ? "הרצאת TED" : "פרק פודקאסט"}
        </button>
      </div>

      {error && <div className="studio-error">❌ {error}</div>}

      {draft && (
        <div className="studio-card">
          <h3>{isApproval ? "👤 אישור אנושי" : "תוצר"}</h3>
          <pre className="studio-script">{draft}</pre>
          {isApproval && !isAudioApproval && (
            <div className="studio-actions">
              <button onClick={() => resume(true)}>✅ אישור</button>
              <button className="secondary" onClick={() => resume(false)}>🔄 תיקון</button>
            </div>
          )}
        </div>
      )}

      {result && (
        <div className="studio-card">
          <h3>✅ תוצר מאושר</h3>
          <pre className="studio-script">{result}</pre>
          <button onClick={createAudio} disabled={status === "audio_loading"}>
            🔊 הפק אודיו ב-ElevenLabs
          </button>
        </div>
      )}

      {audioUrl && (
        <div className="studio-card">
          <h3>🎧 אודיו</h3>
          <audio controls src={audioUrl} />
          {isAudioApproval && (
            <div className="studio-actions">
              <button onClick={() => resumeAudio(true)}>✅ אשר אודיו</button>
              <button className="secondary" onClick={() => resumeAudio(false)}>🔄 הפק מחדש</button>
            </div>
          )}
        </div>
      )}

      {status === "loading" && <p className="studio-loading">⏳ הגרף עובד...</p>}
      {status === "audio_loading" && <p className="studio-loading">⏳ מפיק אודיו...</p>}
    </div>
  );
}
