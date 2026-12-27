"""Run tests against a throwaway database, unaffected by the developer's .env or accounts."""
import os
import tempfile
from pathlib import Path

_TEST_DIR = Path(tempfile.mkdtemp(prefix="studentlife-tests-"))
os.environ.update(
    {
        "DATABASE_URL": f"sqlite:///{(_TEST_DIR / 'test.db').as_posix()}",
        "DEMO_MODE": "false",
        "GEMINI_API_KEY": "",
        "TELEGRAM_BOT_TOKEN": "",
        "TELEGRAM_CHAT_ID": "",
        "TELEGRAM_MOCK_MODE": "true",
        "TELEGRAM_POLLING_ENABLED": "false",
        "LEETCODE_ENABLED": "false",
    }
)
