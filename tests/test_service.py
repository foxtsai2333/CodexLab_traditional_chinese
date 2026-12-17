import unittest
from unittest.mock import patch

from app.service import list_tasks


class ListTasksStatusTests(unittest.TestCase):
    def setUp(self) -> None:
        self.load_tasks = self.enterContext(patch("app.service.load_tasks"))
        self.load_tasks.return_value = [
            {"id": 4, "status": "open"},
            {"id": 3, "status": "done"},
            {"id": 2, "status": "open"},
            {"id": 1, "status": "done"},
        ]

    def test_lists_only_open_tasks_in_storage_order(self) -> None:
        self.assertEqual([task["id"] for task in list_tasks(status="open")], [4, 2])

    def test_lists_only_done_tasks_in_storage_order(self) -> None:
        self.assertEqual([task["id"] for task in list_tasks(status="done")], [3, 1])

    def test_lists_all_tasks_when_status_is_omitted(self) -> None:
        self.assertEqual([task["id"] for task in list_tasks()], [4, 3, 2, 1])

    def test_returns_empty_list_when_no_tasks_match(self) -> None:
        self.load_tasks.return_value = [{"id": 3, "status": "done"}]

        self.assertEqual(list_tasks(status="open"), [])
