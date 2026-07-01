import * as React from "react";

interface CodeBlockProps {
  code: string;
  language?: string;
  maxLines?: number;
}

export function CodeBlock({ code, maxLines = 30 }: CodeBlockProps): JSX.Element {
  const lines = code.split("\n");
  const truncated = lines.length > maxLines;
  const shown = truncated ? lines.slice(0, maxLines).join("\n") + "\n// ..." : code;
  return (
    <pre className="cp-code-block">
      <code>{shown}</code>
    </pre>
  );
}
