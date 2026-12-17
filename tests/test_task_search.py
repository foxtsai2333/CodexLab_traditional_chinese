import json
import unittest
from unittest.mock import patch

from app.main import app


class TaskSearchTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        defaults = {
            "description": "",
            "priority": "high",
            "created_at": "2026-02-25T16:00:00+00:00",
        }
        tasks = [
            {**defaults, "id": 4, "status": "open", "title": "Archive report"},
            {**defaults, "id": 1, "status": "open", "title": "Launch plan"},
            {
                **defaults,
                "id": 3,
                "status": "done",
                "title": "Fix login",
                "description": "Resolve the OAuth callback",
            },
            {**defaults, "id": 2, "status": "done", "title": "Launch recap"},
        ]
        self.enterContext(patch("app.service.load_tasks", return_value=tasks))

    async def get_tasks(self, query: str) -> tuple[int, list | dict]:
        messages = []

        async def receive():
            return {"type": "http.request", "body": b""}

        async def send(message):
            messages.append(message)

        scope = {
            "type": "http",
            "method": "GET",
            "path": "/tasks",
            "query_string": query.encode("ascii"),
            "headers": [],
        }
        await app(scope, receive, send)
        body = b"".join(message["body"] for message in messages[1:])
        return messages[0]["status"], json.loads(body)

    async def test_search_and_status_filters(self) -> None:
        cases = {
            "q=launch": [1, 2],
            "q=LAUNCH": [1, 2],
            "q=callback": [3],
            "q=hi": [4],
            "status=open&q=launch": [1],
            "status=done&q=plan": [],
            "q=zz-no-match": [],
            "q=%20launch": [],
            "": [4, 1, 3, 2],
            "status=open": [4, 1],
            "status=done": [3, 2],
        }
        for query, expected_ids in cases.items():
            with self.subTest(query=query):
                status, tasks = await self.get_tasks(query)
                self.assertEqual(status, 200)
                self.assertEqual([task["id"] for task in tasks], expected_ids)

    async def test_empty_query_keeps_existing_validation(self) -> None:
        status, error = await self.get_tasks("q=")

        self.assertEqual(status, 422)
        self.assertEqual(error["detail"][0]["loc"], ["query", "q"])
