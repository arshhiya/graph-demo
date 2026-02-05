import { useState } from 'react';
import Charts from './charts';

export default function App() {
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [messages, setMessages] = useState<
    { role: 'user' | 'assistant'; text: string }[]
  >([
    {
      role: 'assistant',
      text: 'Ask a question and I will show the graph.'
    }
  ]);
  const [graphUrl, setGraphUrl] = useState<string | null>(null);

  const runQuery = async () => {
    if (!input.trim() || loading) return;
    const query = input.trim();
    setInput('');
    setMessages((prev) => [...prev, { role: 'user', text: query }]);
    setLoading(true);

    try {
      const res = await fetch('http://localhost:8000/api/query', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query })
      });
      const payload = await res.json();
      setGraphUrl(payload.graphUrl || '/api/graph/html');
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: payload.message || 'Here is the visualization.'
        }
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: 'Could not reach the backend. Is FastAPI running?'
        }
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ padding: 20, fontFamily: 'Arial' }}>
      <h2>Neo4j Demo Chat</h2>
      <div
        style={{
          border: '1px solid #e5e7eb',
          borderRadius: 8,
          padding: 12,
          marginBottom: 16,
          maxWidth: 720
        }}
      >
        <div style={{ minHeight: 120, marginBottom: 12 }}>
          {messages.map((m, i) => (
            <div
              key={`${m.role}-${i}`}
              style={{
                marginBottom: 8,
                color: m.role === 'user' ? '#1f2937' : '#0f172a'
              }}
            >
              <strong>{m.role === 'user' ? 'You' : 'Assistant'}:</strong>{' '}
              {m.text}
            </div>
          ))}
        </div>
        <div style={{ display: 'flex', gap: 8 }}>
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') runQuery();
            }}
            placeholder="Example: Show me the service dependencies"
            style={{
              flex: 1,
              padding: '8px 10px',
              border: '1px solid #d1d5db',
              borderRadius: 6
            }}
          />
          <button
            onClick={runQuery}
            disabled={loading}
            style={{
              padding: '8px 14px',
              borderRadius: 6,
              border: 'none',
              background: loading ? '#94a3b8' : '#2563eb',
              color: 'white',
              cursor: loading ? 'not-allowed' : 'pointer'
            }}
          >
            {loading ? 'Loading...' : 'Send'}
          </button>
        </div>
      </div>

      <Charts graphUrl={graphUrl} />
    </div>
  );
}
