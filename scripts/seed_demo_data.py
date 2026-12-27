"""Replace the local workspace with fictional demo data. Existing local data is deleted."""
import argparse
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR / "backend"))
sys.path.insert(0, str(ROOT_DIR))

from app.db.database import SessionLocal, init_db
from app.db.demo_data import seed_demo_workspace
from app.db.seed import delete_users, ensure_local_user


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--yes", action="store_true", help="skip the confirmation prompt")
    args = parser.parse_args()
    if not args.yes and input("This deletes the current local workspace. Continue? [y/N] ").strip().lower() != "y":
        print("Cancelled.")
        return 1

    init_db()
    with SessionLocal() as db:
        delete_users(db, [ensure_local_user(db).id])
        seed_demo_workspace(db, ensure_local_user(db))
    print("Demo workspace ready. Start the app with: python start.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
