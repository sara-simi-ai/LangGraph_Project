// components/SourcePicker.jsx
// ===========================
// שלב ב' — Human in the Loop
// מציג רשימת מקורות עם checkboxes; המשתמש בוחר ולוחץ "אשר"
// Props:
//   sources   — מערך מקורות [{title, url, summary}]
//   onApprove — קולבק עם מערך אינדקסים מאושרים

import { useState } from "react";

export default function SourcePicker({ sources, onApprove }) {
  // מערך בוליאני: האם כל מקור מסומן
  const [checked, setChecked] = useState(
    () => sources.map(() => true)   // ברירת מחדל: כולם מסומנים
  );

  // החלפת מצב checkbox בודד
  const toggle = (i) => {
    setChecked((prev) => prev.map((v, idx) => (idx === i ? !v : v)));
  };

  // בחירת/ביטול הכל
  const toggleAll = () => {
    const allChecked = checked.every(Boolean);
    setChecked(sources.map(() => !allChecked));
  };

  // שליחת האינדקסים המסומנים
  const handleApprove = () => {
    const selected = checked
      .map((v, i) => (v ? i : null))
      .filter((i) => i !== null);   // רק אינדקסים של מסומנים
    onApprove(selected);
  };

  const selectedCount = checked.filter(Boolean).length; // כמה נבחרו

  return (
    <div className="picker-container">
      {/* כותרת */}
      <div className="picker-header">
        <h2 className="picker-title">🔍 בחר מקורות לכלול</h2>
        <p className="picker-sub">
          נמצאו <strong>{sources.length}</strong> מקורות. בחר אילו לאשר:
        </p>
      </div>

      {/* כפתור בחר/בטל הכל */}
      <button className="btn-select-all" onClick={toggleAll}>
        {checked.every(Boolean) ? "✗ בטל הכל" : "✓ בחר הכל"}
      </button>

      {/* רשימת המקורות */}
      <div className="sources-list">
        {sources.map((src, i) => (
          <div
            key={i}
            className={`source-card ${checked[i] ? "source-card--selected" : ""}`}
            onClick={() => toggle(i)}    // לחיצה על הכרטיסייה מסמנת/מבטלת
          >
            {/* Checkbox */}
            <input
              type="checkbox"
              className="source-checkbox"
              checked={checked[i]}
              onChange={() => toggle(i)}
              onClick={(e) => e.stopPropagation()} // מנע bubble
            />

            <div className="source-info">
              {/* כותרת המקור */}
              <p className="source-title">
                {src.title || src.url}
              </p>

              {/* URL קישור */}
              <a
                href={src.url}
                className="source-url"
                target="_blank"
                rel="noopener noreferrer"
                onClick={(e) => e.stopPropagation()} // לחיצה על הקישור לא מסמנת
              >
                🔗 {src.url}
              </a>

              {/* תיאור קצר */}
              {src.summary && (
                <p className="source-summary">{src.summary}</p>
              )}
            </div>
          </div>
        ))}
      </div>

      {/* כפתור אישור */}
      <button
        className="btn-approve"
        onClick={handleApprove}
        disabled={selectedCount === 0}  // לא ניתן לאשר 0 מקורות
      >
        ✅ אשר {selectedCount} מקורות
      </button>
    </div>
  );
}
