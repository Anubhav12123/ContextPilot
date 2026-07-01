import * as React from "react";
import { useState } from "react";
import { ArchitectureResponse, ContextPilotClient } from "../client";

/** Look up a module/file and see: indexed documentation about it, plus
 * every commit that touched it (with LLM- or extractively-summarized
 * one-line rationale) — the "why is this built this way?" panel. */
export function ArchitecturePanel({ client }: { client: ContextPilotClient }): JSX.Element {
  const [query, setQuery] = useState("");
  const [result, setResult] = useState<ArchitectureResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function lookup(): Promise<void> {
    if (!query.trim() || loading) return;
    setLoading(true);
    setError(null);
    try {
      setResult(await client.architecture(query.trim()));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="cp-panel cp-architecture-panel">
      <div className="cp-input-row">
        <input
          className="cp-text-input"
          value={query}
          placeholder="src/auth/ or sessions.py"
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") void lookup();
          }}
        />
        <button className="cp-button" onClick={() => void lookup()} disabled={loading}>
          {loading ? "…" : "Explain"}
        </button>
      </div>
      {error && <div className="cp-error">{error}</div>}
      {result && (
        <div className="cp-architecture-result">
          {result.documentation.length > 0 && (
            <>
              <h4>Documentation</h4>
              {result.documentation.map((d, i) => (
                <div key={i} className="cp-doc-entry">
                  <strong>{d.file_or_module}</strong> <span className="cp-doc-source">({d.source})</span>
                  <p>{d.text.slice(0, 300)}</p>
                </div>
              ))}
            </>
          )}
          {result.commits.length > 0 && (
            <>
              <h4>Related commits</h4>
              <ul className="cp-commit-list">
                {result.commits.map((c, i) => (
                  <li key={i}>
                    <code>{c.commit_hash.slice(0, 10)}</code> {c.summary ?? c.message.split("\n")[0]}
                  </li>
                ))}
              </ul>
            </>
          )}
          {result.documentation.length === 0 && result.commits.length === 0 && (
            <div className="cp-empty-state">No architecture context found for this path yet.</div>
          )}
        </div>
      )}
    </div>
  );
}
