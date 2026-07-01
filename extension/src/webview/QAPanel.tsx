import * as React from "react";
import { useState } from "react";
import { AskAnswer, ContextPilotClient } from "../client";
import { SourceLink } from "./components/SourceLink";

interface Message {
  role: "user" | "assistant";
  text: string;
  sources?: AskAnswer["sources"];
}

/** The Codebase Q&A chat panel — the flagship panel: type a question about
 * the open workspace, get a grounded answer with clickable source
 * citations. */
export function QAPanel({ client }: { client: ContextPilotClient }): JSX.Element {
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(): Promise<void> {
    const question = input.trim();
    if (!question || loading) return;
    setInput("");
    setError(null);
    setMessages((prev) => [...prev, { role: "user", text: question }]);
    setLoading(true);
    try {
      const answer = await client.ask(question);
      setMessages((prev) => [...prev, { role: "assistant", text: answer.answer, sources: answer.sources }]);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="cp-panel cp-qa-panel">
      <div className="cp-messages">
        {messages.length === 0 && (
          <div className="cp-empty-state">
            Ask anything about this codebase — architecture, conventions, or why a piece of code
            exists. Answers are grounded in the actual indexed code and git history.
          </div>
        )}
        {messages.map((m, i) => (
          <div key={i} className={`cp-message cp-message-${m.role}`}>
            <div className="cp-message-text">{m.text}</div>
            {m.sources && m.sources.length > 0 && (
              <div className="cp-sources">
                {m.sources.map((s, j) => (
                  <SourceLink key={j} filePath={s.file_path} line={s.start_line} label={`${s.file_path}:${s.start_line}`} />
                ))}
              </div>
            )}
          </div>
        ))}
        {loading && <div className="cp-message cp-message-assistant cp-loading">Thinking…</div>}
        {error && <div className="cp-error">{error}</div>}
      </div>
      <div className="cp-input-row">
        <input
          className="cp-text-input"
          value={input}
          placeholder="Why is the auth module structured this way?"
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") void submit();
          }}
        />
        <button className="cp-button" onClick={() => void submit()} disabled={loading}>
          Ask
        </button>
      </div>
    </div>
  );
}
