import * as vscode from "vscode";

export type PanelKind = "qa" | "convention" | "architecture";

/**
 * Hosts the shared React bundle (webview-dist/main.js) inside a sidebar
 * webview view. The webview calls the FastAPI backend directly via
 * `fetch()` against `http://127.0.0.1:<port>` — the CSP below explicitly
 * allows that one origin, so no message-passing round trip through the
 * extension host is needed for API calls.
 */
export class ContextPilotWebviewProvider implements vscode.WebviewViewProvider {
  constructor(
    private readonly extensionUri: vscode.Uri,
    private readonly panel: PanelKind,
    private readonly apiBaseUrl: string,
    private readonly repoPath: string,
  ) {}

  resolveWebviewView(webviewView: vscode.WebviewView): void {
    webviewView.webview.options = {
      enableScripts: true,
      localResourceRoots: [vscode.Uri.joinPath(this.extensionUri, "webview-dist")],
    };
    webviewView.webview.html = this.renderHtml(webviewView.webview);

    webviewView.webview.onDidReceiveMessage(async (message: { command: string; file?: string; line?: number }) => {
      if (message.command === "openFile" && message.file) {
        const uri = vscode.Uri.file(`${this.repoPath}/${message.file}`);
        const doc = await vscode.workspace.openTextDocument(uri);
        const editor = await vscode.window.showTextDocument(doc);
        if (message.line) {
          const position = new vscode.Position(Math.max(0, message.line - 1), 0);
          editor.selection = new vscode.Selection(position, position);
          editor.revealRange(new vscode.Range(position, position), vscode.TextEditorRevealType.InCenter);
        }
      }
    });
  }

  private renderHtml(webview: vscode.Webview): string {
    const scriptUri = webview.asWebviewUri(vscode.Uri.joinPath(this.extensionUri, "webview-dist", "main.js"));
    const nonce = String(Math.random()).slice(2);
    const config = JSON.stringify({ panel: this.panel, apiBaseUrl: this.apiBaseUrl, repoPath: this.repoPath });

    return `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta http-equiv="Content-Security-Policy" content="
    default-src 'none';
    style-src ${webview.cspSource} 'unsafe-inline';
    script-src 'nonce-${nonce}';
    connect-src ${this.apiBaseUrl};
  " />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
</head>
<body>
  <div id="root"></div>
  <script nonce="${nonce}">window.__CONTEXTPILOT__ = ${config};</script>
  <script nonce="${nonce}" src="${scriptUri}"></script>
</body>
</html>`;
  }
}
