import * as vscode from "vscode";
import { ContextPilotClient } from "./client";

type IndexState = "indexing" | "indexed" | "stale" | "error";

/** Status bar item showing indexing status and statistics. Clicking it
 * triggers a re-index. */
export class ContextPilotStatusBar {
  private readonly item: vscode.StatusBarItem;

  constructor(private readonly client: ContextPilotClient) {
    this.item = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Right, 100);
    this.item.command = "contextpilot.indexWorkspace";
    this.item.show();
    this.setState("indexing");
  }

  setState(state: IndexState): void {
    switch (state) {
      case "indexing":
        this.item.text = "$(sync~spin) ContextPilot: indexing...";
        this.item.tooltip = "ContextPilot is building the codebase index";
        break;
      case "indexed":
        this.item.text = "$(check) ContextPilot";
        this.item.tooltip = "Codebase indexed — click to re-index";
        break;
      case "stale":
        this.item.text = "$(warning) ContextPilot: stale";
        this.item.tooltip = "Index may be out of date — click to re-index";
        break;
      case "error":
        this.item.text = "$(error) ContextPilot: error";
        this.item.tooltip = "ContextPilot backend isn't responding";
        break;
    }
  }

  async refresh(): Promise<void> {
    try {
      const stats = await this.client.indexStatus();
      this.item.tooltip = `${stats.file_count} files, ${stats.chunk_count} chunks, ${stats.symbol_count} symbols indexed`;
      this.setState(stats.index_health === "healthy" ? "indexed" : "stale");
    } catch {
      this.setState("error");
    }
  }

  dispose(): void {
    this.item.dispose();
  }
}
