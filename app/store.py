import json
import os
from pathlib import Path
from stat import S_IMODE
from tempfile import NamedTemporaryFile
from typing import Any


DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "tasks.json"


def load_tasks() -> list[dict[str, Any]]:
    """Read all task records from the local JSON data file."""
    if not DATA_FILE.exists():
        return []

    with DATA_FILE.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def save_tasks(tasks: list[dict[str, Any]]) -> None:
    """Write complete task data before replacing the existing file."""
    temporary_file = NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=DATA_FILE.parent, delete=False
    )
    temporary_path = Path(temporary_file.name)
    try:
        with temporary_file:
            json.dump(tasks, temporary_file, indent=2)
        try:
            existing_mode = S_IMODE(DATA_FILE.stat().st_mode)
        except FileNotFoundError:
            pass
        else:
            temporary_path.chmod(existing_mode)
        os.replace(temporary_path, DATA_FILE)
    finally:
        temporary_path.unlink(missing_ok=True)


def next_task_id(tasks: list[dict[str, Any]]) -> int:
    """Generate the next numeric ID based on the existing records."""
    return max((task["id"] for task in tasks), default=0) + 1
