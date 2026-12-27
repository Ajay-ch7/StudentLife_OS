# StudentLife OS for OpenClaw

Lets [OpenClaw](https://docs.openclaw.ai) read and plan with your StudentLife OS workspace.

| File | Purpose |
| --- | --- |
| `studentlife_mcp.py` | MCP server that passes tool calls to the StudentLife OS API |
| `workspace/AGENTS.md` | Standing instructions for the agent |
| `workspace/skills/studentlife/SKILL.md` | Steps for planning, scheduling, email and job preparation |
| `openclaw.json` | OpenClaw settings: local access only, no shell, file or browser tools |
| `run.py` | Starts OpenClaw with these settings |

## Set up

1. Install the project with `pip install -r requirements-dev.txt`, and set `GEMINI_API_KEY` in `.env`.
2. Install Node.js 24.16 or newer in the 24 series, or 26.1 or newer. Then run `npm install -g openclaw@2026.12.22`.
3. Start the app with `python start.py`.

## Use

```bash
python openclaw/run.py ask "What should I focus on today?"
```

For the web chat, run `python openclaw/run.py gateway`, then `python openclaw/run.py dashboard` in a second terminal.

In demo mode, OpenClaw has its own workspace. Open http://localhost:5173/?workspace=openclaw-local-workspace to see it in the browser.

To check the connection, run `python openclaw/run.py mcp doctor studentlife --probe`.

Settings are copied to `~/.openclaw-studentlife/state` on first use. After changing `openclaw.json` here, delete the copy there.

## Limits

- OpenClaw works only while it is running on your computer, and it is not part of the hosted demo.
- It shares your Gemini quota, and one question can take several AI calls.
- Set it up for one trusted person. Do not expose it to the internet.
