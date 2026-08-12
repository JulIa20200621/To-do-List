import argparse
import asyncio
import calendar
import json
import logging
import os
import shutil
import subprocess
import sys
from contextlib import contextmanager
from copy import deepcopy
from datetime import date, datetime, time, timedelta
from pathlib import Path
from uuid import uuid4

import flet as ft


APP_NAME = "ZenFlow"
REMINDER_OPTIONS = {
    "none": (None, "不提醒"),
    "0": (0, "到期时"),
    "10": (10, "提前 10 分钟"),
    "60": (60, "提前 1 小时"),
    "1440": (1440, "提前 1 天"),
}


def app_data_dir():
    override = os.environ.get("ZENFLOW_DATA_DIR")
    if override:
        return Path(override).expanduser().resolve()
    if os.name == "nt" and os.environ.get("LOCALAPPDATA"):
        return Path(os.environ["LOCALAPPDATA"]) / APP_NAME
    return Path.home() / ".zenflow"


DATA_DIR = app_data_dir()
DATA_FILE = DATA_DIR / "todo_data.json"
COLOR_KEYS = ("mint", "coral", "sky", "lavender", "yellow")
DEFAULT_COLOR_MEANINGS = {
    "mint": "生活",
    "coral": "重要",
    "sky": "工作",
    "lavender": "灵感",
    "yellow": "计划",
}
LEGACY_COLOR_KEYS = {
    "cyan400": "mint",
    "green400": "mint",
    "pink300": "coral",
    "pink400": "coral",
    "amber400": "yellow",
    "purple300": "lavender",
}
THEMES = {
    "light": {
        "background_start": "#F8FAFC",
        "background_end": "#EEF3F5",
        "surface": "#F8FFFFFF",
        "text": "#25282E",
        "muted": "#727780",
        "subtle": "#9A9FA8",
        "border": "#DCE1E7",
        "task_bg": "#54FFFFFF",
        "shadow": "#1F657080",
        "danger": "#C7656B",
        "primary": "#D77C86",
        "palette": {
            "mint": {"accent": "#70AD9B", "card": "#E7F3EF"},
            "coral": {"accent": "#D77C7F", "card": "#F8E9E9"},
            "sky": {"accent": "#709BC4", "card": "#E7EFF7"},
            "lavender": {"accent": "#9682BE", "card": "#EFEAF6"},
            "yellow": {"accent": "#C39B51", "card": "#F6F0E2"},
        },
    },
    "dark": {
        "background_start": "#101215",
        "background_end": "#181B20",
        "surface": "#E61B1F25",
        "text": "#F2F3F5",
        "muted": "#A4A9B1",
        "subtle": "#717780",
        "border": "#343941",
        "task_bg": "#0FFFFFFF",
        "shadow": "#66000000",
        "danger": "#A9565C",
        "primary": "#9D5861",
        "palette": {
            "mint": {"accent": "#4F8B7B", "card": "#182822"},
            "coral": {"accent": "#A65E61", "card": "#291B1C"},
            "sky": {"accent": "#557C9F", "card": "#18232D"},
            "lavender": {"accent": "#746296", "card": "#211D2A"},
            "yellow": {"accent": "#967A43", "card": "#292419"},
        },
    },
}


def _new_id():
    return uuid4().hex


def _default_data():
    return {
        "version": 4,
        "settings": {
            "theme": "dark",
            "color_meanings": deepcopy(DEFAULT_COLOR_MEANINGS),
        },
        "lists": [
            {
                "id": _new_id(),
                "title": "核心目标",
                "color_key": "sky",
                "tasks": [],
            },
            {
                "id": _new_id(),
                "title": "日常计划",
                "color_key": "yellow",
                "tasks": [],
            },
        ],
        "events": [],
    }


def theme_tokens(theme_name):
    return THEMES[theme_name if theme_name in THEMES else "dark"]


def _completion_timestamp():
    return datetime.now().astimezone().isoformat(timespec="microseconds")


def _parse_datetime(value):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.astimezone()
    return parsed


def format_due_time(value, now=None):
    due_at = _parse_datetime(value)
    if due_at is None:
        return ""
    now = now or datetime.now().astimezone()
    if due_at.date() == now.date():
        return f"今天 {due_at:%H:%M}"
    if due_at.date() == now.date() + timedelta(days=1):
        return f"明天 {due_at:%H:%M}"
    if due_at.year == now.year:
        return f"{due_at.month}月{due_at.day}日 {due_at:%H:%M}"
    return f"{due_at:%Y年%m月%d日 %H:%M}"


def is_task_overdue(task, now=None):
    due_at = _parse_datetime(task.get("due_at"))
    if due_at is None or task.get("completed"):
        return False
    return due_at < (now or datetime.now().astimezone())


def format_completion_time(value):
    if not value:
        return ""
    try:
        completed_at = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return ""
    now = datetime.now(completed_at.tzinfo) if completed_at.tzinfo else datetime.now()
    if completed_at.date() == now.date():
        return f"今天 {completed_at:%H:%M}"
    if completed_at.year == now.year:
        return f"{completed_at.month}月{completed_at.day}日 {completed_at:%H:%M}"
    return f"{completed_at:%Y年%m月%d日 %H:%M}"


class TaskStore:
    """JSON store with migration and cross-process write protection."""

    def __init__(self, path=DATA_FILE, seed_path=None):
        self.path = Path(path)
        self._loaded_from_backup = False
        payload = self._read_payload()
        seeded = False
        if payload is None and not self.path.exists():
            seed = Path(seed_path) if seed_path else self._default_seed_path()
            if seed is not None:
                payload = self._read_json(seed)
                seeded = payload is not None
        self.data = self._normalize(payload) if payload is not None else _default_data()
        if seeded or self._loaded_from_backup or (payload is not None and payload != self.data):
            self.save()

    def _default_seed_path(self):
        if self.path.resolve() != DATA_FILE.resolve():
            return None
        bundle_dir = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
        for candidate in (bundle_dir / "todo_data.json", Path(__file__).with_name("todo_data.json")):
            if candidate.exists() and candidate.resolve() != self.path.resolve():
                return candidate
        return None

    @staticmethod
    def _read_json(path):
        try:
            with Path(path).open("r", encoding="utf-8") as file:
                return json.load(file)
        except (OSError, json.JSONDecodeError):
            return None

    def _read_payload(self):
        payload = self._read_json(self.path)
        if payload is not None:
            return payload
        backup_path = self.path.with_suffix(self.path.suffix + ".bak")
        payload = self._read_json(backup_path)
        if payload is not None:
            self._loaded_from_backup = True
        return payload

    def _normalize(self, payload):
        if isinstance(payload, list):
            payload = {
                "lists": [
                    {
                        "title": "我的待办",
                        "color": "cyan400",
                        "tasks": payload,
                    }
                ]
            }

        if not isinstance(payload, dict) or not isinstance(payload.get("lists"), list):
            return _default_data()

        raw_settings = payload.get("settings", {})
        if not isinstance(raw_settings, dict):
            raw_settings = {}
        theme = raw_settings.get("theme", "dark")
        if theme not in THEMES:
            theme = "dark"

        raw_meanings = raw_settings.get("color_meanings", {})
        if not isinstance(raw_meanings, dict):
            raw_meanings = {}
        meanings = {
            key: str(raw_meanings.get(key, DEFAULT_COLOR_MEANINGS[key])).strip()
            for key in COLOR_KEYS
        }

        normalized_lists = []
        for list_index, todo_list in enumerate(payload["lists"]):
            if not isinstance(todo_list, dict):
                continue
            title = str(todo_list.get("title", "")).strip()
            if not title:
                continue

            color_key = str(todo_list.get("color_key", ""))
            if color_key not in COLOR_KEYS:
                legacy_color = str(todo_list.get("color", "")).lower()
                color_key = LEGACY_COLOR_KEYS.get(
                    legacy_color, COLOR_KEYS[list_index % len(COLOR_KEYS)]
                )

            tasks = []
            raw_tasks = todo_list.get("tasks", [])
            if isinstance(raw_tasks, list):
                for task in raw_tasks:
                    if not isinstance(task, dict):
                        continue
                    text = str(task.get("text", "")).strip()
                    if text:
                        completed = bool(
                            task.get("completed", task.get("done", False))
                        )
                        due_at = _parse_datetime(task.get("due_at"))
                        try:
                            reminder_minutes = int(task.get("reminder_minutes"))
                        except (TypeError, ValueError):
                            reminder_minutes = None
                        if reminder_minutes not in (0, 10, 60, 1440):
                            reminder_minutes = None
                        tasks.append(
                            {
                                "id": str(task.get("id") or _new_id()),
                                "text": text,
                                "completed": completed,
                                "completed_at": (
                                    str(task.get("completed_at"))
                                    if completed and task.get("completed_at")
                                    else None
                                ),
                                "due_at": (
                                    due_at.isoformat(timespec="seconds")
                                    if due_at
                                    else None
                                ),
                                "reminder_minutes": reminder_minutes,
                                "reminded_at": (
                                    str(task.get("reminded_at"))
                                    if _parse_datetime(task.get("reminded_at"))
                                    else None
                                ),
                                "all_day": bool(task.get("all_day", False)),
                            }
                        )
            tasks.sort(key=lambda task: task["completed"])
            normalized_lists.append(
                {
                    "id": str(todo_list.get("id") or _new_id()),
                    "title": title,
                    "color_key": color_key,
                    "tasks": tasks,
                }
            )

        normalized_events = []
        raw_events = payload.get("events", [])
        if isinstance(raw_events, list):
            for event in raw_events:
                if not isinstance(event, dict):
                    continue
                title = str(event.get("title", "")).strip()
                start_at = _parse_datetime(event.get("start_at"))
                if not title or start_at is None:
                    continue
                end_at = _parse_datetime(event.get("end_at"))
                if end_at is not None and end_at <= start_at:
                    end_at = start_at + timedelta(hours=1)
                color_key = str(event.get("color_key", "coral"))
                if color_key not in COLOR_KEYS:
                    color_key = "coral"
                try:
                    reminder_minutes = int(event.get("reminder_minutes"))
                except (TypeError, ValueError):
                    reminder_minutes = None
                if reminder_minutes not in (0, 10, 60, 1440):
                    reminder_minutes = None
                completed = bool(event.get("completed", False))
                normalized_events.append(
                    {
                        "id": str(event.get("id") or _new_id()),
                        "title": title,
                        "notes": str(event.get("notes", "")).strip(),
                        "list_id": (
                            str(event.get("list_id"))
                            if event.get("list_id")
                            else None
                        ),
                        "color_key": color_key,
                        "start_at": start_at.isoformat(timespec="seconds"),
                        "end_at": (
                            end_at.isoformat(timespec="seconds") if end_at else None
                        ),
                        "all_day": bool(event.get("all_day", False)),
                        "reminder_minutes": reminder_minutes,
                        "reminded_at": (
                            str(event.get("reminded_at"))
                            if _parse_datetime(event.get("reminded_at"))
                            else None
                        ),
                        "completed": completed,
                        "completed_at": (
                            str(event.get("completed_at"))
                            if completed and _parse_datetime(event.get("completed_at"))
                            else None
                        ),
                    }
                )

        return {
            "version": 4,
            "settings": {"theme": theme, "color_meanings": meanings},
            "lists": normalized_lists,
            "events": normalized_events,
        }

    @contextmanager
    def _file_lock(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        lock_path = self.path.with_suffix(self.path.suffix + ".lock")
        with lock_path.open("a+b") as lock_file:
            lock_file.seek(0, os.SEEK_END)
            if lock_file.tell() == 0:
                lock_file.write(b"0")
                lock_file.flush()
            lock_file.seek(0)
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(lock_file.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                if os.name == "nt":
                    lock_file.seek(0)
                    msvcrt.locking(lock_file.fileno(), msvcrt.LK_UNLCK, 1)

    def _write(self):
        temporary_path = self.path.with_suffix(
            self.path.suffix + f".{os.getpid()}.tmp"
        )
        with temporary_path.open("w", encoding="utf-8") as file:
            json.dump(self.data, file, ensure_ascii=False, indent=2)
            file.write("\n")
        if self._read_json(self.path) is not None:
            shutil.copy2(self.path, self.path.with_suffix(self.path.suffix + ".bak"))
        os.replace(temporary_path, self.path)

    def create_backup(self):
        def mutation(data):
            backup_dir = self.path.parent / "backups"
            backup_dir.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().astimezone().strftime("%Y%m%d-%H%M%S-%f")
            backup_path = backup_dir / f"zenflow-{stamp}.json"
            with backup_path.open("w", encoding="utf-8") as file:
                json.dump(data, file, ensure_ascii=False, indent=2)
                file.write("\n")
            backups = sorted(backup_dir.glob("zenflow-*.json"), reverse=True)
            for old_backup in backups[20:]:
                old_backup.unlink(missing_ok=True)
            return backup_path

        return self._transaction(mutation)

    def save(self):
        with self._file_lock():
            self._write()

    def reload(self):
        payload = self._read_payload()
        if payload is not None:
            self.data = self._normalize(payload)
        return self.data

    def _transaction(self, mutation):
        with self._file_lock():
            payload = self._read_payload()
            if payload is not None:
                self.data = self._normalize(payload)
            result = mutation(self.data)
            self._write()
            return result

    @staticmethod
    def _get_list(data, list_id):
        return next(todo_list for todo_list in data["lists"] if todo_list["id"] == list_id)

    def get_list(self, list_id):
        return self._get_list(self.data, list_id)

    def add_list(self, title, color_key):
        def mutation(data):
            todo_list = {
                "id": _new_id(),
                "title": title.strip(),
                "color_key": color_key,
                "tasks": [],
            }
            data["lists"].append(todo_list)
            return todo_list

        return self._transaction(mutation)

    def update_list(self, list_id, title, color_key):
        def mutation(data):
            todo_list = self._get_list(data, list_id)
            todo_list["title"] = title.strip()
            todo_list["color_key"] = color_key

        self._transaction(mutation)

    def delete_list(self, list_id):
        def mutation(data):
            data["lists"] = [
                item for item in data["lists"] if item["id"] != list_id
            ]
            # Calendar events are independent records. Keep them when their list is
            # removed, but clear the now-invalid association.
            for event in data.get("events", []):
                if event.get("list_id") == list_id:
                    event["list_id"] = None

        self._transaction(mutation)

    def add_task(self, list_id, text):
        def mutation(data):
            self._get_list(data, list_id)["tasks"].append(
                {
                    "id": _new_id(),
                    "text": text.strip(),
                    "completed": False,
                    "completed_at": None,
                    "due_at": None,
                    "reminder_minutes": None,
                    "reminded_at": None,
                    "all_day": False,
                }
            )

        self._transaction(mutation)

    def set_task_completed(self, list_id, task_id, completed):
        def mutation(data):
            tasks = self._get_list(data, list_id)["tasks"]
            task = next(item for item in tasks if item["id"] == task_id)
            task["completed"] = bool(completed)
            task["completed_at"] = _completion_timestamp() if completed else None
            tasks.sort(key=lambda item: item["completed"])

        self._transaction(mutation)

    def update_task_details(
        self,
        list_id,
        task_id,
        text,
        due_at=None,
        reminder_minutes=None,
        all_day=False,
    ):
        def mutation(data):
            tasks = self._get_list(data, list_id)["tasks"]
            task = next(item for item in tasks if item["id"] == task_id)
            task["text"] = text.strip()
            parsed_due = _parse_datetime(due_at)
            task["due_at"] = (
                parsed_due.isoformat(timespec="seconds") if parsed_due else None
            )
            task["reminder_minutes"] = (
                reminder_minutes if reminder_minutes in (0, 10, 60, 1440) else None
            )
            task["reminded_at"] = None
            task["all_day"] = bool(all_day and parsed_due)

        self._transaction(mutation)

    def update_task_text(self, list_id, task_id, text):
        task = next(
            item
            for item in self.get_list(list_id)["tasks"]
            if item["id"] == task_id
        )
        self.update_task_details(
            list_id,
            task_id,
            text,
            task.get("due_at"),
            task.get("reminder_minutes"),
            task.get("all_day", False),
        )

    def schedule_task(self, list_id, task_id, target_date):
        def mutation(data):
            tasks = self._get_list(data, list_id)["tasks"]
            task = next(item for item in tasks if item["id"] == task_id)
            if target_date is None:
                task["due_at"] = None
                task["all_day"] = False
                task["reminder_minutes"] = None
                task["reminded_at"] = None
                return
            current = _parse_datetime(task.get("due_at"))
            current_time = current.time().replace(tzinfo=None) if current else time(9, 0)
            scheduled = datetime.combine(target_date, current_time).astimezone()
            task["due_at"] = scheduled.isoformat(timespec="seconds")
            task["all_day"] = task.get("all_day", False) if current else True
            task["reminded_at"] = None

        self._transaction(mutation)

    def add_event(
        self,
        title,
        start_at,
        end_at=None,
        list_id=None,
        color_key="coral",
        notes="",
        reminder_minutes=None,
        all_day=False,
    ):
        def mutation(data):
            start = _parse_datetime(start_at)
            end = _parse_datetime(end_at)
            event = {
                "id": _new_id(),
                "title": title.strip(),
                "notes": notes.strip(),
                "list_id": list_id or None,
                "color_key": color_key if color_key in COLOR_KEYS else "coral",
                "start_at": start.isoformat(timespec="seconds"),
                "end_at": end.isoformat(timespec="seconds") if end else None,
                "all_day": bool(all_day),
                "reminder_minutes": (
                    reminder_minutes
                    if reminder_minutes in (0, 10, 60, 1440)
                    else None
                ),
                "reminded_at": None,
                "completed": False,
                "completed_at": None,
            }
            data.setdefault("events", []).append(event)
            return event

        return self._transaction(mutation)

    def update_event(
        self,
        event_id,
        title,
        start_at,
        end_at=None,
        list_id=None,
        color_key="coral",
        notes="",
        reminder_minutes=None,
        all_day=False,
    ):
        def mutation(data):
            event = next(item for item in data["events"] if item["id"] == event_id)
            start = _parse_datetime(start_at)
            end = _parse_datetime(end_at)
            event.update(
                title=title.strip(),
                notes=notes.strip(),
                list_id=list_id or None,
                color_key=color_key if color_key in COLOR_KEYS else "coral",
                start_at=start.isoformat(timespec="seconds"),
                end_at=end.isoformat(timespec="seconds") if end else None,
                all_day=bool(all_day),
                reminder_minutes=(
                    reminder_minutes
                    if reminder_minutes in (0, 10, 60, 1440)
                    else None
                ),
                reminded_at=None,
            )

        self._transaction(mutation)

    def schedule_event(self, event_id, target_date):
        def mutation(data):
            event = next(item for item in data["events"] if item["id"] == event_id)
            start = _parse_datetime(event["start_at"])
            end = _parse_datetime(event.get("end_at"))
            duration = end - start if end else None
            moved_start = datetime.combine(
                target_date, start.time().replace(tzinfo=None)
            ).astimezone()
            event["start_at"] = moved_start.isoformat(timespec="seconds")
            event["end_at"] = (
                (moved_start + duration).isoformat(timespec="seconds")
                if duration
                else None
            )
            event["reminded_at"] = None

        self._transaction(mutation)

    def set_event_completed(self, event_id, completed):
        def mutation(data):
            event = next(item for item in data["events"] if item["id"] == event_id)
            event["completed"] = bool(completed)
            event["completed_at"] = _completion_timestamp() if completed else None

        self._transaction(mutation)

    def delete_event(self, event_id):
        self._transaction(
            lambda data: data.update(
                events=[event for event in data["events"] if event["id"] != event_id]
            )
        )

    def reorder_task(self, list_id, old_index, new_index):
        def mutation(data):
            tasks = self._get_list(data, list_id)["tasks"]
            if not 0 <= old_index < len(tasks):
                return
            target = max(0, min(int(new_index), len(tasks)))
            task = tasks.pop(old_index)
            if target > old_index:
                target -= 1
            tasks.insert(target, task)
            tasks.sort(key=lambda item: item["completed"])

        self._transaction(mutation)

    def claim_due_reminders(self, now=None):
        now = now or datetime.now().astimezone()
        claimed = []
        with self._file_lock():
            payload = self._read_payload()
            if payload is not None:
                self.data = self._normalize(payload)
            for todo_list in self.data["lists"]:
                for task in todo_list["tasks"]:
                    due_at = _parse_datetime(task.get("due_at"))
                    minutes = task.get("reminder_minutes")
                    if (
                        due_at is None
                        or minutes is None
                        or task["completed"]
                        or task.get("reminded_at")
                    ):
                        continue
                    if now >= due_at - timedelta(minutes=minutes):
                        task["reminded_at"] = now.isoformat(timespec="seconds")
                        claimed.append(
                            {
                                "list_title": todo_list["title"],
                                "task_text": task["text"],
                                "due_at": task["due_at"],
                            }
                        )
            for event in self.data.get("events", []):
                start_at = _parse_datetime(event.get("start_at"))
                minutes = event.get("reminder_minutes")
                if (
                    start_at is None
                    or minutes is None
                    or event["completed"]
                    or event.get("reminded_at")
                ):
                    continue
                if now >= start_at - timedelta(minutes=minutes):
                    event["reminded_at"] = now.isoformat(timespec="seconds")
                    linked_list = next(
                        (
                            todo_list
                            for todo_list in self.data["lists"]
                            if todo_list["id"] == event.get("list_id")
                        ),
                        None,
                    )
                    claimed.append(
                        {
                            "list_title": (
                                linked_list["title"] if linked_list else "独立日程"
                            ),
                            "task_text": event["title"],
                            "due_at": event["start_at"],
                        }
                    )
            if claimed:
                self._write()
        return claimed

    def delete_task(self, list_id, task_id):
        def mutation(data):
            todo_list = self._get_list(data, list_id)
            todo_list["tasks"] = [
                task for task in todo_list["tasks"] if task["id"] != task_id
            ]

        self._transaction(mutation)

    def update_settings(self, theme, meanings):
        def mutation(data):
            data["settings"] = {
                "theme": theme if theme in THEMES else "dark",
                "color_meanings": {
                    key: str(meanings.get(key, "")).strip() for key in COLOR_KEYS
                },
            }

        self._transaction(mutation)


class TaskItem(ft.Container):
    def __init__(self, task, colors, accent_color, on_toggle, on_edit, on_delete):
        super().__init__()
        completed = task["completed"]
        self.task_id = task["id"]
        self.key = self.task_id
        self.on_toggle = on_toggle
        self.on_edit = on_edit
        self.on_delete = on_delete
        self.padding = ft.Padding.symmetric(horizontal=3, vertical=2)
        self.border_radius = 9
        self.bgcolor = colors["task_bg"]
        self.opacity = 0.55 if completed else 1.0
        self.animate_opacity = 250

        self.edit_button = ft.IconButton(
            icon=ft.Icons.EDIT_ROUNDED,
            icon_color=colors["muted"],
            icon_size=15,
            tooltip="编辑任务",
            opacity=0,
            animate_opacity=180,
            visual_density="compact",
            on_click=lambda _: self.on_edit(self.task_id),
        )
        self.drag_handle = ft.ReorderableDragHandle(
            content=ft.Icon(
                ft.Icons.DRAG_INDICATOR_ROUNDED,
                size=17,
                color=colors["subtle"],
            ),
            tooltip="拖动排序",
        )
        self.delete_button = ft.IconButton(
            icon=ft.Icons.DELETE_OUTLINE_ROUNDED,
            icon_color=colors["muted"],
            icon_size=16,
            tooltip="删除任务",
            opacity=0,
            animate_opacity=180,
            visual_density="compact",
            on_click=lambda _: self.on_delete(self.task_id),
        )
        self.on_hover = self._show_delete_button
        completion_label = format_completion_time(task.get("completed_at"))
        completion_control = ft.Row(
            controls=[
                ft.Icon(
                    ft.Icons.SCHEDULE_ROUNDED,
                    size=11,
                    color=accent_color,
                ),
                ft.Text(
                    f"{completion_label} 完成",
                    size=10,
                    color=colors["muted"],
                    no_wrap=True,
                ),
            ],
            spacing=3,
            visible=bool(completed and completion_label),
        )
        due_label = format_due_time(task.get("due_at"))
        due_control = ft.Row(
            controls=[
                ft.Icon(
                    ft.Icons.EVENT_ROUNDED,
                    size=11,
                    color=colors["danger"] if is_task_overdue(task) else accent_color,
                ),
                ft.Text(
                    due_label,
                    size=10,
                    color=colors["danger"] if is_task_overdue(task) else colors["muted"],
                    no_wrap=True,
                ),
                ft.Icon(
                    ft.Icons.NOTIFICATIONS_ACTIVE_ROUNDED,
                    size=11,
                    color=accent_color,
                    visible=task.get("reminder_minutes") is not None,
                ),
            ],
            spacing=3,
            visible=bool(due_label),
        )
        self.content = ft.Row(
            controls=[
                ft.Checkbox(
                    value=completed,
                    fill_color=accent_color,
                    check_color="white",
                    visual_density="compact",
                    on_change=lambda event: self.on_toggle(
                        self.task_id, bool(event.control.value)
                    ),
                ),
                ft.Column(
                    controls=[
                        ft.Text(
                            task["text"],
                            size=14,
                            color=colors["muted"] if completed else colors["text"],
                            style=ft.TextStyle(
                                decoration="lineThrough" if completed else "none"
                            ),
                        ),
                        ft.Row(
                            controls=[due_control, completion_control],
                            spacing=8,
                        ),
                    ],
                    spacing=1,
                    tight=True,
                    expand=True,
                ),
                ft.Row(
                    controls=[self.drag_handle, self.edit_button, self.delete_button],
                    spacing=0,
                    width=92,
                ),
            ],
            vertical_alignment="center",
            spacing=4,
        )

    def _show_delete_button(self, event):
        is_hovering = event.data is True or str(event.data).lower() == "true"
        self.edit_button.opacity = 1 if is_hovering else 0
        self.delete_button.opacity = 1 if is_hovering else 0
        self.edit_button.update()
        self.delete_button.update()


class TodoListCard(ft.Container):
    def __init__(
        self,
        todo_list,
        settings,
        on_add_task,
        on_toggle_task,
        on_edit_task,
        on_reorder_task,
        on_delete_task,
        on_open_list=None,
        on_edit_list=None,
        on_delete_list=None,
        standalone=False,
    ):
        super().__init__()
        self.todo_list = todo_list
        self.on_add_task = on_add_task
        self.on_toggle_task = on_toggle_task
        self.on_edit_task = on_edit_task
        self.on_reorder_task = on_reorder_task
        self.on_delete_task = on_delete_task

        theme_name = settings["theme"]
        colors = theme_tokens(theme_name)
        color_key = todo_list["color_key"]
        palette = colors["palette"][color_key]
        meaning = settings["color_meanings"].get(color_key, "") or "未分类"

        self.col = 12 if standalone else {"xs": 12, "sm": 12, "md": 6, "lg": 4}
        self.bgcolor = palette["card"]
        self.border = ft.Border.all(1, colors["border"])
        self.padding = 14
        self.border_radius = 14
        self.shadow = ft.BoxShadow(
            blur_radius=16, color=colors["shadow"], offset=(0, 4)
        )

        action_controls = []
        if on_open_list:
            action_controls.append(
                ft.IconButton(
                    icon=ft.Icons.OPEN_IN_NEW_ROUNDED,
                    icon_color=colors["muted"],
                    icon_size=17,
                    tooltip="在独立窗口打开",
                    visual_density="compact",
                    on_click=lambda _: on_open_list(todo_list["id"]),
                )
            )
        if on_edit_list:
            action_controls.append(
                ft.IconButton(
                    icon=ft.Icons.PALETTE_OUTLINED,
                    icon_color=colors["muted"],
                    icon_size=17,
                    tooltip="清单名称与颜色",
                    visual_density="compact",
                    on_click=lambda _: on_edit_list(todo_list["id"]),
                )
            )
        if on_delete_list:
            action_controls.append(
                ft.IconButton(
                    icon=ft.Icons.DELETE_SWEEP_OUTLINED,
                    icon_color=colors["muted"],
                    icon_size=17,
                    tooltip="删除清单",
                    visual_density="compact",
                    on_click=lambda _: on_delete_list(todo_list["id"]),
                )
            )

        task_controls = [
            TaskItem(
                task,
                colors,
                palette["accent"],
                lambda task_id, completed, list_id=todo_list["id"]: on_toggle_task(
                    list_id, task_id, completed
                ),
                lambda task_id, list_id=todo_list["id"]: on_edit_task(
                    list_id, task_id
                ),
                lambda task_id, list_id=todo_list["id"]: on_delete_task(
                    list_id, task_id
                ),
            )
            for task in todo_list["tasks"]
        ]

        def reorder(event):
            on_reorder_task(todo_list["id"], event.old_index, event.new_index)

        task_list = (
            ft.ReorderableListView(
                controls=task_controls,
                spacing=5,
                height=min(max(len(task_controls) * 62, 54), 330),
                show_default_drag_handles=False,
                on_reorder=reorder,
            )
            if task_controls
            else ft.Container(height=2)
        )
        total = len(todo_list["tasks"])
        completed = sum(task["completed"] for task in todo_list["tasks"])
        summary = f"已完成 {completed} / {total}" if total else "还没有任务"
        progress = completed / total if total else 0

        self.input_field = ft.TextField(
            hint_text="添加新任务，按 Enter 保存",
            border="underline",
            text_size=13,
            border_color=colors["border"],
            focused_border_color=palette["accent"],
            color=colors["text"],
            hint_style=ft.TextStyle(color=colors["subtle"]),
            max_length=120,
            dense=True,
            expand=True,
            on_submit=self._add_task,
        )
        self.content = ft.Column(
            controls=[
                ft.Row(
                    controls=[
                        ft.Icon(ft.Icons.LIST_ALT_ROUNDED, color=palette["accent"]),
                        ft.Text(
                            todo_list["title"],
                            size=18,
                            weight="bold",
                            color=colors["text"],
                            expand=True,
                            overflow="ellipsis",
                        ),
                        *action_controls,
                    ],
                    vertical_alignment="center",
                    spacing=2,
                ),
                ft.Row(
                    controls=[
                        ft.Container(
                            width=10,
                            height=10,
                            bgcolor=palette["accent"],
                            border_radius=5,
                        ),
                        ft.Text(meaning, size=11, color=colors["muted"]),
                    ],
                    spacing=7,
                ),
                ft.Divider(height=8, color=colors["border"]),
                ft.ProgressBar(
                    value=progress,
                    bar_height=4,
                    color=palette["accent"],
                    bgcolor=colors["border"],
                    border_radius=3,
                ),
                task_list,
                ft.Row(
                    controls=[
                        ft.Icon(
                            ft.Icons.FAVORITE_ROUNDED,
                            size=13,
                            color=palette["accent"],
                        ),
                        ft.Text(summary, size=11, color=colors["muted"]),
                    ],
                    spacing=5,
                ),
                ft.Row(
                    controls=[
                        self.input_field,
                        ft.IconButton(
                            icon=ft.Icons.ADD_ROUNDED,
                            icon_color=palette["accent"],
                            tooltip="添加任务",
                            visual_density="compact",
                            on_click=self._add_task,
                        ),
                    ],
                    vertical_alignment="center",
                ),
            ],
            spacing=6,
            tight=True,
        )

    def _add_task(self, _):
        text = (self.input_field.value or "").strip()
        if text:
            self.on_add_task(self.todo_list["id"], text)


class ZenFlowApp:
    def __init__(self, page, store=None, list_id=None, initial_view="lists"):
        self.page = page
        self.store = store or TaskStore()
        self.list_id = list_id
        self.child_processes = {}
        self.dashboard_view = (
            initial_view
            if initial_view in ("lists", "calendar", "completed")
            else "lists"
        )
        today = date.today()
        self.calendar_month = today.replace(day=1)
        self.calendar_selected_date = today
        self._window_configured = False
        self.page.window.on_event = self._on_window_event
        self.rebuild()
        self.page.run_task(self._reminder_loop)

    @property
    def settings(self):
        return self.store.data["settings"]

    @property
    def colors(self):
        return theme_tokens(self.settings["theme"])

    def _configure_page(self):
        colors = self.colors
        self.page.title = (
            f"ZenFlow - {self.store.get_list(self.list_id)['title']}"
            if self.list_id and any(
                item["id"] == self.list_id for item in self.store.data["lists"]
            )
            else "ZenFlow 任务看板"
        )
        self.page.theme_mode = self.settings["theme"]
        self.page.padding = 16
        self.page.scroll = "auto"
        self.page.bgcolor = colors["background_start"]
        self.page.decoration = ft.BoxDecoration(
            gradient=ft.LinearGradient(
                begin=ft.Alignment.TOP_LEFT,
                end=ft.Alignment.BOTTOM_RIGHT,
                colors=[colors["background_start"], colors["background_end"]],
            )
        )
        self.page.window.bgcolor = colors["background_start"]
        if not self._window_configured:
            self.page.window.maximized = False
            self.page.window.min_width = 380 if self.list_id else 600
            self.page.window.min_height = 480
            self.page.window.width = (
                520
                if self.list_id
                else 1180
                if self.dashboard_view == "calendar"
                else 900
                if self.dashboard_view == "completed"
                else 860
            )
            self.page.window.height = (
                640
                if self.list_id
                else 760
                if self.dashboard_view == "calendar"
                else 700
                if self.dashboard_view == "completed"
                else 620
            )
            self.page.run_task(self.page.window.center)
            self._window_configured = True

    def rebuild(self):
        self._configure_page()
        self.page.controls.clear()
        if self.list_id:
            self._build_list_window()
        else:
            self._build_dashboard()
        self.page.update()

    def _build_dashboard(self):
        colors = self.colors
        header = ft.ResponsiveRow(
            controls=[
                ft.Row(
                    controls=[
                        ft.Container(
                            content=ft.Icon(
                                ft.Icons.AUTO_AWESOME_ROUNDED,
                                color="white",
                                size=21,
                            ),
                            width=42,
                            height=42,
                            bgcolor=colors["primary"],
                            border_radius=12,
                            alignment=ft.Alignment.CENTER,
                        ),
                        ft.Column(
                            controls=[
                                ft.Text(
                                    "我的任务看板",
                                    size=26,
                                    weight="bold",
                                    color=colors["text"],
                                ),
                                ft.Text(
                                    {
                                        "lists": "Dashboard / Happy Focus",
                                        "calendar": "Calendar / Local Schedule",
                                        "completed": "Completed / Daily Review",
                                    }[self.dashboard_view],
                                    color=colors["primary"],
                                    weight="w500",
                                ),
                            ],
                            spacing=0,
                        ),
                    ],
                    col={"xs": 12, "md": 7},
                    spacing=10,
                    vertical_alignment="center",
                ),
                ft.Row(
                    controls=[
                        ft.IconButton(
                            icon=ft.Icons.VIEW_LIST_ROUNDED,
                            icon_color=(
                                "white"
                                if self.dashboard_view == "lists"
                                else colors["muted"]
                            ),
                            bgcolor=(
                                colors["primary"]
                                if self.dashboard_view == "lists"
                                else None
                            ),
                            tooltip="清单视图",
                            visual_density="compact",
                            on_click=lambda _: self._set_dashboard_view("lists"),
                        ),
                        ft.IconButton(
                            icon=ft.Icons.CALENDAR_MONTH_ROUNDED,
                            icon_color=(
                                "white"
                                if self.dashboard_view == "calendar"
                                else colors["muted"]
                            ),
                            bgcolor=(
                                colors["primary"]
                                if self.dashboard_view == "calendar"
                                else None
                            ),
                            tooltip="本地日历",
                            visual_density="compact",
                            on_click=lambda _: self._set_dashboard_view("calendar"),
                        ),
                        ft.IconButton(
                            icon=ft.Icons.DONE_ALL_ROUNDED,
                            icon_color=(
                                "white"
                                if self.dashboard_view == "completed"
                                else colors["muted"]
                            ),
                            bgcolor=(
                                colors["primary"]
                                if self.dashboard_view == "completed"
                                else None
                            ),
                            tooltip="已完成计划",
                            visual_density="compact",
                            on_click=lambda _: self._set_dashboard_view("completed"),
                        ),
                        ft.IconButton(
                            icon=ft.Icons.SETTINGS_ROUNDED,
                            icon_color=colors["muted"],
                            tooltip="设置",
                            visual_density="compact",
                            on_click=lambda _: self.open_settings_dialog(),
                        ),
                        ft.Button(
                            content="新建清单",
                            icon=ft.Icons.ADD,
                            bgcolor=colors["primary"],
                            color="white",
                            on_click=lambda _: self.open_list_editor(),
                            style=ft.ButtonStyle(
                                shape=ft.RoundedRectangleBorder(radius=12),
                                padding=ft.Padding.symmetric(horizontal=12, vertical=7),
                            ),
                        ),
                    ],
                    alignment="end",
                    col={"xs": 12, "md": 5},
                ),
            ],
            vertical_alignment="center",
            run_spacing=8,
        )

        lists = self.store.data["lists"]
        if self.dashboard_view == "calendar":
            dashboard = self._build_calendar_view()
        elif self.dashboard_view == "completed":
            dashboard = self._build_completed_view()
        elif lists:
            dashboard = ft.ResponsiveRow(
                controls=[self._make_card(todo_list) for todo_list in lists],
                spacing=14,
                run_spacing=14,
            )
        else:
            dashboard = ft.ResponsiveRow(
                controls=[
                    ft.Container(
                        content=ft.Column(
                            controls=[
                                ft.Icon(
                                    ft.Icons.INBOX_OUTLINED,
                                    size=36,
                                    color=colors["subtle"],
                                ),
                                ft.Text("还没有清单", size=16, color=colors["muted"]),
                            ],
                            horizontal_alignment="center",
                        ),
                        alignment=ft.Alignment.CENTER,
                        padding=60,
                        col=12,
                    )
                ]
            )
        self.page.add(header, ft.Container(height=14), dashboard)

    def _set_dashboard_view(self, view):
        self.dashboard_view = (
            view if view in ("lists", "calendar", "completed") else "lists"
        )
        if self.dashboard_view == "calendar":
            self.page.window.width = 1180
            self.page.window.height = 760
        elif self.dashboard_view == "completed":
            self.page.window.width = 900
            self.page.window.height = 700
        else:
            self.page.window.width = 860
            self.page.window.height = 620
        self.page.run_task(self.page.window.center)
        self.rebuild()

    def _completed_items(self):
        items = []
        lists_by_id = {item["id"]: item for item in self.store.data["lists"]}
        for todo_list in self.store.data["lists"]:
            for task in todo_list["tasks"]:
                if not task.get("completed"):
                    continue
                completed_at = _parse_datetime(task.get("completed_at"))
                items.append(
                    {
                        "kind": "task",
                        "id": task["id"],
                        "list_id": todo_list["id"],
                        "list_title": todo_list["title"],
                        "title": task["text"],
                        "color_key": todo_list["color_key"],
                        "completed": True,
                        "completed_at": (
                            completed_at.astimezone() if completed_at else None
                        ),
                    }
                )
        for event in self.store.data.get("events", []):
            if not event.get("completed"):
                continue
            completed_at = _parse_datetime(event.get("completed_at"))
            linked_list = lists_by_id.get(event.get("list_id"))
            items.append(
                {
                    "kind": "event",
                    "id": event["id"],
                    "list_id": event.get("list_id"),
                    "list_title": (
                        linked_list["title"] if linked_list else "独立日程"
                    ),
                    "title": event["title"],
                    "color_key": (
                        linked_list["color_key"]
                        if linked_list
                        else event["color_key"]
                    ),
                    "completed": True,
                    "completed_at": (
                        completed_at.astimezone() if completed_at else None
                    ),
                }
            )
        return sorted(
            items,
            key=lambda item: (
                item["completed_at"] is None,
                item["completed_at"].timestamp() if item["completed_at"] else 0,
            ),
        )

    def _build_completed_view(self):
        colors = self.colors
        completed_items = self._completed_items()
        groups = {}
        without_time = []
        for item in completed_items:
            if item["completed_at"] is None:
                without_time.append(item)
            else:
                groups.setdefault(item["completed_at"].date(), []).append(item)

        def completed_row(item):
            accent = colors["palette"][item["color_key"]]["accent"]
            completed_at = item["completed_at"]
            time_label = completed_at.strftime("%H:%M:%S") if completed_at else "--:--:--"
            return ft.Container(
                content=ft.Row(
                    controls=[
                        ft.Checkbox(
                            value=True,
                            fill_color=accent,
                            check_color="white",
                            visual_density="compact",
                            on_change=lambda event, current=item: self._toggle_calendar_item(
                                current, bool(event.control.value)
                            ),
                        ),
                        ft.Container(
                            width=4,
                            height=34,
                            bgcolor=accent,
                            border_radius=2,
                        ),
                        ft.Column(
                            controls=[
                                ft.Text(
                                    item["title"],
                                    size=13,
                                    color=colors["text"],
                                    overflow="ellipsis",
                                ),
                                ft.Text(
                                    item["list_title"],
                                    size=10,
                                    color=accent,
                                    overflow="ellipsis",
                                ),
                            ],
                            spacing=0,
                            expand=True,
                        ),
                        ft.Column(
                            controls=[
                                ft.Text(
                                    time_label,
                                    size=12,
                                    weight="w600",
                                    color=colors["text"],
                                ),
                                ft.Text(
                                    "完成" if completed_at else "未记录时间",
                                    size=9,
                                    color=colors["muted"],
                                    text_align="right",
                                ),
                            ],
                            spacing=0,
                            horizontal_alignment="end",
                            width=82,
                        ),
                        ft.Icon(
                            ft.Icons.CHEVRON_RIGHT_ROUNDED,
                            size=16,
                            color=colors["subtle"],
                        ),
                    ],
                    spacing=7,
                    vertical_alignment="center",
                ),
                padding=ft.Padding.symmetric(horizontal=7, vertical=6),
                border_radius=7,
                on_click=lambda _, current=item: self._edit_calendar_item(current),
            )

        weekdays = ("星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日")
        day_cards = []
        for completed_day in sorted(groups, reverse=True):
            day_items = groups[completed_day]
            rows = []
            for index, item in enumerate(day_items):
                if index:
                    rows.append(ft.Divider(height=1, color=colors["border"]))
                rows.append(completed_row(item))
            day_cards.append(
                ft.Container(
                    content=ft.Column(
                        controls=[
                            ft.Row(
                                controls=[
                                    ft.Column(
                                        controls=[
                                            ft.Text(
                                                f"{completed_day.year} 年 {completed_day.month} 月 {completed_day.day} 日",
                                                size=17,
                                                weight="bold",
                                                color=colors["text"],
                                            ),
                                            ft.Text(
                                                weekdays[completed_day.weekday()],
                                                size=10,
                                                color=colors["muted"],
                                            ),
                                        ],
                                        spacing=0,
                                        expand=True,
                                    ),
                                    ft.Text(
                                        f"完成 {len(day_items)} 项",
                                        size=11,
                                        color=colors["primary"],
                                    ),
                                ]
                            ),
                            ft.Divider(height=8, color=colors["border"]),
                            *rows,
                        ],
                        spacing=4,
                    ),
                    padding=14,
                    bgcolor=colors["surface"],
                    border=ft.Border.all(1, colors["border"]),
                    border_radius=10,
                )
            )

        if without_time:
            legacy_rows = []
            for index, item in enumerate(without_time):
                if index:
                    legacy_rows.append(ft.Divider(height=1, color=colors["border"]))
                legacy_rows.append(completed_row(item))
            day_cards.append(
                ft.Container(
                    content=ft.Column(
                        controls=[
                            ft.Row(
                                controls=[
                                    ft.Text(
                                        "较早完成",
                                        size=17,
                                        weight="bold",
                                        color=colors["text"],
                                        expand=True,
                                    ),
                                    ft.Text(
                                        f"{len(without_time)} 项",
                                        size=11,
                                        color=colors["muted"],
                                    ),
                                ]
                            ),
                            ft.Text(
                                "这些历史记录没有保存完成时间",
                                size=10,
                                color=colors["muted"],
                            ),
                            ft.Divider(height=8, color=colors["border"]),
                            *legacy_rows,
                        ],
                        spacing=4,
                    ),
                    padding=14,
                    bgcolor=colors["surface"],
                    border=ft.Border.all(1, colors["border"]),
                    border_radius=10,
                )
            )

        if not day_cards:
            day_cards.append(
                ft.Container(
                    content=ft.Column(
                        controls=[
                            ft.Icon(
                                ft.Icons.DONE_ALL_ROUNDED,
                                size=34,
                                color=colors["subtle"],
                            ),
                            ft.Text("还没有已完成的计划", size=14, color=colors["muted"]),
                        ],
                        horizontal_alignment="center",
                    ),
                    padding=60,
                    alignment=ft.Alignment.CENTER,
                    bgcolor=colors["surface"],
                    border=ft.Border.all(1, colors["border"]),
                    border_radius=10,
                )
            )

        dated_count = len(groups)
        return ft.Container(
            content=ft.Column(
                controls=[
                    ft.Row(
                        controls=[
                            ft.Icon(
                                ft.Icons.HISTORY_ROUNDED,
                                size=18,
                                color=colors["primary"],
                            ),
                            ft.Text(
                                f"共完成 {len(completed_items)} 项",
                                size=13,
                                weight="w600",
                                color=colors["text"],
                            ),
                            ft.Text(
                                f"记录于 {dated_count} 天",
                                size=11,
                                color=colors["muted"],
                            ),
                        ],
                        spacing=7,
                    ),
                    *day_cards,
                ],
                spacing=10,
                width=760,
            ),
            alignment=ft.Alignment.TOP_CENTER,
        )

    def _scheduled_tasks(self, selected_date=None):
        scheduled = []
        for todo_list in self.store.data["lists"]:
            for task in todo_list["tasks"]:
                due_at = _parse_datetime(task.get("due_at"))
                if due_at is None or (
                    selected_date is not None and due_at.date() != selected_date
                ):
                    continue
                scheduled.append(
                    {
                        "list": todo_list,
                        "task": task,
                        "due_at": due_at,
                    }
                )
        return sorted(
            scheduled,
            key=lambda item: (item["due_at"], item["task"]["completed"]),
        )

    def _calendar_items(self, selected_date=None):
        items = []
        lists_by_id = {item["id"]: item for item in self.store.data["lists"]}
        for todo_list in self.store.data["lists"]:
            for task in todo_list["tasks"]:
                start_at = _parse_datetime(task.get("due_at"))
                if start_at is None or (
                    selected_date is not None and start_at.date() != selected_date
                ):
                    continue
                items.append(
                    {
                        "kind": "task",
                        "id": task["id"],
                        "list_id": todo_list["id"],
                        "list_title": todo_list["title"],
                        "title": task["text"],
                        "notes": "",
                        "color_key": todo_list["color_key"],
                        "start_at": start_at,
                        "end_at": None,
                        "all_day": bool(task.get("all_day", False)),
                        "completed": task["completed"],
                    }
                )
        for event in self.store.data.get("events", []):
            start_at = _parse_datetime(event.get("start_at"))
            if start_at is None or (
                selected_date is not None and start_at.date() != selected_date
            ):
                continue
            todo_list = lists_by_id.get(event.get("list_id"))
            items.append(
                {
                    "kind": "event",
                    "id": event["id"],
                    "list_id": event.get("list_id"),
                    "list_title": todo_list["title"] if todo_list else "独立日程",
                    "title": event["title"],
                    "notes": event.get("notes", ""),
                    "color_key": (
                        todo_list["color_key"] if todo_list else event["color_key"]
                    ),
                    "start_at": start_at,
                    "end_at": _parse_datetime(event.get("end_at")),
                    "all_day": bool(event.get("all_day", False)),
                    "completed": event["completed"],
                }
            )
        return sorted(
            items,
            key=lambda item: (
                not item["all_day"],
                item["start_at"],
                item["completed"],
            ),
        )

    def _unscheduled_tasks(self):
        tasks = []
        for todo_list in self.store.data["lists"]:
            for task in todo_list["tasks"]:
                if task.get("due_at") or task["completed"]:
                    continue
                tasks.append(
                    {
                        "kind": "task",
                        "id": task["id"],
                        "list_id": todo_list["id"],
                        "list_title": todo_list["title"],
                        "title": task["text"],
                        "color_key": todo_list["color_key"],
                        "completed": False,
                    }
                )
        return tasks

    @staticmethod
    def _drag_data(item):
        return {
            "kind": item["kind"],
            "id": item["id"],
            "list_id": item.get("list_id"),
        }

    def _drop_on_date(self, event, target_date):
        payload = event.src.data
        if payload["kind"] == "task":
            self.store.schedule_task(payload["list_id"], payload["id"], target_date)
        else:
            self.store.schedule_event(payload["id"], target_date)
        self.calendar_selected_date = target_date
        self.calendar_month = target_date.replace(day=1)
        self.rebuild()

    def _drop_to_task_pool(self, event):
        payload = event.src.data
        if payload["kind"] != "task":
            return
        self.store.schedule_task(payload["list_id"], payload["id"], None)
        self.rebuild()

    def _edit_calendar_item(self, item):
        if item["kind"] == "task":
            self.open_task_editor(item["list_id"], item["id"])
        else:
            self.open_event_editor(item["id"])

    def _toggle_calendar_item(self, item, completed):
        if item["kind"] == "task":
            self.store.set_task_completed(item["list_id"], item["id"], completed)
        else:
            self.store.set_event_completed(item["id"], completed)
        self.rebuild()

    def _calendar_chip(self, item):
        colors = self.colors
        accent = colors["palette"][item["color_key"]]["accent"]
        chip = ft.Container(
            content=ft.Row(
                controls=[
                    ft.Container(width=4, height=16, bgcolor=accent, border_radius=2),
                    ft.Text(
                        item["title"],
                        size=9,
                        color=colors["muted"] if item["completed"] else colors["text"],
                        overflow="ellipsis",
                        expand=True,
                    ),
                ],
                spacing=4,
            ),
            height=22,
            padding=ft.Padding.symmetric(horizontal=4, vertical=2),
            bgcolor=colors["task_bg"],
            border_radius=5,
            on_click=lambda _: self._edit_calendar_item(item),
            tooltip=f"{item['list_title']} · {item['title']}",
        )
        return ft.Draggable(
            group="calendar-item",
            data=self._drag_data(item),
            content=chip,
            content_feedback=ft.Container(
                content=ft.Text(item["title"], size=11, color="white"),
                padding=7,
                bgcolor=accent,
                border_radius=7,
                width=150,
            ),
        )

    def _change_calendar_month(self, delta):
        month_index = self.calendar_month.year * 12 + self.calendar_month.month - 1 + delta
        year, zero_based_month = divmod(month_index, 12)
        self.calendar_month = date(year, zero_based_month + 1, 1)
        self.calendar_selected_date = self.calendar_month
        self.rebuild()

    def _select_calendar_date(self, selected):
        self.calendar_selected_date = selected
        self.rebuild()

    def _go_to_today(self):
        today = date.today()
        self.calendar_month = today.replace(day=1)
        self.calendar_selected_date = today
        self.rebuild()

    def _build_calendar_view(self):
        colors = self.colors
        scheduled = self._calendar_items()
        items_by_date = {}
        for item in scheduled:
            items_by_date.setdefault(item["start_at"].date(), []).append(item)

        pool_controls = []
        for task in self._unscheduled_tasks():
            accent = colors["palette"][task["color_key"]]["accent"]
            pool_controls.append(
                ft.Draggable(
                    group="calendar-item",
                    data=self._drag_data(task),
                    content=ft.Container(
                        content=ft.Row(
                            controls=[
                                ft.Icon(
                                    ft.Icons.DRAG_INDICATOR_ROUNDED,
                                    size=16,
                                    color=colors["subtle"],
                                ),
                                ft.Container(
                                    width=4,
                                    height=30,
                                    bgcolor=accent,
                                    border_radius=2,
                                ),
                                ft.Column(
                                    controls=[
                                        ft.Text(
                                            task["title"],
                                            size=12,
                                            color=colors["text"],
                                            overflow="ellipsis",
                                        ),
                                        ft.Text(
                                            task["list_title"],
                                            size=9,
                                            color=accent,
                                        ),
                                    ],
                                    spacing=0,
                                    expand=True,
                                ),
                            ],
                            spacing=6,
                        ),
                        padding=7,
                        bgcolor=colors["task_bg"],
                        border_radius=8,
                        on_click=lambda _, item=task: self._edit_calendar_item(item),
                    ),
                    content_feedback=ft.Container(
                        content=ft.Text(task["title"], size=11, color="white"),
                        width=180,
                        padding=8,
                        bgcolor=accent,
                        border_radius=7,
                    ),
                )
            )
        if not pool_controls:
            pool_controls.append(
                ft.Container(
                    content=ft.Column(
                        controls=[
                            ft.Icon(ft.Icons.EVENT_AVAILABLE_ROUNDED, color=colors["subtle"]),
                            ft.Text("所有任务都已安排", size=11, color=colors["muted"]),
                        ],
                        horizontal_alignment="center",
                    ),
                    padding=24,
                    alignment=ft.Alignment.CENTER,
                )
            )
        pool = ft.DragTarget(
            group="calendar-item",
            on_accept=self._drop_to_task_pool,
            col={"xs": 12, "lg": 3},
            content=ft.Container(
                content=ft.Column(
                    controls=[
                        ft.Row(
                            controls=[
                                ft.Icon(ft.Icons.INBOX_ROUNDED, color=colors["primary"], size=19),
                                ft.Text("待安排", size=16, weight="bold", color=colors["text"]),
                                ft.Text(
                                    str(len(self._unscheduled_tasks())),
                                    size=10,
                                    color=colors["primary"],
                                ),
                            ],
                            spacing=7,
                        ),
                        ft.Text("拖到日期完成排期", size=10, color=colors["muted"]),
                        ft.Divider(height=8, color=colors["border"]),
                        ft.Column(
                            controls=pool_controls,
                            spacing=6,
                            scroll="auto",
                            height=520,
                        ),
                    ],
                    spacing=6,
                ),
                padding=12,
                bgcolor=colors["surface"],
                border=ft.Border.all(1, colors["border"]),
                border_radius=12,
            ),
        )

        weekday_header = ft.Row(
            controls=[
                ft.Container(
                    content=ft.Text(
                        label,
                        size=11,
                        color=colors["muted"],
                        text_align="center",
                    ),
                    expand=True,
                    alignment=ft.Alignment.CENTER,
                )
                for label in ("一", "二", "三", "四", "五", "六", "日")
            ],
            spacing=4,
        )
        week_rows = []
        today = date.today()
        month_weeks = calendar.Calendar(firstweekday=0).monthdayscalendar(
            self.calendar_month.year, self.calendar_month.month
        )
        while len(month_weeks) < 6:
            month_weeks.append([0] * 7)
        for week in month_weeks:
            day_cells = []
            for day_number in week:
                if not day_number:
                    day_cells.append(ft.Container(expand=True, height=82))
                    continue
                day_date = self.calendar_month.replace(day=day_number)
                selected = day_date == self.calendar_selected_date
                is_today = day_date == today
                day_items = items_by_date.get(day_date, [])
                item_controls = [self._calendar_chip(item) for item in day_items[:2]]
                if len(day_items) > 2:
                    item_controls.append(
                        ft.Text(
                            f"还有 {len(day_items) - 2} 项",
                            size=8,
                            color="white" if selected else colors["muted"],
                        )
                    )
                day_cells.append(
                    ft.Container(
                        expand=True,
                        height=82,
                        content=ft.DragTarget(
                            group="calendar-item",
                            on_accept=lambda event, chosen=day_date: self._drop_on_date(
                                event, chosen
                            ),
                            content=ft.Container(
                                content=ft.Column(
                                    controls=[
                                        ft.Text(
                                            str(day_number),
                                            size=11,
                                            weight=(
                                                "bold"
                                                if selected or is_today
                                                else "normal"
                                            ),
                                            color=(
                                                "white" if selected else colors["text"]
                                            ),
                                        ),
                                        *item_controls,
                                    ],
                                    spacing=3,
                                ),
                                height=82,
                                padding=5,
                                border_radius=8,
                                bgcolor=(
                                    colors["primary"]
                                    if selected
                                    else colors["task_bg"] if is_today else None
                                ),
                                border=(
                                    ft.Border.all(1, colors["primary"])
                                    if is_today and not selected
                                    else None
                                ),
                                on_click=lambda _, chosen=day_date: self._select_calendar_date(
                                    chosen
                                ),
                            ),
                        ),
                    )
                )
            week_rows.append(ft.Row(controls=day_cells, spacing=4))

        calendar_card = ft.Container(
            content=ft.Column(
                controls=[
                    ft.Row(
                        controls=[
                            ft.IconButton(
                                icon=ft.Icons.CHEVRON_LEFT_ROUNDED,
                                tooltip="上个月",
                                on_click=lambda _: self._change_calendar_month(-1),
                            ),
                            ft.Text(
                                f"{self.calendar_month.year} 年 {self.calendar_month.month} 月",
                                size=18,
                                weight="bold",
                                color=colors["text"],
                                expand=True,
                                text_align="center",
                            ),
                            ft.IconButton(
                                icon=ft.Icons.CHEVRON_RIGHT_ROUNDED,
                                tooltip="下个月",
                                on_click=lambda _: self._change_calendar_month(1),
                            ),
                            ft.TextButton("今天", on_click=lambda _: self._go_to_today()),
                        ],
                        vertical_alignment="center",
                    ),
                    weekday_header,
                    *week_rows,
                ],
                spacing=5,
            ),
            padding=14,
            bgcolor=colors["surface"],
            border=ft.Border.all(1, colors["border"]),
            border_radius=12,
            col={"xs": 12, "lg": 6},
        )

        agenda_items = []
        for item in self._calendar_items(self.calendar_selected_date):
            accent = colors["palette"][item["color_key"]]["accent"]
            time_label = "全天" if item["all_day"] else f"{item['start_at']:%H:%M}"
            if item["end_at"] and not item["all_day"]:
                time_label += f" - {item['end_at']:%H:%M}"
            agenda_items.append(
                ft.Draggable(
                    group="calendar-item",
                    data=self._drag_data(item),
                    content=ft.Container(
                        content=ft.Row(
                            controls=[
                                ft.Checkbox(
                                    value=item["completed"],
                                    fill_color=accent,
                                    visual_density="compact",
                                    on_change=lambda event, current=item: self._toggle_calendar_item(
                                        current, bool(event.control.value)
                                    ),
                                ),
                                ft.Container(width=4, height=38, bgcolor=accent, border_radius=3),
                                ft.Column(
                                    controls=[
                                        ft.Text(
                                            item["title"],
                                            size=12,
                                            color=colors["muted"] if item["completed"] else colors["text"],
                                            style=ft.TextStyle(
                                                decoration="lineThrough" if item["completed"] else "none"
                                            ),
                                            overflow="ellipsis",
                                        ),
                                        ft.Text(
                                            f"{time_label} · {item['list_title']}",
                                            size=9,
                                            color=accent,
                                        ),
                                    ],
                                    spacing=1,
                                    expand=True,
                                ),
                                ft.Icon(ft.Icons.DRAG_INDICATOR_ROUNDED, size=15, color=colors["subtle"]),
                            ],
                            spacing=6,
                        ),
                        padding=7,
                        bgcolor=colors["task_bg"],
                        border_radius=8,
                        on_click=lambda _, current=item: self._edit_calendar_item(current),
                    ),
                    content_feedback=ft.Container(
                        content=ft.Text(item["title"], size=11, color="white"),
                        width=180,
                        padding=8,
                        bgcolor=accent,
                        border_radius=7,
                    ),
                )
            )
        if not agenda_items:
            agenda_items.append(
                ft.Container(
                    content=ft.Column(
                        controls=[
                            ft.Icon(ft.Icons.EVENT_AVAILABLE_ROUNDED, color=colors["subtle"]),
                            ft.Text("这一天没有安排", size=12, color=colors["muted"]),
                        ],
                        horizontal_alignment="center",
                    ),
                    padding=28,
                    alignment=ft.Alignment.CENTER,
                )
            )
        agenda_card = ft.Container(
            content=ft.Column(
                controls=[
                    ft.Row(
                        controls=[
                            ft.Column(
                                controls=[
                                    ft.Text(
                                        f"{self.calendar_selected_date.month} 月 {self.calendar_selected_date.day} 日",
                                        size=17,
                                        weight="bold",
                                        color=colors["text"],
                                    ),
                                    ft.Text("当天计划", size=10, color=colors["muted"]),
                                ],
                                spacing=0,
                                expand=True,
                            ),
                            ft.IconButton(
                                icon=ft.Icons.ADD_ROUNDED,
                                tooltip="新建日程",
                                icon_color="white",
                                bgcolor=colors["primary"],
                                on_click=lambda _: self.open_event_editor(
                                    initial_date=self.calendar_selected_date
                                ),
                            ),
                        ],
                        vertical_alignment="center",
                    ),
                    ft.Divider(height=8, color=colors["border"]),
                    ft.Column(
                        controls=agenda_items,
                        spacing=7,
                        scroll="auto",
                        height=520,
                    ),
                ],
                spacing=7,
            ),
            padding=14,
            bgcolor=colors["surface"],
            border=ft.Border.all(1, colors["border"]),
            border_radius=12,
            col={"xs": 12, "lg": 3},
        )
        return ft.ResponsiveRow(
            controls=[pool, calendar_card, agenda_card],
            spacing=10,
            run_spacing=10,
        )

    def _build_list_window(self):
        todo_list = next(
            (item for item in self.store.data["lists"] if item["id"] == self.list_id),
            None,
        )
        if todo_list is None:
            async def close_window(_):
                await self.page.window.close()

            self.page.add(
                ft.Container(
                    content=ft.Column(
                        controls=[
                            ft.Icon(
                                ft.Icons.INBOX_OUTLINED,
                                size=36,
                                color=self.colors["subtle"],
                            ),
                            ft.Text("这个清单已被删除", color=self.colors["muted"]),
                            ft.Button("关闭窗口", on_click=close_window),
                        ],
                        horizontal_alignment="center",
                    ),
                    alignment=ft.Alignment.CENTER,
                    expand=True,
                )
            )
            return

        card = self._make_card(todo_list, standalone=True)
        self.page.add(
            ft.Row(
                controls=[
                    ft.Text("独立清单", color=self.colors["muted"]),
                    ft.IconButton(
                        icon=ft.Icons.SETTINGS_ROUNDED,
                        icon_color=self.colors["muted"],
                        tooltip="全局设置",
                        visual_density="compact",
                        on_click=lambda _: self.open_settings_dialog(),
                    ),
                ],
                alignment="spaceBetween",
            ),
            ft.Container(height=4),
            card,
        )

    def _make_card(self, todo_list, standalone=False):
        return TodoListCard(
            todo_list,
            self.settings,
            self._add_task,
            self._toggle_task,
            self.open_task_editor,
            self._reorder_task,
            self._delete_task,
            None if standalone else self.open_list_window,
            self.open_list_editor,
            None if standalone else self.confirm_delete_list,
            standalone=standalone,
        )

    def _add_task(self, list_id, text):
        self.store.add_task(list_id, text)
        self.rebuild()

    def _toggle_task(self, list_id, task_id, completed):
        self.store.set_task_completed(list_id, task_id, completed)
        self.rebuild()

    def _reorder_task(self, list_id, old_index, new_index):
        self.store.reorder_task(list_id, old_index, new_index)
        self.rebuild()

    def open_task_editor(self, list_id, task_id):
        todo_list = self.store.get_list(list_id)
        task = next(item for item in todo_list["tasks"] if item["id"] == task_id)
        text_input = ft.TextField(
            label="任务内容",
            value=task["text"],
            autofocus=True,
            max_length=120,
        )
        parsed_due = _parse_datetime(task.get("due_at"))
        selected_date = [parsed_due.date() if parsed_due else None]
        selected_time = [parsed_due.time().replace(tzinfo=None) if parsed_due else time(18, 0)]
        all_day_switch = ft.Switch(
            label="全天",
            value=bool(task.get("all_day", False)),
        )
        date_button = ft.Button(
            content=(
                selected_date[0].strftime("%Y-%m-%d")
                if selected_date[0]
                else "设置日期"
            ),
            icon=ft.Icons.CALENDAR_MONTH_ROUNDED,
        )
        time_button = ft.Button(
            content=selected_time[0].strftime("%H:%M"),
            icon=ft.Icons.SCHEDULE_ROUNDED,
            disabled=selected_date[0] is None or all_day_switch.value,
        )
        clear_date_button = ft.IconButton(
            icon=ft.Icons.CLOSE_ROUNDED,
            tooltip="清除日期",
            visible=selected_date[0] is not None,
        )
        reminder_value = (
            str(task.get("reminder_minutes"))
            if task.get("reminder_minutes") is not None
            else "none"
        )
        reminder_selector = ft.Dropdown(
            label="提醒",
            value=reminder_value,
            options=[
                ft.DropdownOption(key=key, text=label)
                for key, (_, label) in REMINDER_OPTIONS.items()
            ],
            leading_icon=ft.Icons.NOTIFICATIONS_OUTLINED,
            dense=True,
        )

        def refresh_date_controls():
            date_button.content = (
                selected_date[0].strftime("%Y-%m-%d")
                if selected_date[0]
                else "设置日期"
            )
            time_button.content = selected_time[0].strftime("%H:%M")
            time_button.disabled = selected_date[0] is None or all_day_switch.value
            clear_date_button.visible = selected_date[0] is not None
            date_button.update()
            time_button.update()
            clear_date_button.update()

        def pick_date(_):
            def selected(event):
                value = event.control.value
                selected_date[0] = value.date() if isinstance(value, datetime) else value
                refresh_date_controls()

            self.page.show_dialog(
                ft.DatePicker(
                    value=selected_date[0] or date.today(),
                    first_date=date.today() - timedelta(days=3650),
                    last_date=date.today() + timedelta(days=3650),
                    help_text="选择任务日期",
                    cancel_text="取消",
                    confirm_text="确定",
                    on_change=selected,
                )
            )

        def pick_time(_):
            def selected(event):
                selected_time[0] = event.control.value
                refresh_date_controls()

            self.page.show_dialog(
                ft.TimePicker(
                    value=selected_time[0],
                    help_text="选择任务时间",
                    cancel_text="取消",
                    confirm_text="确定",
                    on_change=selected,
                )
            )

        def clear_date(_):
            selected_date[0] = None
            reminder_selector.value = "none"
            reminder_selector.update()
            refresh_date_controls()

        date_button.on_click = pick_date
        time_button.on_click = pick_time
        clear_date_button.on_click = clear_date
        all_day_switch.on_change = lambda _: refresh_date_controls()

        def submit(_):
            text = (text_input.value or "").strip()
            if not text:
                text_input.error = "请输入任务内容"
                text_input.update()
                return
            due_at = None
            if selected_date[0]:
                due_at = datetime.combine(
                    selected_date[0], selected_time[0]
                ).astimezone().isoformat(timespec="seconds")
            reminder_minutes = REMINDER_OPTIONS.get(
                reminder_selector.value or "none", (None, "不提醒")
            )[0]
            self.store.update_task_details(
                list_id,
                task_id,
                text,
                due_at,
                reminder_minutes if due_at else None,
                bool(all_day_switch.value),
            )
            self.page.pop_dialog()
            self.rebuild()

        text_input.on_submit = submit
        self.page.show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text("编辑任务"),
                content=ft.Column(
                    controls=[
                        text_input,
                        ft.Text("日期与时间", size=12, color=self.colors["muted"]),
                        ft.Row(
                            controls=[
                                date_button,
                                time_button,
                                all_day_switch,
                                clear_date_button,
                            ],
                            spacing=6,
                            wrap=True,
                        ),
                        reminder_selector,
                        ft.Text(
                            "提醒会在 ZenFlow 运行时于本机触发",
                            size=10,
                            color=self.colors["subtle"],
                        ),
                    ],
                    spacing=10,
                    tight=True,
                    width=390,
                ),
                actions=[
                    ft.TextButton("取消", on_click=lambda _: self.page.pop_dialog()),
                    ft.Button(
                        "保存",
                        bgcolor=self.colors["primary"],
                        color="white",
                        on_click=submit,
                    ),
                ],
                actions_alignment="end",
            )
        )

    def open_event_editor(self, event_id=None, initial_date=None):
        event = next(
            (
                item
                for item in self.store.data.get("events", [])
                if item["id"] == event_id
            ),
            None,
        )
        start = _parse_datetime(event.get("start_at")) if event else None
        end = _parse_datetime(event.get("end_at")) if event else None
        selected_date = [start.date() if start else initial_date or date.today()]
        start_time = [start.time().replace(tzinfo=None) if start else time(9, 0)]
        end_time = [end.time().replace(tzinfo=None) if end else time(10, 0)]

        title_input = ft.TextField(
            label="日程标题",
            value=event["title"] if event else "",
            autofocus=True,
            max_length=120,
        )
        notes_input = ft.TextField(
            label="备注",
            value=event.get("notes", "") if event else "",
            multiline=True,
            min_lines=2,
            max_lines=3,
            max_length=500,
        )
        list_selector = ft.Dropdown(
            label="所属清单",
            value=event.get("list_id") if event and event.get("list_id") else "none",
            options=[ft.DropdownOption(key="none", text="无清单（独立日程）")]
            + [
                ft.DropdownOption(key=todo_list["id"], text=todo_list["title"])
                for todo_list in self.store.data["lists"]
            ],
            leading_icon=ft.Icons.LIST_ALT_ROUNDED,
            dense=True,
        )
        color_selector = ft.Dropdown(
            label="日程颜色",
            value=event.get("color_key", "coral") if event else "coral",
            options=[
                ft.DropdownOption(
                    key=key,
                    text=self.settings["color_meanings"].get(key, key) or key,
                )
                for key in COLOR_KEYS
            ],
            leading_icon=ft.Icons.PALETTE_OUTLINED,
            dense=True,
        )
        reminder_selector = ft.Dropdown(
            label="提醒",
            value=(
                str(event.get("reminder_minutes"))
                if event and event.get("reminder_minutes") is not None
                else "none"
            ),
            options=[
                ft.DropdownOption(key=key, text=label)
                for key, (_, label) in REMINDER_OPTIONS.items()
            ],
            leading_icon=ft.Icons.NOTIFICATIONS_OUTLINED,
            dense=True,
        )
        all_day_switch = ft.Switch(
            label="全天日程",
            value=bool(event.get("all_day", False)) if event else False,
        )
        form_error = ft.Text(size=10, color=self.colors["danger"], visible=False)
        date_button = ft.Button(
            selected_date[0].strftime("%Y-%m-%d"),
            icon=ft.Icons.CALENDAR_MONTH_ROUNDED,
        )
        start_button = ft.Button(
            start_time[0].strftime("%H:%M"),
            icon=ft.Icons.PLAY_ARROW_ROUNDED,
            disabled=all_day_switch.value,
        )
        end_button = ft.Button(
            end_time[0].strftime("%H:%M"),
            icon=ft.Icons.STOP_ROUNDED,
            disabled=all_day_switch.value,
        )

        def refresh_time_controls():
            date_button.content = selected_date[0].strftime("%Y-%m-%d")
            start_button.content = start_time[0].strftime("%H:%M")
            end_button.content = end_time[0].strftime("%H:%M")
            start_button.disabled = bool(all_day_switch.value)
            end_button.disabled = bool(all_day_switch.value)
            date_button.update()
            start_button.update()
            end_button.update()

        def pick_date(_):
            def selected(event):
                value = event.control.value
                selected_date[0] = value.date() if isinstance(value, datetime) else value
                refresh_time_controls()

            self.page.show_dialog(
                ft.DatePicker(
                    value=selected_date[0],
                    first_date=date.today() - timedelta(days=3650),
                    last_date=date.today() + timedelta(days=3650),
                    help_text="选择日程日期",
                    cancel_text="取消",
                    confirm_text="确定",
                    on_change=selected,
                )
            )

        def pick_clock(target, label):
            def open_picker(_):
                def selected(event):
                    target[0] = event.control.value
                    refresh_time_controls()

                self.page.show_dialog(
                    ft.TimePicker(
                        value=target[0],
                        help_text=label,
                        cancel_text="取消",
                        confirm_text="确定",
                        on_change=selected,
                    )
                )

            return open_picker

        date_button.on_click = pick_date
        start_button.on_click = pick_clock(start_time, "开始时间")
        end_button.on_click = pick_clock(end_time, "结束时间")
        all_day_switch.on_change = lambda _: refresh_time_controls()

        def submit(_):
            title = (title_input.value or "").strip()
            if not title:
                title_input.error = "请输入日程标题"
                title_input.update()
                return
            if all_day_switch.value:
                start_at = datetime.combine(selected_date[0], time(9, 0)).astimezone()
                end_at = None
            else:
                start_at = datetime.combine(selected_date[0], start_time[0]).astimezone()
                end_at = datetime.combine(selected_date[0], end_time[0]).astimezone()
                if end_at <= start_at:
                    form_error.value = "结束时间必须晚于开始时间"
                    form_error.visible = True
                    form_error.update()
                    return
            reminder_minutes = REMINDER_OPTIONS.get(
                reminder_selector.value or "none", (None, "不提醒")
            )[0]
            selected_list_id = (
                None if list_selector.value in (None, "none") else list_selector.value
            )
            kwargs = {
                "title": title,
                "start_at": start_at.isoformat(timespec="seconds"),
                "end_at": end_at.isoformat(timespec="seconds") if end_at else None,
                "list_id": selected_list_id,
                "color_key": color_selector.value or "coral",
                "notes": (notes_input.value or "").strip(),
                "reminder_minutes": reminder_minutes,
                "all_day": bool(all_day_switch.value),
            }
            if event:
                self.store.update_event(event_id, **kwargs)
            else:
                self.store.add_event(**kwargs)
            self.page.pop_dialog()
            self.rebuild()

        def delete_event(_):
            self.store.delete_event(event_id)
            self.page.pop_dialog()
            self.rebuild()

        actions = []
        if event:
            actions.append(
                ft.TextButton(
                    "删除日程",
                    icon=ft.Icons.DELETE_OUTLINE_ROUNDED,
                    style=ft.ButtonStyle(color=self.colors["danger"]),
                    on_click=delete_event,
                )
            )
        actions.extend(
            [
                ft.TextButton("取消", on_click=lambda _: self.page.pop_dialog()),
                ft.Button(
                    "保存",
                    bgcolor=self.colors["primary"],
                    color="white",
                    on_click=submit,
                ),
            ]
        )
        self.page.show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text("编辑日程" if event else "新建日程"),
                content=ft.Column(
                    controls=[
                        title_input,
                        ft.Row(
                            controls=[date_button, start_button, end_button],
                            spacing=6,
                            wrap=True,
                        ),
                        all_day_switch,
                        list_selector,
                        color_selector,
                        reminder_selector,
                        notes_input,
                        form_error,
                        ft.Text(
                            "提醒会在 ZenFlow 运行时于本机触发",
                            size=10,
                            color=self.colors["subtle"],
                        ),
                    ],
                    spacing=9,
                    width=430,
                    height=520,
                    scroll="auto",
                ),
                actions=actions,
                actions_alignment="end",
            )
        )

    def _delete_task(self, list_id, task_id):
        self.store.delete_task(list_id, task_id)
        self.rebuild()

    def _on_window_event(self, event):
        if event.type == ft.WindowEventType.FOCUS:
            if self.page.window.badge_label:
                self.page.window.badge_label = ""
                self.page.window.update()
            self.store.reload()
            self.rebuild()

    async def _reminder_loop(self):
        while True:
            await asyncio.sleep(15)
            try:
                reminders = self.store.claim_due_reminders()
                if not reminders:
                    continue
                if len(reminders) == 1:
                    reminder = reminders[0]
                    message = (
                        f"{reminder['task_text']} · {reminder['list_title']}"
                        f" · {format_due_time(reminder['due_at'])}"
                    )
                else:
                    message = f"有 {len(reminders)} 项任务到达提醒时间"
                self.page.window.badge_label = str(len(reminders))
                self.page.window.update()
                await self.page.window.to_front()
                self.page.show_dialog(
                    ft.SnackBar(
                        content=ft.Row(
                            controls=[
                                ft.Icon(
                                    ft.Icons.NOTIFICATIONS_ACTIVE_ROUNDED,
                                    color=self.colors["primary"],
                                ),
                                ft.Text(message, expand=True),
                            ]
                        )
                    )
                )
            except Exception:
                return

    def open_list_window(self, list_id):
        process = self.child_processes.get(list_id)
        if process and process.poll() is None:
            return
        if getattr(sys, "frozen", False):
            command = [sys.executable, "--list", list_id]
        else:
            command = [sys.executable, str(Path(__file__).resolve()), "--list", list_id]
        creation_flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        self.child_processes[list_id] = subprocess.Popen(
            command,
            cwd=str(self.store.path.parent),
            creationflags=creation_flags,
        )

    def _color_swatch(self, color_key, selected, on_click, theme_name=None):
        colors = theme_tokens(theme_name or self.settings["theme"])
        accent = colors["palette"][color_key]["accent"]
        meaning = self.settings["color_meanings"].get(color_key, "") or "未分类"
        return ft.Container(
            width=40,
            height=40,
            bgcolor=accent,
            border=ft.Border.all(
                3 if selected else 1,
                colors["text"] if selected else colors["border"],
            ),
            border_radius=8,
            tooltip=meaning,
            on_click=on_click,
        )

    def open_list_editor(self, list_id=None):
        editing = self.store.get_list(list_id) if list_id else None
        selected_key = [
            editing["color_key"]
            if editing
            else COLOR_KEYS[len(self.store.data["lists"]) % len(COLOR_KEYS)]
        ]
        title_input = ft.TextField(
            label="清单名称",
            value=editing["title"] if editing else "",
            autofocus=True,
            max_length=30,
        )
        meaning_text = ft.Text(color=self.colors["muted"], size=13)
        swatch_row = ft.Row(spacing=10)

        def refresh_swatches():
            meaning = self.settings["color_meanings"].get(selected_key[0], "")
            meaning_text.value = f"颜色含义：{meaning or '未分类'}"
            swatch_row.controls = [
                self._color_swatch(
                    key,
                    key == selected_key[0],
                    lambda _, color_key=key: select_color(color_key),
                )
                for key in COLOR_KEYS
            ]

        def select_color(color_key):
            selected_key[0] = color_key
            refresh_swatches()
            swatch_row.update()
            meaning_text.update()

        def submit(_):
            title = (title_input.value or "").strip()
            if not title:
                title_input.error = "请输入清单名称"
                title_input.update()
                return
            if editing:
                self.store.update_list(list_id, title, selected_key[0])
                created_list = None
            else:
                created_list = self.store.add_list(title, selected_key[0])
            self.page.pop_dialog()
            self.rebuild()
            if created_list:
                self.open_list_window(created_list["id"])

        refresh_swatches()
        title_input.on_submit = submit
        dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("编辑清单" if editing else "创建新清单"),
            content=ft.Column(
                controls=[
                    title_input,
                    ft.Text("清单颜色", color=self.colors["text"], weight="w500"),
                    swatch_row,
                    meaning_text,
                ],
                tight=True,
                spacing=12,
            ),
            actions=[
                ft.TextButton("取消", on_click=lambda _: self.page.pop_dialog()),
                ft.Button(
                    "保存",
                    bgcolor=self.colors["primary"],
                    color="white",
                    on_click=submit,
                ),
            ],
            actions_alignment="end",
        )
        self.page.show_dialog(dialog)

    def open_settings_dialog(self):
        current_theme = self.settings["theme"]
        theme_selector = ft.SegmentedButton(
            segments=[
                ft.Segment(
                    value="light", icon=ft.Icons.LIGHT_MODE_ROUNDED, label="明亮"
                ),
                ft.Segment(
                    value="dark", icon=ft.Icons.DARK_MODE_ROUNDED, label="黑暗"
                ),
            ],
            selected=[current_theme],
        )
        meaning_inputs = {
            key: ft.TextField(
                label="颜色含义",
                value=self.settings["color_meanings"].get(key, ""),
                max_length=16,
                dense=True,
                expand=True,
            )
            for key in COLOR_KEYS
        }
        meaning_rows = []
        for key in COLOR_KEYS:
            meaning_rows.append(
                ft.Row(
                    controls=[
                        self._color_swatch(key, False, None),
                        meaning_inputs[key],
                    ],
                    spacing=12,
                )
            )

        def save_settings(_):
            selected_theme = theme_selector.selected[0] if theme_selector.selected else "dark"
            meanings = {
                key: (meaning_inputs[key].value or "").strip() for key in COLOR_KEYS
            }
            self.store.update_settings(selected_theme, meanings)
            self.page.pop_dialog()
            self.rebuild()

        def create_backup(_):
            backup_path = self.store.create_backup()
            self.page.show_dialog(
                ft.SnackBar(ft.Text(f"已备份到 {backup_path.parent}"))
            )

        def open_data_folder(_):
            self.store.path.parent.mkdir(parents=True, exist_ok=True)
            if os.name == "nt":
                os.startfile(self.store.path.parent)

        dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("设置"),
            content=ft.Column(
                controls=[
                    ft.Text("外观模式", weight="w500"),
                    theme_selector,
                    ft.Divider(height=12, color=self.colors["border"]),
                    ft.Text("颜色代表", weight="w500"),
                    *meaning_rows,
                    ft.Divider(height=12, color=self.colors["border"]),
                    ft.Text("本地数据", weight="w500"),
                    ft.Row(
                        controls=[
                            ft.Button(
                                "立即备份",
                                icon=ft.Icons.BACKUP_ROUNDED,
                                on_click=create_backup,
                            ),
                            ft.Button(
                                "打开数据目录",
                                icon=ft.Icons.FOLDER_OPEN_ROUNDED,
                                on_click=open_data_folder,
                            ),
                        ],
                        wrap=True,
                    ),
                ],
                spacing=12,
                height=470,
                scroll="auto",
            ),
            actions=[
                ft.TextButton("取消", on_click=lambda _: self.page.pop_dialog()),
                ft.Button(
                    "应用",
                    bgcolor=self.colors["primary"],
                    color="white",
                    on_click=save_settings,
                ),
            ],
            actions_alignment="end",
        )
        self.page.show_dialog(dialog)

    def confirm_delete_list(self, list_id):
        todo_list = self.store.get_list(list_id)

        def delete_list(_):
            self.store.delete_list(list_id)
            self.page.pop_dialog()
            self.rebuild()

        dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("删除清单？"),
            content=ft.Text(f"“{todo_list['title']}”及其中的任务都会被删除。"),
            actions=[
                ft.TextButton("取消", on_click=lambda _: self.page.pop_dialog()),
                ft.Button(
                    "删除",
                    bgcolor=self.colors["danger"],
                    color="white",
                    on_click=delete_list,
                ),
            ],
            actions_alignment="end",
        )
        self.page.show_dialog(dialog)


def main(page: ft.Page, list_id=None, initial_view="lists"):
    page.data = ZenFlowApp(page, list_id=list_id, initial_view=initial_view)


def run():
    if os.environ.get("ZENFLOW_DEBUG"):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        logging.basicConfig(
            level=logging.DEBUG,
            filename=DATA_DIR / "debug.log",
            encoding="utf-8",
            format="%(asctime)s %(levelname)s %(name)s %(message)s",
        )
    parser = argparse.ArgumentParser(description="ZenFlow 任务看板")
    parser.add_argument("--list", dest="list_id", help="在独立窗口打开指定清单")
    parser.add_argument(
        "--calendar",
        action="store_true",
        help="启动后直接打开日历规划视图",
    )
    parser.add_argument(
        "--completed",
        action="store_true",
        help="启动后直接打开已完成计划视图",
    )
    args = parser.parse_args()
    ft.run(
        lambda page: main(
            page,
            args.list_id,
            (
                "completed"
                if args.completed and not args.list_id
                else "calendar"
                if args.calendar and not args.list_id
                else "lists"
            ),
        )
    )


if __name__ == "__main__":
    run()
