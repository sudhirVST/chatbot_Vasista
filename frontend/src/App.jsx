import { useState } from 'react'

const STARTER_PROMPTS = [
  'How many facilities are there?',
  'Is facility Sid found?',
  'List the first 5 facilities',
]

export default function App() {
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      text: 'Hi! I am Vasi, your digital assistant.',
      meta: 'ready',
    },
  ])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)

  async function sendMessage(textToSend) {
    const trimmed = (textToSend ?? input).trim()
    if (!trimmed || loading) return

    setMessages((prev) => [...prev, { role: 'user', text: trimmed }])
    if (!textToSend) setInput('')
    setLoading(true)

    try {
      const res = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: trimmed }),
      })
      const data = await res.json()
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: data.reply || 'No response received.',
          meta: data.tool_used ? `${data.source} · ${data.tool_used}` : data.source,
        },
      ])
    } catch {
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: 'Could not reach the Vasi backend server.',
          meta: 'error',
        },
      ])
    } finally {
      setLoading(false)
    }
  }

  function handleSubmit(e) {
    e.preventDefault()
    sendMessage()
  }

  return (
    <div className="app">
      <header className="header">
        <div>
          <h1>Vasi</h1>
          <p>Apache OFBiz Facility Assistant (Read-Only)</p>
        </div>
      </header>

      <div className="chips">
        {STARTER_PROMPTS.map((prompt) => (
          <button
            key={prompt}
            type="button"
            className="chip"
            onClick={() => sendMessage(prompt)}
            disabled={loading}
          >
            {prompt}
          </button>
        ))}
      </div>

      <main className="chat-box">
        {messages.map((m, idx) => (
          <div key={idx} className={`msg ${m.role}`}>
            <div className="bubble">
              <pre>{m.text}</pre>
              {m.meta && <span className="meta">{m.meta}</span>}
            </div>
          </div>
        ))}
        {loading && (
          <div className="msg assistant">
            <div className="bubble">Thinking...</div>
          </div>
        )}
      </main>

      <form className="input-row" onSubmit={handleSubmit}>
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask about OFBiz facilities..."
          disabled={loading}
        />
        <button type="submit" disabled={loading || !input.trim()}>
          Send
        </button>
      </form>
    </div>
  )
}
