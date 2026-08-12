import json
import tempfile
import unittest
from datetime import date, datetime, time, timedelta
from pathlib import Path

import flet as ft

from dashboard import (
    THEMES,
    TaskStore,
    TodoListCard,
    ZenFlowApp,
    format_completion_time,
)


class TaskStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.data_file = Path(self.temp_dir.name) / "todo_data.json"

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_round_trip_and_completed_tasks_move_to_bottom(self):
        store = TaskStore(self.data_file)
        list_id = store.data["lists"][0]["id"]
        store.add_task(list_id, "先完成")
        store.add_task(list_id, "仍待处理")
        first_task_id = store.get_list(list_id)["tasks"][0]["id"]

        store.set_task_completed(list_id, first_task_id, True)

        tasks = store.get_list(list_id)["tasks"]
        self.assertEqual([task["text"] for task in tasks], ["仍待处理", "先完成"])
        self.assertEqual([task["completed"] for task in tasks], [False, True])
        completed_at = tasks[1]["completed_at"]
        self.assertIsNotNone(completed_at)
        datetime.fromisoformat(completed_at)
        self.assertIn("完成", f"{format_completion_time(completed_at)} 完成")
        self.assertEqual(TaskStore(self.data_file).data, store.data)

        store.set_task_completed(list_id, first_task_id, False)
        reopened_task = next(
            task
            for task in store.get_list(list_id)["tasks"]
            if task["id"] == first_task_id
        )
        self.assertIsNone(reopened_task["completed_at"])

    def test_legacy_task_array_is_migrated_without_data_loss(self):
        self.data_file.write_text(
            json.dumps(
                [
                    {"text": "旧任务", "done": True},
                    {"text": "待处理", "done": False},
                ],
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

        store = TaskStore(self.data_file)

        self.assertEqual(store.data["lists"][0]["title"], "我的待办")
        self.assertEqual(
            [task["text"] for task in store.data["lists"][0]["tasks"]],
            ["待处理", "旧任务"],
        )
        self.assertIsNone(store.data["lists"][0]["tasks"][1]["completed_at"])

    def test_controls_can_be_constructed_with_current_flet_api(self):
        store = TaskStore(self.data_file)
        list_id = store.data["lists"][0]["id"]
        store.add_task(list_id, "用于渲染的任务")
        task_id = store.get_list(list_id)["tasks"][0]["id"]
        store.set_task_completed(list_id, task_id, True)
        card = TodoListCard(
            store.data["lists"][0],
            store.data["settings"],
            store.add_task,
            store.set_task_completed,
            store.update_task_text,
            store.reorder_task,
            store.delete_task,
        )

        self.assertEqual(card.border.top.width, 1)
        self.assertEqual(card.bgcolor, THEMES["dark"]["palette"]["sky"]["card"])

    def test_theme_color_meanings_and_list_color_are_persisted(self):
        store = TaskStore(self.data_file)
        store.save()
        list_id = store.data["lists"][0]["id"]
        meanings = {key: f"分类-{key}" for key in THEMES["light"]["palette"]}

        store.update_settings("light", meanings, "en")
        store.update_list(list_id, "新名称", "coral")

        reloaded = TaskStore(self.data_file)
        self.assertEqual(reloaded.data["settings"]["theme"], "light")
        self.assertEqual(reloaded.data["settings"]["language"], "en")
        self.assertEqual(reloaded.data["settings"]["color_meanings"], meanings)
        self.assertEqual(reloaded.get_list(list_id)["title"], "新名称")
        self.assertEqual(reloaded.get_list(list_id)["color_key"], "coral")

    def test_legacy_settings_default_to_chinese(self):
        self.data_file.write_text(
            json.dumps(
                {
                    "settings": {"theme": "light", "color_meanings": {}},
                    "lists": [{"title": "旧清单", "tasks": []}],
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

        store = TaskStore(self.data_file)

        self.assertEqual(store.data["settings"]["language"], "zh")

    def test_english_card_text_can_be_constructed(self):
        store = TaskStore(self.data_file)
        settings = dict(store.data["settings"])
        settings["language"] = "en"

        card = TodoListCard(
            store.data["lists"][0],
            settings,
            store.add_task,
            store.set_task_completed,
            store.update_task_text,
            store.reorder_task,
            store.delete_task,
        )

        self.assertEqual(card.input_field.hint_text, "Add a task and press Enter")

    def test_stale_window_does_not_overwrite_newer_data(self):
        first_window = TaskStore(self.data_file)
        first_window.save()
        second_window = TaskStore(self.data_file)
        list_id = first_window.data["lists"][0]["id"]

        first_window.add_task(list_id, "来自第一个窗口")
        second_window.update_settings(
            "light", second_window.data["settings"]["color_meanings"]
        )

        reloaded = TaskStore(self.data_file)
        self.assertEqual(
            reloaded.get_list(list_id)["tasks"][0]["text"], "来自第一个窗口"
        )
        self.assertEqual(reloaded.data["settings"]["theme"], "light")

    def test_task_text_can_be_edited(self):
        store = TaskStore(self.data_file)
        list_id = store.data["lists"][0]["id"]
        store.add_task(list_id, "旧内容")
        task_id = store.get_list(list_id)["tasks"][0]["id"]

        store.update_task_text(list_id, task_id, "新内容")

        self.assertEqual(TaskStore(self.data_file).get_list(list_id)["tasks"][0]["text"], "新内容")

    def test_seed_data_is_copied_on_first_start(self):
        seed_path = Path(self.temp_dir.name) / "seed.json"
        seed_path.write_text(
            json.dumps({"lists": [{"title": "旧清单", "tasks": []}]}),
            encoding="utf-8",
        )

        store = TaskStore(self.data_file, seed_path=seed_path)

        self.assertEqual(store.data["lists"][0]["title"], "旧清单")
        self.assertTrue(self.data_file.exists())

    def test_corrupt_data_recovers_from_last_good_copy(self):
        store = TaskStore(self.data_file)
        store.save()
        list_id = store.data["lists"][0]["id"]
        store.add_task(list_id, "保留我")
        store.update_settings("light", store.data["settings"]["color_meanings"])
        self.data_file.write_text("{broken", encoding="utf-8")

        recovered = TaskStore(self.data_file)

        self.assertEqual(recovered.get_list(list_id)["tasks"][0]["text"], "保留我")
        json.loads(self.data_file.read_text(encoding="utf-8"))

    def test_manual_backup_is_created(self):
        store = TaskStore(self.data_file)
        store.save()

        backup_path = store.create_backup()

        self.assertTrue(backup_path.exists())
        self.assertEqual(json.loads(backup_path.read_text(encoding="utf-8")), store.data)

    def test_due_date_and_reminder_are_persisted(self):
        store = TaskStore(self.data_file)
        list_id = store.data["lists"][0]["id"]
        store.add_task(list_id, "有日期的任务")
        task_id = store.get_list(list_id)["tasks"][0]["id"]
        due_at = (datetime.now().astimezone() + timedelta(days=2)).replace(
            microsecond=0
        )

        store.update_task_details(
            list_id, task_id, "有日期的任务", due_at.isoformat(), 60
        )

        task = TaskStore(self.data_file).get_list(list_id)["tasks"][0]
        self.assertEqual(datetime.fromisoformat(task["due_at"]), due_at)
        self.assertEqual(task["reminder_minutes"], 60)
        self.assertIsNone(task["reminded_at"])

    def test_reminder_is_claimed_only_once(self):
        store = TaskStore(self.data_file)
        list_id = store.data["lists"][0]["id"]
        store.add_task(list_id, "提醒我")
        task_id = store.get_list(list_id)["tasks"][0]["id"]
        due_at = (datetime.now().astimezone() + timedelta(hours=1)).replace(
            microsecond=0
        )
        store.update_task_details(
            list_id, task_id, "提醒我", due_at.isoformat(), 10
        )

        first = store.claim_due_reminders(due_at - timedelta(minutes=9))
        second = store.claim_due_reminders(due_at)

        self.assertEqual(len(first), 1)
        self.assertEqual(first[0]["task_text"], "提醒我")
        self.assertEqual(second, [])

    def test_tasks_can_be_reordered(self):
        store = TaskStore(self.data_file)
        list_id = store.data["lists"][0]["id"]
        for text in ("第一项", "第二项", "第三项"):
            store.add_task(list_id, text)

        store.reorder_task(list_id, 0, 3)

        self.assertEqual(
            [task["text"] for task in store.get_list(list_id)["tasks"]],
            ["第二项", "第三项", "第一项"],
        )

    def test_calendar_view_can_be_constructed(self):
        store = TaskStore(self.data_file)
        app = object.__new__(ZenFlowApp)
        app.store = store
        app.calendar_month = datetime.now().date().replace(day=1)
        app.calendar_selected_date = datetime.now().date()

        calendar_view = app._build_calendar_view()

        self.assertEqual(len(calendar_view.controls), 3)

    def test_calendar_days_are_seven_equal_width_layout_cells(self):
        store = TaskStore(self.data_file)
        app = object.__new__(ZenFlowApp)
        app.store = store
        app.calendar_month = date(2026, 8, 1)
        app.calendar_selected_date = date(2026, 8, 12)

        calendar_view = app._build_calendar_view()
        calendar_card = calendar_view.controls[1]
        week_rows = calendar_card.content.controls[2:]

        self.assertEqual(len(week_rows), 6)
        for week_row in week_rows:
            self.assertEqual(len(week_row.controls), 7)
            self.assertTrue(all(isinstance(cell, ft.Container) for cell in week_row.controls))
            self.assertTrue(all(cell.expand == 1 for cell in week_row.controls))
            self.assertTrue(all(cell.height == 82 for cell in week_row.controls))

    def test_completed_items_are_grouped_by_day_and_sorted_by_completion_time(self):
        store = TaskStore(self.data_file)
        todo_list = store.data["lists"][0]
        for title in ("上午完成", "次日完成", "历史完成"):
            store.add_task(todo_list["id"], title)
        tasks = {task["text"]: task for task in store.get_list(todo_list["id"])["tasks"]}
        completion_times = {
            "上午完成": datetime(2026, 8, 10, 9, 5, 1).astimezone().isoformat(),
            "次日完成": datetime(2026, 8, 11, 8, 0, 0).astimezone().isoformat(),
        }
        for title, task in tasks.items():
            task["completed"] = True
            task["completed_at"] = completion_times.get(title)
        store.save()

        start = datetime(2026, 8, 10, 10, 0, 0).astimezone()
        event = store.add_event("上午日程", start.isoformat())
        saved_event = next(item for item in store.data["events"] if item["id"] == event["id"])
        saved_event["completed"] = True
        saved_event["completed_at"] = datetime(
            2026, 8, 10, 9, 45, 30
        ).astimezone().isoformat()
        store.save()

        app = object.__new__(ZenFlowApp)
        app.store = store
        items = app._completed_items()
        completed_view = app._build_completed_view()

        self.assertEqual(
            [item["title"] for item in items],
            ["上午完成", "上午日程", "次日完成", "历史完成"],
        )
        day_cards = completed_view.content.controls[1:]
        self.assertEqual(len(day_cards), 3)
        newest_day_title = day_cards[0].content.controls[0].controls[0].controls[0].value
        older_day_title = day_cards[1].content.controls[0].controls[0].controls[0].value
        legacy_title = day_cards[2].content.controls[0].controls[0].value
        self.assertIn("8 月 11 日", newest_day_title)
        self.assertIn("8 月 10 日", older_day_title)
        self.assertEqual(legacy_title, "较早完成")

    def test_task_editor_with_date_controls_can_be_constructed(self):
        class FakePage:
            def __init__(self):
                self.dialogs = []

            def show_dialog(self, dialog):
                self.dialogs.append(dialog)

        store = TaskStore(self.data_file)
        list_id = store.data["lists"][0]["id"]
        store.add_task(list_id, "设置日期")
        task_id = store.get_list(list_id)["tasks"][0]["id"]
        app = object.__new__(ZenFlowApp)
        app.store = store
        app.page = FakePage()

        app.open_task_editor(list_id, task_id)

        self.assertEqual(len(app.page.dialogs), 1)

    def test_task_can_be_drag_scheduled_and_returned_to_pool(self):
        store = TaskStore(self.data_file)
        list_id = store.data["lists"][0]["id"]
        store.add_task(list_id, "拖到日历")
        task_id = store.get_list(list_id)["tasks"][0]["id"]
        target = date.today() + timedelta(days=3)

        store.schedule_task(list_id, task_id, target)
        scheduled = store.get_list(list_id)["tasks"][0]
        self.assertEqual(datetime.fromisoformat(scheduled["due_at"]).date(), target)
        self.assertTrue(scheduled["all_day"])

        store.schedule_task(list_id, task_id, None)
        unscheduled = store.get_list(list_id)["tasks"][0]
        self.assertIsNone(unscheduled["due_at"])
        self.assertIsNone(unscheduled["reminder_minutes"])

    def test_independent_event_crud_and_reschedule(self):
        store = TaskStore(self.data_file)
        start = datetime.combine(date.today(), time(9, 0)).astimezone()
        event = store.add_event(
            "会议",
            start.isoformat(),
            (start + timedelta(hours=1)).isoformat(),
            notes="讨论计划",
            reminder_minutes=10,
        )

        target = date.today() + timedelta(days=5)
        store.schedule_event(event["id"], target)
        moved = next(item for item in store.data["events"] if item["id"] == event["id"])
        self.assertEqual(datetime.fromisoformat(moved["start_at"]).date(), target)
        self.assertEqual(datetime.fromisoformat(moved["start_at"]).time(), time(9, 0))

        store.set_event_completed(event["id"], True)
        self.assertTrue(store.data["events"][0]["completed"])

        store.delete_event(event["id"])
        self.assertEqual(store.data["events"], [])

    def test_deleting_list_keeps_event_and_clears_association(self):
        store = TaskStore(self.data_file)
        list_id = store.data["lists"][0]["id"]
        start = datetime.combine(date.today(), time(14, 0)).astimezone()
        event = store.add_event("保留的日程", start.isoformat(), list_id=list_id)

        store.delete_list(list_id)

        saved = next(item for item in store.data["events"] if item["id"] == event["id"])
        self.assertIsNone(saved["list_id"])

    def test_event_reminder_uses_linked_list_title(self):
        store = TaskStore(self.data_file)
        todo_list = store.data["lists"][0]
        start = datetime.now().astimezone() + timedelta(minutes=10)
        store.add_event(
            "项目会议",
            start.isoformat(),
            list_id=todo_list["id"],
            reminder_minutes=10,
        )

        reminders = store.claim_due_reminders(start - timedelta(minutes=10))

        self.assertEqual(reminders[0]["list_title"], todo_list["title"])

    def test_event_editor_can_be_constructed(self):
        class FakePage:
            def __init__(self):
                self.dialogs = []

            def show_dialog(self, dialog):
                self.dialogs.append(dialog)

        store = TaskStore(self.data_file)
        app = object.__new__(ZenFlowApp)
        app.store = store
        app.page = FakePage()

        app.open_event_editor(initial_date=date.today())

        self.assertEqual(len(app.page.dialogs), 1)


if __name__ == "__main__":
    unittest.main()
