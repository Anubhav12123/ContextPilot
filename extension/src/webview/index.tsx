import * as React from "react";
import { createRoot } from "react-dom/client";
import { ContextPilotClient } from "../client";
import { ArchitecturePanel } from "./ArchitecturePanel";
import { ConventionPanel } from "./ConventionPanel";
import { QAPanel } from "./QAPanel";
import "./styles.css";

interface ContextPilotWindowConfig {
  panel: "qa" | "convention" | "architecture";
  apiBaseUrl: string;
  repoPath: string;
}

declare global {
  interface Window {
    __CONTEXTPILOT__: ContextPilotWindowConfig;
  }
}

const config = window.__CONTEXTPILOT__;
const client = new ContextPilotClient(config.apiBaseUrl, config.repoPath);

function App(): JSX.Element {
  switch (config.panel) {
    case "qa":
      return <QAPanel client={client} />;
    case "convention":
      return <ConventionPanel client={client} />;
    case "architecture":
      return <ArchitecturePanel client={client} />;
    default:
      return <div>Unknown panel: {config.panel}</div>;
  }
}

const container = document.getElementById("root");
if (container) {
  createRoot(container).render(<App />);
}
