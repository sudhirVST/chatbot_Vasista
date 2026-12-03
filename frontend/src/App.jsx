import { useEffect, useRef, useState } from "react";
import "./App.css";

const API_BASE = "/api";

const SAMPLE_QUERIES = [
  "What is the temperature in Visakhapatnam now?",
  "Any heavy-rain warning for Coastal Andhra Pradesh today?",
  "Will it be hot in Hyderabad this week?",
];

function splitMessageAndSource(text, fallbackSource) {
  const lines = text.split("\n");
  const mainLines = [];
  const infoLines = [];
  const footerRe = /^[-*\s*]*(Source|Observation\/Issue time|Official link|Note)\b/i;
  for (const line of lines) {
    const trimmed = line.trim();
    const cleaned = trimmed.replace(/^[-*\s*]+/, "");
    if (footerRe.test(cleaned)) {
      infoLines.push(trimmed);
    } else {
      mainLines.push(line);
    }
  }
  const mainText = mainLines.join("\n").trim();
  const infoText =
    infoLines.length > 0
      ? infoLines.join("\n")
      : fallbackSource
        ? `Source: ${fallbackSource}`
        : "";
  return { mainText, infoText };
}

export default function App() {
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      text: "Namaste! Ask me about current temperatures, forecasts, or IMD weather alerts across India.",
      source: "IMD",
    },
  ]);
  const [openInfoIdx, setOpenInfoIdx] = useState({});
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [sessionId, setSessionId] = useState(null);
  const [health, setHealth] = useState(null);
  const bottomRef = useRef(null);

  useEffect(() => {
    fetch(`${API_BASE}/health`)
      .then((r) => r.json())
      .then((d) => setHealth(d))
      .catch(() => setHealth({ status: "offline" }));
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  async function sendMessage(text) {
    const trimmed = text.trim();
    if (!trimmed || loading) return;

    setMessages((prev) => [...prev, { role: "user", text: trimmed }]);
    setInput("");
    setLoading(true);

    try {
      const res = await fetch(`${API_BASE}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: trimmed,
          session_id: sessionId,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || "Request failed");
      }
      if (data.session_id) setSessionId(data.session_id);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text: data.reply,
          source: data.source || "IMD",
        },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text: `Error: ${err.message}. Make sure the FastAPI server is running on http://127.0.0.1:8000.`,
          source: "System",
        },
      ]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="app">
      <header className="header">
        <div>
          <h1>Mausam Agent</h1>
          <p className="subtitle">IMD Weather &amp; Alerts Assistant</p>
        </div>
        <span className={`badge ${health?.status === "ok" ? "online" : "offline"}`}>
          {health?.status === "ok" ? `API Online (${health.fast_model})` : "API Offline"}
        </span>
      </header>

      <div className="chips">
        {SAMPLE_QUERIES.map((q) => (
          <button key={q} className="chip" onClick={() => sendMessage(q)} disabled={loading}>
            {q}
          </button>
        ))}
      </div>

      <main className="chat">
        {messages.map((m, idx) => {
          const { mainText, infoText } =
            m.role === "assistant"
              ? splitMessageAndSource(m.text, m.source)
              : { mainText: m.text, infoText: "" };
          const isOpen = !!openInfoIdx[idx];
          return (
            <div key={idx} className={`msg ${m.role}`}>
              <div className="bubble">
                <div className="bubble-row">
                  <div className="text">{mainText}</div>
                  {m.role === "assistant" && infoText && (
                    <button
                      type="button"
                      className="info-btn"
                      title="Show source & disclaimer"
                      onClick={() =>
                        setOpenInfoIdx((prev) => ({ ...prev, [idx]: !prev[idx] }))
                      }
                    >
                      i
                    </button>
                  )}
                </div>
                {isOpen && infoText && <div className="info-panel">{infoText}</div>}
              </div>
            </div>
          );
        })}
        {loading && (
          <div className="msg assistant">
            <div className="bubble typing">Checking IMD data...</div>
          </div>
        )}
        <div ref={bottomRef} />
      </main>

      <form
        className="composer"
        onSubmit={(e) => {
          e.preventDefault();
          sendMessage(input);
        }}
      >
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask about temperature, forecast, or alerts in India..."
          disabled={loading}
        />
        <button type="submit" disabled={loading || !input.trim()}>
          Send
        </button>
      </form>
    </div>
  );
}
