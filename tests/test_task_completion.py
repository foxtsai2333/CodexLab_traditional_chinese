import asyncio
import json
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from stat import S_IMODE
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import urlsplit

from app import store
from app.main import app


async def request(method, target, payload=None):
    url = urlsplit(target)
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": url.path,
        "raw_path": url.path.encode(),
        "root_path": "",
        "query_string": url.query.encode(),
        "headers": [(b"content-type", b"application/json")] if payload else [],
    }
    body = json.dumps(payload).encode() if payload else b""
    messages = []

    async def receive():
        return {"type": "http.request", "body": body}

    async def send(message):
        messages.append(message)

    try:
        await app(scope, receive, send)
    except OSError:
        # Starlette re-raises server errors after sending the HTTP response.
        if not messages or messages[0].get("status") != 500:
            raise

    status = messages[0]["status"]
    response_body = b"".join(message.get("body", b"") for message in messages)
    return status, json.loads(response_body) if status != 500 else response_body


class TaskCompletionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.data_file = Path(directory) / "tasks.json"
        self.enterContext(patch.object(store, "DATA_FILE", self.data_file))
        task = {
            "title": "Prepare workshop",
            "description": "",
            "priority": "medium",
            "created_at": "2026-02-20T14:30:00+00:00",
        }
        self.initial_tasks = [
            {**task, "id": 1, "status": "open", "completed_at": None},
            {**task, "id": 2, "status": "done", "completed_at": "2026-02-21T09:15:00+00:00"},
            {**task, "id": 3, "status": "open", "completed_at": None},
        ]
        self.data_file.write_text(json.dumps(self.initial_tasks), encoding="utf-8")

    def saved_tasks(self):
        return json.loads(self.data_file.read_text(encoding="utf-8"))

    async def test_completion_is_visible_in_later_reads_and_on_disk(self):
        self.data_file.chmod(0o640)
        original_mode = S_IMODE(self.data_file.stat().st_mode)
        status, completed = await request("POST", "/tasks/1/complete")
        self.assertEqual(status, 200)
        self.assertEqual(completed["status"], "done")

        status, reloaded = await request("GET", "/tasks/1")
        self.assertEqual(status, 200)
        self.assertEqual(reloaded["status"], "done")
        self.assertEqual(reloaded, completed)

        completed_at = datetime.fromisoformat(completed["completed_at"])
        self.assertEqual(completed_at.utcoffset(), timedelta(0))
        self.assertEqual(S_IMODE(self.data_file.stat().st_mode), original_mode)
        saved = self.saved_tasks()
        self.assertEqual(datetime.fromisoformat(saved[0]["completed_at"]), completed_at)
        self.assertEqual(
            saved,
            [
                {**self.initial_tasks[0], "status": "done", "completed_at": saved[0]["completed_at"]},
                *self.initial_tasks[1:],
            ],
        )

        done_status, done = await request("GET", "/tasks?status=done")
        open_status, still_open = await request("GET", "/tasks?status=open")
        self.assertEqual((done_status, open_status), (200, 200))
        self.assertEqual([task["id"] for task in done], [1, 2])
        self.assertEqual([task["id"] for task in still_open], [3])

    async def test_repeated_completion_preserves_first_completion_time(self):
        first = await request("POST", "/tasks/1/complete")
        self.assertEqual(first[0], 200)
        saved = self.data_file.read_bytes()

        self.assertEqual(await request("POST", "/tasks/1/complete"), first)
        self.assertEqual(self.data_file.read_bytes(), saved)

    async def test_completing_an_already_done_task_preserves_its_saved_time(self):
        original = self.data_file.read_bytes()
        existing = await request("GET", "/tasks/2")

        self.assertEqual(await request("POST", "/tasks/2/complete"), existing)
        self.assertEqual(self.data_file.read_bytes(), original)

    async def test_unknown_task_returns_404_without_writing(self):
        original = self.data_file.read_bytes()

        result = await request("POST", "/tasks/999/complete")

        self.assertEqual(result, (404, {"detail": "Task not found"}))
        self.assertEqual(self.data_file.read_bytes(), original)

    async def test_failed_file_replacement_preserves_saved_tasks(self):
        original = self.data_file.read_bytes()
        with patch("app.store.os.replace", side_effect=OSError("replace failed")):
            status, _ = await request("POST", "/tasks/1/complete")

        self.assertEqual(status, 500)
        self.assertEqual(self.data_file.read_bytes(), original)
        self.assertEqual(self.saved_tasks(), self.initial_tasks)
        self.assertEqual(list(self.data_file.parent.iterdir()), [self.data_file])

    async def test_concurrent_create_and_complete_both_persist(self):
        (create_status, created), (complete_status, _) = await asyncio.gather(
            request("POST", "/tasks", {"title": "Publish workshop notes"}),
            request("POST", "/tasks/1/complete"),
        )

        self.assertEqual((create_status, complete_status), (201, 200))
        saved = self.saved_tasks()
        self.assertEqual(saved[0]["status"], "done")
        self.assertEqual(saved[-1]["id"], created["id"])
        self.assertEqual(saved[-1]["title"], created["title"])
