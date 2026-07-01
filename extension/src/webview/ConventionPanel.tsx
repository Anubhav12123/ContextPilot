import * as React from "react";
import { useState } from "react";
import { ContextPilotClient, ConventionViolation } from "../client";

const LANGUAGES = ["python", "typescript", "javascript", "go", "rust", "java", "cpp"];

/** Paste or type code, check it against conventions extracted from the rest
 * of the codebase, and see violations with suggested fixes inline. */
export function ConventionPanel({ client }: { client: ContextPilotClient }): JSX.Element {
  const [code, setCode] = useState("");
  const [language, setLanguage] = useState("python");
  const [violations, setViolations] = useState<ConventionViolation[] | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function check(): Promise<void> {
    if (!code.trim() || loading) return;
    setLoading(true);
    setError(null);
    try {
      const result = await client.checkConventions(code, language);
      setViolations(result);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="cp-panel cp-convention-panel">
      <div className="cp-toolbar">
        <select value={language} onChange={(e) => setLanguage(e.target.value)}>
          {LANGUAGES.map((lang) => (
            <option key={lang} value={lang}>
              {lang}
            </option>
          ))}
        </select>
        <button className="cp-button" onClick={() => void check()} disabled={loading}>
          {loading ? "Checking…" : "Check Conventions"}
        </button>
      </div>
      <textarea
        className="cp-code-input"
        value={code}
        placeholder="Paste a function or file to check against this codebase's conventions..."
        onChange={(e) => setCode(e.target.value)}
        rows={12}
      />
      {error && <div className="cp-error">{error}</div>}
      {violations !== null && (
        <div className="cp-violations">
          {violations.length === 0 ? (
            <div className="cp-success">No convention violations found.</div>
          ) : (
            violations.map((v, i) => (
              <div key={i} className="cp-violation">
                <div className="cp-violation-header">
                  {v.convention.category} {v.line ? `(line ${v.line})` : ""}
                </div>
                <div className="cp-violation-excerpt">
                  <code>{v.excerpt}</code>
                </div>
                <div className="cp-violation-suggestion">{v.suggestion}</div>
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
}
