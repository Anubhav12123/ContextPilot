# ContextPilot

AI-powered codebase memory, right in your editor. ContextPilot indexes your
codebase, git history, and docs, then gives you:

- **Codebase Q&A** — ask anything about the open workspace, get a grounded
  answer with clickable source citations.
- **Convention Checker** — paste code, see it checked against naming and
  error-handling conventions actually extracted from the rest of the repo.
- **Architecture Map** — look up a file or module and see indexed
  documentation plus every commit that touched it.
- **Hover provider** — hover any function or class to see its purpose, last
  change, and how many places call it.

The same index also powers a standalone [MCP server](https://modelcontextprotocol.io)
(`contextpilot serve --mcp`), so Claude Code, Cursor, and any other
MCP-compatible AI tool get the same codebase memory outside the editor too.

## Requirements

This extension is a thin client over the `contextpilot` Python package:

```bash
pip install contextpilot
```

The extension spawns and manages `contextpilot serve --api` for you on
activation — no manual server management needed. If `contextpilot` isn't on
your `PATH`, set `contextpilot.pythonPath` in settings.

## Getting started

1. Install this extension and `pip install contextpilot`.
2. Open a workspace folder. ContextPilot indexes it automatically
   (`contextpilot.autoIndexOnStartup`, on by default).
3. Open the ContextPilot icon in the activity bar and ask a question.

Full project documentation: https://github.com/Anubhav12123/contextpilot
