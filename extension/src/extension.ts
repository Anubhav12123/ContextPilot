import * as vscode from "vscode";
import { ContextPilotClient } from "./client";
import { ContextPilotHoverProvider } from "./hoverProvider";
import { PythonServerManager } from "./pythonServer";
import { ContextPilotStatusBar } from "./statusBar";
import { ContextPilotWebviewProvider } from "./webviewProvider";

let serverManager: PythonServerManager | undefined;
let statusBar: ContextPilotStatusBar | undefined;

export async function activate(context: vscode.ExtensionContext): Promise<void> {
  const workspaceFolder = vscode.workspace.workspaceFolders?.[0];
  if (!workspaceFolder) {
    return; // ContextPilot needs an open folder to index.
  }
  const repoPath = workspaceFolder.uri.fsPath;
  const config = vscode.workspace.getConfiguration("contextpilot");
  const port = config.get<number>("apiPort", 8765);
  const apiBaseUrl = `http://127.0.0.1:${port}`;

  serverManager = new PythonServerManager(repoPath, port);
  await serverManager.start();

  const client = new ContextPilotClient(apiBaseUrl, repoPath);

  statusBar = new ContextPilotStatusBar(client);
  context.subscriptions.push({ dispose: () => statusBar?.dispose() });

  context.subscriptions.push(
    vscode.window.registerWebviewViewProvider(
      "contextpilot.qaPanel",
      new ContextPilotWebviewProvider(context.extensionUri, "qa", apiBaseUrl, repoPath),
    ),
    vscode.window.registerWebviewViewProvider(
      "contextpilot.conventionPanel",
      new ContextPilotWebviewProvider(context.extensionUri, "convention", apiBaseUrl, repoPath),
    ),
    vscode.window.registerWebviewViewProvider(
      "contextpilot.architecturePanel",
      new ContextPilotWebviewProvider(context.extensionUri, "architecture", apiBaseUrl, repoPath),
    ),
  );

  context.subscriptions.push(
    vscode.languages.registerHoverProvider({ scheme: "file" }, new ContextPilotHoverProvider(client)),
  );

  context.subscriptions.push(
    vscode.commands.registerCommand("contextpilot.indexWorkspace", async () => {
      statusBar?.setState("indexing");
      await vscode.window.withProgress(
        { location: vscode.ProgressLocation.Notification, title: "ContextPilot: indexing workspace..." },
        async () => {
          await client.triggerIndex();
        },
      );
      await statusBar?.refresh();
      vscode.window.showInformationMessage("ContextPilot: indexing complete.");
    }),

    vscode.commands.registerCommand("contextpilot.askQuestion", async () => {
      const question = await vscode.window.showInputBox({ prompt: "Ask ContextPilot about this codebase" });
      if (!question) return;
      const answer = await client.ask(question);
      const doc = await vscode.workspace.openTextDocument({ content: answer.answer, language: "markdown" });
      await vscode.window.showTextDocument(doc, { preview: true });
    }),

    vscode.commands.registerCommand("contextpilot.checkConventions", async () => {
      const editor = vscode.window.activeTextEditor;
      if (!editor) {
        vscode.window.showWarningMessage("Open a file to check its conventions.");
        return;
      }
      const code = editor.selection.isEmpty ? editor.document.getText() : editor.document.getText(editor.selection);
      const language = editor.document.languageId;
      const violations = await client.checkConventions(code, language);
      if (violations.length === 0) {
        vscode.window.showInformationMessage("ContextPilot: no convention violations found.");
        return;
      }
      const diagnostics = violations
        .filter((v) => v.line !== null)
        .map((v) => {
          const line = (v.line ?? 1) - 1;
          const range = new vscode.Range(line, 0, line, 200);
          return new vscode.Diagnostic(range, v.suggestion, vscode.DiagnosticSeverity.Warning);
        });
      const collection = vscode.languages.createDiagnosticCollection("contextpilot");
      collection.set(editor.document.uri, diagnostics);
      context.subscriptions.push(collection);
    }),

    vscode.commands.registerCommand("contextpilot.findSimilarCode", async () => {
      const editor = vscode.window.activeTextEditor;
      const snippet = editor && !editor.selection.isEmpty ? editor.document.getText(editor.selection) : undefined;
      const query = snippet ?? (await vscode.window.showInputBox({ prompt: "Describe or paste the code pattern" }));
      if (!query) return;
      const results = await client.findSimilar(query);
      const items = results.map((r) => ({
        label: `${r.file_path}:${r.start_line}-${r.end_line}`,
        description: r.symbol_name ?? "",
        result: r,
      }));
      const picked = await vscode.window.showQuickPick(items, { placeHolder: "Similar code found in this repo" });
      if (picked) {
        const uri = vscode.Uri.file(`${repoPath}/${picked.result.file_path}`);
        const doc = await vscode.workspace.openTextDocument(uri);
        const openEditor = await vscode.window.showTextDocument(doc);
        const position = new vscode.Position(picked.result.start_line - 1, 0);
        openEditor.revealRange(new vscode.Range(position, position), vscode.TextEditorRevealType.InCenter);
      }
    }),

    vscode.commands.registerCommand("contextpilot.showArchitecture", async () => {
      const editor = vscode.window.activeTextEditor;
      const defaultPath = editor ? vscode.workspace.asRelativePath(editor.document.uri) : "";
      const target = await vscode.window.showInputBox({
        prompt: "File or module to explain",
        value: defaultPath,
      });
      if (!target) return;
      const arch = await client.architecture(target);
      const lines = [
        `# Architecture: ${target}`,
        "",
        ...arch.documentation.map((d) => `## ${d.file_or_module}\n${d.text}`),
        "",
        "## Related commits",
        ...arch.commits.map((c) => `- \`${c.commit_hash.slice(0, 10)}\` ${c.summary ?? c.message.split("\n")[0]}`),
      ];
      const doc = await vscode.workspace.openTextDocument({ content: lines.join("\n"), language: "markdown" });
      await vscode.window.showTextDocument(doc, { preview: true });
    }),

    vscode.commands.registerCommand("contextpilot.restartServer", async () => {
      serverManager?.stop();
      serverManager = new PythonServerManager(repoPath, port);
      await serverManager.start();
      await statusBar?.refresh();
    }),
  );

  await statusBar.refresh();

  if (config.get<boolean>("autoIndexOnStartup", true)) {
    await vscode.commands.executeCommand("contextpilot.indexWorkspace");
  }
}

export function deactivate(): void {
  serverManager?.stop();
}
