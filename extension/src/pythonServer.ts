import * as cp from "child_process";
import * as vscode from "vscode";
import { ContextPilotClient } from "./client";

const HEALTH_POLL_INTERVAL_MS = 300;
const HEALTH_POLL_TIMEOUT_MS = 20000;
const MAX_RESTARTS = 3;

/**
 * Finds a Python interpreter, spawns `contextpilot serve --api`, and keeps
 * it alive for the lifetime of the extension — restarting it (a bounded
 * number of times) if it crashes, and killing it on deactivate.
 */
export class PythonServerManager {
  private process: cp.ChildProcess | undefined;
  private restarts = 0;
  private readonly outputChannel: vscode.OutputChannel;

  constructor(
    private readonly workspaceRoot: string,
    private readonly port: number,
  ) {
    this.outputChannel = vscode.window.createOutputChannel("ContextPilot Server");
  }

  private resolvePythonPath(): string {
    const configured = vscode.workspace.getConfiguration("contextpilot").get<string>("pythonPath");
    if (configured) {
      return configured;
    }
    // Prefer a `contextpilot` binary already on PATH (the common case once
    // `pip install contextpilot` has been run); fall back to `python3 -m contextpilot`.
    return "contextpilot";
  }

  async start(): Promise<void> {
    const binary = this.resolvePythonPath();
    this.outputChannel.appendLine(
      `Starting ContextPilot API server: ${binary} serve --api --port ${this.port} --path ${this.workspaceRoot}`,
    );

    this.process = cp.spawn(
      binary,
      ["serve", "--api", "--port", String(this.port), "--path", this.workspaceRoot],
      { cwd: this.workspaceRoot },
    );

    this.process.stdout?.on("data", (data) => this.outputChannel.append(data.toString()));
    this.process.stderr?.on("data", (data) => this.outputChannel.append(data.toString()));

    this.process.on("exit", (code) => {
      this.outputChannel.appendLine(`ContextPilot server exited with code ${code}`);
      this.process = undefined;
      if (this.restarts < MAX_RESTARTS) {
        this.restarts += 1;
        this.outputChannel.appendLine(`Restarting (attempt ${this.restarts}/${MAX_RESTARTS})...`);
        void this.start();
      }
    });

    this.process.on("error", (err) => {
      this.outputChannel.appendLine(`Failed to start ContextPilot server: ${err.message}`);
      vscode.window.showErrorMessage(
        "ContextPilot couldn't start its Python backend. Make sure `pip install contextpilot` " +
          "has been run, or set `contextpilot.pythonPath` in settings.",
      );
    });

    await this.waitUntilHealthy();
  }

  private async waitUntilHealthy(): Promise<void> {
    const client = new ContextPilotClient(`http://127.0.0.1:${this.port}`, this.workspaceRoot);
    const deadline = Date.now() + HEALTH_POLL_TIMEOUT_MS;
    while (Date.now() < deadline) {
      if (await client.health()) {
        this.outputChannel.appendLine("ContextPilot server is healthy.");
        return;
      }
      await new Promise((resolve) => setTimeout(resolve, HEALTH_POLL_INTERVAL_MS));
    }
    this.outputChannel.appendLine("Timed out waiting for ContextPilot server to become healthy.");
  }

  stop(): void {
    this.restarts = MAX_RESTARTS; // prevent auto-restart on an intentional stop
    this.process?.kill();
    this.process = undefined;
  }

  show(): void {
    this.outputChannel.show();
  }
}
