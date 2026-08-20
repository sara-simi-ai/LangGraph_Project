// components/Summary.jsx
// ======================
// שלב ג' — הצגת סיכום המקורות המאושרים
// Props:
//   summary  — מחרוזת הסיכום שה-Agent יצר
//   onReset  — קולבק לחזרה לתחילת החיפוש

export default function Summary({ summary, onReset }) {
  // המרת markdown פשוט ל-HTML לתצוגה נאה
  const formatSummary = (text) =>
    text
      .replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>")  // **bold**
      .replace(/\n/g, "<br/>");                           // שורות חדשות

  return (
    <div className="summary-container">
      {/* כותרת */}
      <div className="summary-header">
        <h2 className="summary-title">📄 סיכום מקורות מאושרים</h2>
      </div>

      {/* תוכן הסיכום */}
      <div
        className="summary-body"
        dangerouslySetInnerHTML={{ __html: formatSummary(summary) }}
      />

      {/* כפתור חיפוש חדש */}
      <button className="btn-reset" onClick={onReset}>
        🔄 חיפוש חדש
      </button>
    </div>
  );
}
