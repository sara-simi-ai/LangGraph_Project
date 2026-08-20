import { useState } from "react";
import Chat from "./components/Chat";
import SourcePicker from "./components/SourcePicker";
import Summary from "./components/Summary";
import StudioPanel from "./components/StudioPanel";

const API_BASE = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

export default function App() {
  const [view, setView] = useState("research");
  const [phase, setPhase] = useState("chat");
  const [messages, setMessages] = useState([
    {
      id: 1,
      role: "assistant",
      text: "שלום! אני NotebookLM Agent 📓\nאספק לך מקורות מידע איכותיים על כל נושא שתבחר.",
    },
  ]);
  const [threadId, setThreadId] = useState(null);
  const [sources, setSources] = useState([]);
  const [summary, setSummary] = useState("");

  const addMessage = (role, text) =>
    setMessages((prev) => [
      ...prev,
      { id: Date.now() + Math.random(), role, text },
    ]);

  const handleTopicSubmit = async (topic) => {
    addMessage("user", topic);
    addMessage("assistant", `⏳ מחפש מקורות בנושא: **${topic}**...`);
    setPhase("loading");
    try {
      const res = await fetch(`${API_BASE}/start`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ topic }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || `Server error: ${res.status}`);
      setThreadId(data.thread_id);
      setSources(data.sources);
      addMessage("assistant", `✅ מצאתי **${data.sources.length} מקורות**. בחר אילו לכלול.`);
      setPhase("hitl");
    } catch (err) {
      addMessage("assistant", `❌ שגיאה: ${err.message}`);
      setPhase("chat");
    }
  };

  const handleApprove = async (selectedIndices) => {
    setPhase("loading");
    try {
      const res = await fetch(`${API_BASE}/approve`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ thread_id: threadId, approved_indices: selectedIndices }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || `Server error: ${res.status}`);
      setSummary(data.summary);
      addMessage("assistant", "✅ הסיכום מוכן!");
      setPhase("summary");
    } catch (err) {
      addMessage("assistant", `❌ שגיאה: ${err.message}`);
      setPhase("hitl");
    }
  };

  const reset = () => {
    setPhase("chat");
    setThreadId(null);
    setSources([]);
    setSummary("");
    setMessages([
      { id: Date.now(), role: "assistant", text: "מוכן לחיפוש חדש! מה תרצה לחקור?" },
    ]);
  };

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">📓 NotebookLM + Studio</div>
        <div className="top-actions">
          <button className={view === "research" ? "top-active" : ""} onClick={() => setView("research")}>
            Research
          </button>
          <button className={view === "studio" ? "top-active" : ""} onClick={() => setView("studio")}>
            🎙️ Studio
          </button>
        </div>
      </header>

      {view === "studio" ? (
        <StudioPanel />
      ) : (
        <div className="app-layout">
          <div className="chat-panel">
            <Chat
              messages={messages}
              onSubmit={handleTopicSubmit}
              disabled={phase !== "chat"}
              loading={phase === "loading"}
            />
          </div>

          <div className="right-panel">
            {phase === "hitl" && <SourcePicker sources={sources} onApprove={handleApprove} />}
            {phase === "summary" && <Summary summary={summary} onReset={reset} />}
            {(phase === "chat" || phase === "loading") && (
              <div className="empty-panel">
                <div className="empty-icon">📓</div>
                <p className="empty-title">Research Assistant</p>
                <p className="empty-sub">
                  חקור מקורות או עבור ל-Studio כדי ליצור הרצאת TED או פודקאסט.
                </p>
                <button className="studio-entry" onClick={() => setView("studio")}>
                  🎙️ פתח Studio
                </button>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
