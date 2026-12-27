# StudentLife OS

An AI assistant that turns a student's emails, coursework, calendar and job search into one plan, and asks before it acts.

Paste a course email and it becomes a task with a deadline. Schedule an interview that clashes with a study block, and the system proposes moving the study block to a free slot. Nothing is rescheduled or sent until you approve it.

![The approvals page: an interview clash has produced a plan to move a study block, waiting for approval](docs/approvals.png)

## What it does

- **Inbox to tasks.** Extracts tasks and deadlines from emails and documents, skips duplicates, and flags calendar clashes.
- **Planning across agents.** One orchestrator collects context from the inbox, schedule, coding-practice and job agents, makes a single AI call, and produces one combined plan.
- **Human approval.** Sending email, rescheduling and submitting applications wait in an approval queue, on the website or in Telegram.
- **Job pipeline.** Parses a job description, scores the match against your profile and coding practice, and drafts a statement of purpose from facts in your profile.
- **Coding practice.** Tracks solved LeetCode problems and builds a practice plan for each application.
- **Telegram alerts.** Connect your own chat to hear about new tasks and schedule clashes, and approve plans from your phone.
- **OpenClaw agent.** Connect [OpenClaw](https://openclaw.ai) on your own computer and plan by chatting. It uses the app's tools through an MCP connector, and it cannot approve its own requests.
- **Explanations.** Ask the Telegram bot `/why` to hear the reasoning behind a decision.

## How it works

```mermaid
flowchart LR
    W[React website] --> A[FastAPI]
    T[Telegram bot] --> A
    C[OpenClaw on your computer] -- MCP connector --> A
    A --> O[Orchestrator]
    O --> S[Context from 4 agents]
    S --> D[(SQLite)]
    O --> G[Gemini]
    G --> V[Schema validation]
    V --> R{High impact?}
    R -- yes --> Q[Approval queue]
    R -- no --> X[Tool layer]
    Q -- approved --> X
    X --> D
    X --> E[Gmail, Calendar, Telegram]
```

Design decisions worth a look:

- **The model never touches the database.** It returns JSON that must pass a Pydantic schema. Only registered tools write data. See [backend/app/tools](backend/app/tools).
- **Callers cannot approve their own actions.** The API that runs tools can only file a request. Approval is a separate step, and each request runs once. See [approval_actions.py](backend/app/services/approval_actions.py).
- **Email text is untrusted input.** It is wrapped in marked blocks in prompts, and secrets are redacted first. See [prompt_builder.py](backend/app/services/prompt_builder.py).
- **Telegram chats are linked by one-time codes.** The bot answers only the chat a workspace has connected, and incoming webhooks must carry a secret. See [telegram_link.py](backend/app/services/telegram_link.py).
- **Scheduling clashes are found by code, not by the model.** See [orchestrator.py](backend/app/services/orchestrator.py).
- **It keeps working without AI.** With no key, no quota left or an invalid answer, a small rule-based engine replies in the same schemas. It also keeps tests fast and free. See [offline_ai.py](backend/app/integrations/offline_ai.py).

**Stack:** Python 3.12, FastAPI, SQLAlchemy, Pydantic, SQLite, React 18, TypeScript, Vite, Gemini, Docker, GitHub Actions.

## Run it locally

You need Python 3.12+ and Node.js 20.19+.

```bash
git clone https://github.com/Ajay-ch7/StudentLife_OS.git
cd StudentLife_OS

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
npm --prefix frontend ci

python start.py
```

Open http://localhost:5173. API docs are at http://localhost:8000/docs.

To explore with sample data, run `python scripts/seed_demo_data.py`. It replaces your current local workspace.

### Optional integrations

Copy `.env.example` to `.env` and fill in what you want.

| Integration | Setup | Without it |
| --- | --- | --- |
| Gemini | `GEMINI_API_KEY` | Built-in rules handle extraction and drafts |
| Gmail and Google Calendar | Put an OAuth `credentials.json` in the root, then run `python scripts/connect_google.py` | Sending is simulated |
| Telegram | Create a bot with [@BotFather](https://t.me/BotFather), set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_MOCK_MODE=false`, then press **Connect Telegram** in Settings | Messages are simulated |
| LeetCode | Add your username under Settings | No automatic sync |

### Use it with OpenClaw

![OpenClaw adds an interview and asks for approval to move a clashing study block](frontend/src/assets/openclaw-chat.png)

[openclaw/](openclaw) holds the MCP connector, the agent's instructions and a locked-down configuration. With the app running:

```bash
python openclaw/run.py ask "What should I focus on today?"
```

See [openclaw/README.md](openclaw/README.md) for setup.

## Test

```bash
pytest
npm --prefix frontend run lint
npm --prefix frontend run build
```

CI runs these on every pull request, then builds the Docker image and checks that it starts.

## Deploy the demo

The Docker image serves the website and API from one process, in demo mode:

- Each visitor gets a private workspace with fictional data. It is deleted after 24 hours, or sooner if the server restarts.
- Gmail and Google Calendar are never contacted. Telegram messages go only to a chat the visitor connected.
- If the free AI quota runs out, built-in rules take over.
- Requests that can use AI are rate limited.

On [Render](https://render.com), choose **New > Blueprint** and select this repository. [render.yaml](render.yaml) contains the settings, and it asks for `GEMINI_API_KEY` and `TELEGRAM_BOT_TOKEN`. Both are optional. The Telegram webhook registers itself on startup.

## Limits

- Outside demo mode the app is built for one person and has no login. Keep it on your own machine.
- Your data is stored locally in SQLite, but text you ask the AI to process is sent to Gemini when a key is set.
- Demo workspaces are disposable, and the rate limiter works for a single server process only.

## Project layout

```text
backend/app/   API routes, services, agent tools, integrations, database models
agents/        Agent workflows (email to action, briefing, jobs, coding practice)
openclaw/      MCP connector, instructions and settings for OpenClaw
frontend/      React website
scripts/       Google connection, demo data, diagnostics
tests/         Unit, workflow and API tests
```
