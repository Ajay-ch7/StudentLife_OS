"""Run OpenClaw with the StudentLife OS tools.

    python openclaw/run.py ask "What should I do today?"
    python openclaw/run.py chat                 # terminal chat
    python openclaw/run.py gateway              # keeps OpenClaw running
    python openclaw/run.py dashboard            # web chat, while the gateway runs
    python openclaw/run.py mcp doctor studentlife --probe

Any other arguments go straight to the openclaw command. Settings and chat history are kept in
~/.openclaw-studentlife, apart from any other OpenClaw setup on this computer.
"""
import getpass
import os
import secrets
import shutil
import subprocess
import sys
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
HOME = Path.home() / ".openclaw-studentlife"
STATE = HOME / "state"
TOKEN = STATE / "gateway-token.txt"


def openclaw_command() -> list[str]:
    """Prefer the copy in ~/.openclaw-studentlife/runtime, which brings its own Node.js."""
    node = HOME / "runtime" / "node" / ("node.exe" if os.name == "nt" else "bin/node")
    script = HOME / "runtime" / "node_modules" / "openclaw" / "openclaw.mjs"
    if node.exists() and script.exists():
        return [str(node), str(script)]
    installed = shutil.which("openclaw")
    if installed:
        return [installed]
    raise SystemExit("OpenClaw is not installed. See openclaw/README.md.")


def prepare_state() -> None:
    """Create the settings folder so that only this user can read it, with a password for the web interface."""
    if not STATE.exists():
        STATE.mkdir(parents=True)
        STATE.chmod(0o700)
        if os.name == "nt":
            access = [f"{getpass.getuser()}:(OI)(CI)F", "*S-1-5-18:(OI)(CI)F"]
            subprocess.run(["icacls", str(STATE), "/inheritance:r", "/grant:r", *access], check=True, stdout=subprocess.DEVNULL)
    if not TOKEN.exists():
        TOKEN.write_text(secrets.token_urlsafe(32), encoding="utf-8")


def main() -> int:
    arguments = sys.argv[1:]
    if not arguments:
        print(__doc__)
        return 1
    if arguments[0] == "ask":
        arguments = ["agent", "--local", "--agent", "main", "--message", " ".join(arguments[1:])]
    elif arguments[0] == "chat":
        arguments = ["tui", "--local", *arguments[1:]]

    prepare_state()
    config = STATE / "openclaw.json"
    if not config.exists():
        shutil.copyfile(ROOT / "openclaw" / "openclaw.json", config)
    environment = {
        **os.environ,
        "OPENCLAW_STATE_DIR": str(STATE),
        "OPENCLAW_CONFIG_PATH": str(config),
        "OPENCLAW_GATEWAY_TOKEN": TOKEN.read_text(encoding="utf-8"),
        "STUDENTLIFE_API_URL": os.environ.get("STUDENTLIFE_API_URL", "http://127.0.0.1:8000/api/v1"),
        "STUDENTLIFE_WORKSPACE": os.environ.get("STUDENTLIFE_WORKSPACE", "openclaw-local-workspace"),
        "STUDENTLIFE_ROOT": ROOT.as_posix(),
        "STUDENTLIFE_PYTHON": Path(sys.executable).as_posix(),
    }
    key = os.environ.get("GEMINI_API_KEY") or dotenv_values(ROOT / ".env").get("GEMINI_API_KEY")
    if key:
        environment["GEMINI_API_KEY"] = key
    # Run outside the project folder, because OpenClaw also reads a .env file from the current one.
    return subprocess.run([*openclaw_command(), *arguments], env=environment, cwd=HOME).returncode


if __name__ == "__main__":
    raise SystemExit(main())
