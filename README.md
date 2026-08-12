# ZenFlow Desktop 3.4.0

ZenFlow 是一款本地优先、可离线使用的 Windows 待办清单与日程规划工具。它将多清单任务、月历排期、独立日程、完成记录、提醒和本地备份整合在一个轻量桌面应用中。

ZenFlow is a local-first, offline-capable Windows application for task lists and schedule planning. It combines multiple lists, calendar scheduling, independent events, completion history, reminders, and local backups in one lightweight desktop app.

## 主要功能 / Key Features

- 创建多个待办清单，并为每个清单设置名称、颜色和颜色含义。
- Create multiple task lists and assign a name, color, and custom color meaning to each list.

- 新建、编辑、完成、取消完成、删除和拖动排序任务。
- Create, edit, complete, reopen, delete, and drag to reorder tasks.

- 在独立窗口中打开某个清单，适合专注处理单一主题。
- Open any list in a separate window for focused work.

- 为任务设置日期、时间、全天状态和本地提醒。
- Assign a date, time, all-day status, and local reminder to a task.

- 使用月历查看所有清单的已排期任务和独立日程。
- View scheduled tasks from every list and independent events in a monthly calendar.

- 将未排期任务拖到日期上安排时间，也可以拖回待安排区域取消排期。
- Drag unscheduled tasks onto a date to schedule them, or return them to the unscheduled area.

- 创建带标题、备注、所属清单、起止时间、颜色和提醒的独立日程。
- Create independent events with a title, notes, linked list, start/end time, color, and reminder.

- 按日期查看完成记录，并按实际完成时间排列任务和日程。
- Review completed tasks and events by date, ordered by their actual completion time.

- 支持明亮和黑暗主题，以及中文和英文界面。
- Supports light and dark themes, plus Chinese and English interfaces.

- 使用本地 JSON 文件保存数据，支持写入保护、自动备份恢复和手动快照。
- Stores data in a local JSON file with protected writes, automatic backup recovery, and manual snapshots.

## 直接运行 Windows 版本 / Run the Windows Release

双击以下文件：

Double-click the following file:

```text
release\ZenFlow.exe
```

发布版已经包含所需的 Flet Windows 运行时，不需要单独安装 Python、Flutter、Android Studio、Docker、数据库或云端服务。个人构建未使用商业代码签名证书，因此 Windows SmartScreen 可能在第一次运行时显示提醒。

The release includes the required Flet Windows runtime. Python, Flutter, Android Studio, Docker, a database, and cloud services are not required. This personal build is not signed with a commercial code-signing certificate, so Windows SmartScreen may show a warning on first launch.

## 语言设置 / Language Settings

1. 点击右上角的设置图标。
2. 在“界面语言 / Language”中选择“中文”或“English”。
3. 点击“应用 / Apply”。

1. Select the settings icon in the upper-right corner.
2. Choose `中文` or `English` under `界面语言 / Language`.
3. Select `应用 / Apply`.

语言选择会立即应用并保存在本地数据中，下次启动时继续使用。清单名称、任务内容、日程内容和自定义颜色含义属于用户数据，不会因为切换界面语言而被自动翻译。

The selected language is applied immediately and saved locally for future launches. List names, task text, event content, and custom color meanings are user data and are not automatically translated when the interface language changes.

## 数据与备份 / Data and Backups

正常安装版的数据默认保存在：

The packaged application stores its data in:

```text
%LOCALAPPDATA%\ZenFlow\todo_data.json
```

可以设置 `ZENFLOW_DATA_DIR` 环境变量来覆盖默认数据目录。首次启动且目标目录没有数据时，程序会复制随版本附带的 `todo_data.json` 作为初始数据。

Set the `ZENFLOW_DATA_DIR` environment variable to override the default data directory. On first launch, if no data exists in the target directory, ZenFlow copies the bundled `todo_data.json` as seed data.

每次成功写入前，程序会维护 `todo_data.json.bak`。如果主数据文件损坏，程序会尝试从该备份恢复。设置页中的“立即备份 / Back up now”会在以下目录创建带时间戳的快照，最多保留 20 份：

Before each successful write, ZenFlow maintains `todo_data.json.bak`. If the main file becomes invalid, the app attempts to recover from that backup. `立即备份 / Back up now` creates timestamped snapshots in the following directory and retains the latest 20 files:

```text
%LOCALAPPDATA%\ZenFlow\backups\
```

## 提醒说明 / Reminder Behavior

提醒完全在本机触发，不需要联网。ZenFlow 必须保持运行才能显示提醒；程序退出后不会作为 Windows 后台服务继续运行。

Reminders are triggered locally and do not require internet access. ZenFlow must remain running to display them; it does not continue as a Windows background service after the app exits.

支持的提醒时间包括：到期时、提前 10 分钟、提前 1 小时和提前 1 天。

Available reminder times are: at due time, 10 minutes before, 1 hour before, and 1 day before.

## 从源码运行 / Run from Source

环境要求：Python 3.10 或更高版本，以及 Windows 10/11。

Requirements: Python 3.10 or newer, and Windows 10/11.

在 `version3` 目录执行：

Run the following commands from the `version3` directory:

```powershell
python -m pip install -r requirements.txt
python dashboard.py
```

可以直接进入日历或已完成视图：

You can also open the calendar or completed view directly:

```powershell
python dashboard.py --calendar
python dashboard.py --completed
```

旧入口 `todo.py` 仍然可用，并会启动同一个 ZenFlow 应用。

The legacy `todo.py` entry point remains available and starts the same ZenFlow application.

## 测试 / Tests

运行完整单元测试：

Run the complete unit test suite:

```powershell
python -m unittest -v
```

测试覆盖数据迁移、任务与日程操作、备份恢复、提醒、日历布局、完成记录、主题和语言设置持久化，以及当前 Flet API 的控件构造。

The tests cover data migration, task and event operations, backup recovery, reminders, calendar layout, completion history, theme and language persistence, and control construction with the current Flet API.

## 构建 Windows 发布版 / Build the Windows Release

安装依赖后执行：

After installing the dependencies, run:

```powershell
.\build_release.ps1
```

脚本会校验 `vendor\flet-windows.zip` 的 SHA-256，使用 PyInstaller/Flet 打包应用，并生成：

The script verifies the SHA-256 of `vendor\flet-windows.zip`, packages the app with PyInstaller/Flet, and creates:

```text
release\ZenFlow.exe
release\SHA256SUMS.txt
```

## 项目结构 / Project Structure

```text
version3/
|-- dashboard.py          # 主应用与数据层 / Main application and data layer
|-- todo.py               # 兼容启动入口 / Compatibility entry point
|-- test_dashboard.py     # 单元测试 / Unit tests
|-- todo_data.json        # 首次启动数据模板 / First-launch seed data
|-- requirements.txt      # Python 依赖 / Python dependencies
|-- build_release.ps1     # Windows 打包脚本 / Windows packaging script
|-- vendor/               # 离线 Flet Windows 运行时 / Offline Flet Windows runtime
|-- release/              # 已构建的可执行文件 / Built executable
|-- VERSION.txt           # 版本说明 / Version notes
`-- README.md             # 本文档 / This document
```

## 当前限制 / Current Limitations

Version 3 是单机单用户桌面版本，不包含账号、云同步、手机端、附件上传或团队协作。数据保存在当前 Windows 用户的本地目录中。

Version 3 is a single-device, single-user desktop release. It does not include accounts, cloud sync, a mobile client, attachments, or team collaboration. Data is stored locally for the current Windows user.

## 常见问题 / Troubleshooting

如果程序无法启动，请先从源码运行 `python dashboard.py` 查看终端错误，并确认依赖安装成功。设置 `ZENFLOW_DEBUG=1` 后启动可在数据目录中生成 `debug.log`。

If the app does not start, run `python dashboard.py` from source to inspect terminal errors and confirm that dependencies are installed. Launching with `ZENFLOW_DEBUG=1` writes `debug.log` to the data directory.

如果数据文件损坏，请先保留整个数据目录。ZenFlow 会自动尝试读取 `todo_data.json.bak`，手动备份则位于 `backups` 子目录。

If the data file is damaged, preserve the entire data directory first. ZenFlow automatically attempts to read `todo_data.json.bak`; manual snapshots are stored in the `backups` subdirectory.
