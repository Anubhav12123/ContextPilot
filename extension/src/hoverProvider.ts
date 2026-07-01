import * as vscode from "vscode";
import { ContextPilotClient } from "./client";

/** Hovering over a function/class name shows its purpose (docstring), last
 * change (commit message), and how many places call it — all pulled from
 * the ContextPilot index, not from re-parsing the file on the fly. */
export class ContextPilotHoverProvider implements vscode.HoverProvider {
  constructor(private readonly client: ContextPilotClient) {}

  async provideHover(
    document: vscode.TextDocument,
    position: vscode.Position,
  ): Promise<vscode.Hover | undefined> {
    const range = document.getWordRangeAtPosition(position, /[A-Za-z_][A-Za-z0-9_]*/);
    if (!range) {
      return undefined;
    }
    const word = document.getText(range);
    if (word.length < 3) {
      return undefined;
    }

    let contexts;
    try {
      contexts = await this.client.symbolContext(word);
    } catch {
      return undefined;
    }
    if (!contexts || contexts.length === 0) {
      return undefined;
    }

    const markdown = new vscode.MarkdownString();
    markdown.isTrusted = true;
    for (const ctx of contexts.slice(0, 2)) {
      markdown.appendMarkdown(`**${ctx.symbol.kind} \`${ctx.symbol.name}\`** — ${ctx.symbol.file_path}:${ctx.symbol.start_line}\n\n`);
      if (ctx.symbol.signature) {
        markdown.appendCodeblock(ctx.symbol.signature, ctx.symbol.file_path.split(".").pop());
      }
      if (ctx.symbol.docstring) {
        markdown.appendMarkdown(`${ctx.symbol.docstring}\n\n`);
      }
      markdown.appendMarkdown(
        `_${ctx.call_sites.length} call site(s) found in this codebase_` +
          (ctx.change_history.length > 0
            ? ` · last changed: "${ctx.change_history[0].summary ?? ctx.change_history[0].message.split("\n")[0]}"`
            : "") +
          "\n\n---\n\n",
      );
    }
    return new vscode.Hover(markdown, range);
  }
}
