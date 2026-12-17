from __future__ import annotations

from datetime import datetime, timezone
from threading import Lock
from typing import Any

from .store import load_tasks, next_task_id, save_tasks


_task_write_lock = Lock()


def list_tasks(status: str | None = None, q: str | None = None) -> list[dict[str, Any]]:
    """Return task records, optionally filtered by status and search text."""
    tasks = load_tasks()
    query = q.casefold() if q is not None else None
    filtered: list[dict[str, Any]] = []

    for task in tasks:
        if status and task["status"] != status:
            continue

        if query is not None and not (
            query in task["title"].casefold() or query in task["description"].casefold()
        ):
            continue

        filtered.append(task)

    return filtered


def get_task(task_id: int) -> dict[str, Any] | None:
    """Find a single task by ID."""
    tasks = load_tasks()
    return next((task for task in tasks if task["id"] == task_id), None)


def create_task(payload: dict[str, Any]) -> dict[str, Any]:
    """Create a new task and persist it."""
    with _task_write_lock:
        tasks = load_tasks()
        task = {
            "id": next_task_id(tasks),
            "title": payload["title"],
            "description": payload["description"],
            "status": "open",
            "priority": payload["priority"],
            "created_at": datetime.now(timezone.utc).isoformat(),
            "completed_at": None,
        }
        tasks.append(task)
        save_tasks(tasks)
        return task


def complete_task(task_id: int) -> dict[str, Any] | None:
    """Persist a task's first completion."""
    with _task_write_lock:
        tasks = load_tasks()
        task = next((task for task in tasks if task["id"] == task_id), None)
        if task is None or task["status"] == "done":
            return task

        task["status"] = "done"
        task["completed_at"] = datetime.now(timezone.utc).isoformat()
        save_tasks(tasks)
        return task
