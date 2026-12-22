import os
from pathlib import Path

TEST_DB = Path(__file__).resolve().parents[2] / "data" / "test_igad.db"
if TEST_DB.exists():
    TEST_DB.unlink()

os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{TEST_DB.as_posix()}"
