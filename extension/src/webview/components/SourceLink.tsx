import * as React from "react";

// Acquired once per webview; VS Code only allows a single call.
declare function acquireVsCodeApi(): { postMessage: (message: unknown) => void };
const vscode = acquireVsCodeApi();

interface SourceLinkProps {
  filePath: string;
  line?: number;
  label?: string;
}

/** A clickable file:line reference that opens the file in the editor at
 * that line, via a postMessage round trip to the extension host (only the
 * extension host can call vscode.window.showTextDocument). */
export function SourceLink({ filePath, line, label }: SourceLinkProps): JSX.Element {
  const text = label ?? `${filePath}${line ? `:${line}` : ""}`;
  return (
    <a
      href="#"
      className="cp-source-link"
      onClick={(e) => {
        e.preventDefault();
        vscode.postMessage({ command: "openFile", file: filePath, line });
      }}
    >
      {text}
    </a>
  );
}
