import * as React from "react";
import { Convention } from "../../client";

export function ConventionRule({ convention }: { convention: Convention }): JSX.Element {
  return (
    <div className="cp-convention-rule">
      <div className="cp-convention-header">
        <span className="cp-convention-category">{convention.category}</span>
        <span className="cp-convention-confidence">
          {Math.round(convention.confidence * 100)}% · n={convention.sample_size}
        </span>
      </div>
      <div className="cp-convention-text">{convention.rule}</div>
      {convention.examples.length > 0 && (
        <div className="cp-convention-examples">
          {convention.examples.slice(0, 3).map((ex, i) => (
            <code key={i}>{ex}</code>
          ))}
        </div>
      )}
    </div>
  );
}
