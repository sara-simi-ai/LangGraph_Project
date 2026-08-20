// components/Chat.jsx
// ===================
// תיבת צ'אט: מציגה היסטוריית הודעות ומאפשרת הקלדת נושא
// Props:
//   messages  — מערך הודעות [{id, role, text}]
//   onSubmit  — קולבק בשליחת נושא
//   disabled  — חסימת קלט בזמן עיבוד
//   loading   — הצגת spinner

import { useState, useRef, useEffect } from "react";

export default function Chat({ messages, onSubmit, disabled, loading }) {
  const [input, setInput] = useState("");       // טקסט שהמשתמש מקליד
  const bottomRef = useRef(null);               // ref לגלילה אוטומטית למטה

  // גלול לתחתית הצ'אט בכל עדכון הודעות
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  // שליחת ההודעה
  const handleSend = () => {
    const trimmed = input.trim();
    if (!trimmed || disabled) return;    // אל תשלח הודעה ריקה
    onSubmit(trimmed);                   // העבר לאפליקציה הראשית
    setInput("");                        // נקה את שדה הקלט
  };

  // שליחה גם עם Enter (ללא Shift)
  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <div className="chat-container">
      {/* כותרת */}
      <div className="chat-header">
        <span className="chat-header-icon">📓</span>
        <span className="chat-header-title">NotebookLM Agent</span>
      </div>

      {/* אזור הודעות */}
      <div className="chat-messages">
        {messages.map((msg) => (
          <div
            key={msg.id}
            className={`chat-bubble ${msg.role === "user" ? "bubble-user" : "bubble-assistant"}`}
          >
            {/* עיבוד פשוט של **bold** */}
            <span
              dangerouslySetInnerHTML={{
                __html: msg.text
                  .replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>") // bold
                  .replace(/\n/g, "<br/>"),                          // שורות חדשות
              }}
            />
          </div>
        ))}

        {/* Spinner בזמן טעינה */}
        {loading && (
          <div className="chat-bubble bubble-assistant loading-bubble">
            <span className="dot-flashing" />
          </div>
        )}

        {/* anchor לגלילה אוטומטית */}
        <div ref={bottomRef} />
      </div>

      {/* שורת קלט */}
      <div className="chat-input-row">
        <input
          className="chat-input"
          type="text"
          placeholder={disabled ? "ממתין לתשובה..." : "הקלד נושא לחיפוש..."}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          disabled={disabled}          // נעל בזמן עיבוד
        />
        <button
          className="chat-send-btn"
          onClick={handleSend}
          disabled={disabled || !input.trim()}
          aria-label="שלח"
        >
          {/* חץ שליחה */}
          ➤
        </button>
      </div>
    </div>
  );
}
