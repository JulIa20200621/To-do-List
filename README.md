# ZenFlow Desktop 1.3.3

ZenFlow 是一款本地优先、可离线使用的 Windows 个人计划工具。应用包含相互独立的待办系统和行程系统，并通过今日主页与日历统一查看时间安排。

ZenFlow is a local-first, offline-capable Windows personal planner. It provides separate to-do and event systems, while the Today home page and calendar combine them into one schedule.

## 主要功能 / Key Features

- 明亮主题背景使用米白色 `#EBE8D9`，降低纯白背景的视觉刺激，同时保留原有低饱和卡片与分类配色。
- The light theme uses an off-white `#EBE8D9` background to reduce glare while preserving the existing muted cards and category colors.

- 每个页面使用自己的名称作为主标题，标题下方实时显示当前日期、星期和精确到秒的本地时间。
- Each page uses its own name as the main title, with the local date, weekday, and a live clock shown underneath.

- “每日必做”用于统一编辑每天重复出现的固定行程和每日待办，例如起床、上课、背单词和运动。
- Daily Routines manages recurring events and daily to-dos in one place, such as waking up, classes, vocabulary practice, and exercise.

- 每日必做不再占用独立导航栏目：可以直接从首页“今日安排”新增和编辑，也会在清单视图最前方显示为固定清单。
- Daily Routines no longer has a separate navigation entry. Add and edit routines from Today's schedule; the fixed routine list is pinned first in Lists.

- 每日必做使用专属颜色，普通清单和其他项目不能使用或重复该颜色。
- Daily Routines use a reserved color that normal lists and other items cannot select or reuse.

- 修复首页按钮布局导致的灰色错误占位；所有待办清单卡片的可视宽度缩小 25 像素。
- Fixed the gray error placeholder caused by the Today action layout; all to-do list cards are visually 25 pixels narrower.

- 窗口尺寸分为两组独立记忆：今日、清单和已完成共用普通尺寸，行程和日历共用规划尺寸；调整一组不会改变另一组。
- Window sizes are remembered in two independent groups: Today, Lists, and Completed share the standard size, while Events and Calendar share the planner size. Resizing one group does not change the other.

- 固定行程按开始时间与持续时间显示；每日待办可以每天单独勾选，某一天的完成状态不会影响其他日期。
- Recurring events use a start time and duration. Daily to-dos can be checked independently for each date.

- 启动后默认进入“今日”主页，按时间显示当天所有已安排的行程和待办。
- Opens on the Today home page and shows all scheduled events and to-dos for the day in time order.

- 待办系统保留多清单、完成勾选、拖动排序、完成记录和独立清单窗口。
- The to-do system retains multiple lists, completion checkboxes, drag sorting, completion history, and standalone list windows.

- 行程系统拥有独立入口和“新建行程”按钮，不提供完成状态，以大号彩色圆点表示行程分类。
- The event system has its own entry point and New Event action. Events have no completion state and use large colored dots for categories.

- 行程页采用每周课表布局：每天一个独立框，固定显示 `08:00–18:00` 小时线；即使当天没有行程也保留空网格。
- The Events page uses a weekly timetable: each day has its own panel with fixed `08:00–18:00` hourly lines, including empty days.

- 行程按开始分钟和持续时间定位为彩色色块，重叠行程自动并排显示；可切换上一周、本周和下一周。
- Events are positioned as colored blocks using their start minute and duration. Overlapping events are shown side by side, with previous/current/next week navigation.

- 课表横向滚动区使用常驻圆角轨道，滑块在悬停或拖动时使用主题色并加粗，同时保留底部留白。
- The timetable uses a persistent rounded horizontal scrollbar whose thumb becomes thicker and uses the accent color on hover or drag, with additional bottom spacing.

- 待办和行程分别配置颜色含义，互不影响。
- To-dos and events have separate configurable color meanings.

- 创建多个待办清单，并为每个清单设置名称、颜色和颜色含义。
- Create multiple task lists and assign a name, color, and custom color meaning to each list.

- 新建、编辑、完成、取消完成、删除和拖动排序任务。
- Create, edit, complete, reopen, delete, and drag to reorder tasks.

- 在独立窗口中打开某个清单，适合专注处理单一主题。
- Open any list in a separate window for focused work.

- 为任务设置日期、时间、全天状态和本地提醒。
- Assign a date, time, all-day status, and local reminder to a task.

- 使用月历查看已排期待办、独立行程和每日固定项目，默认同时显示行程与待办。
- View scheduled to-dos, independent events, and recurring daily items together in the monthly calendar; events and to-dos are both shown by default.

- 在日历顶部选择“全部 / 行程 / 待办”，筛选结果同时作用于月历和当天详情。
- Choose `All / Events / To-dos` above the calendar to filter both the month view and daily agenda.

- 将未排期任务拖到日期上安排时间，也可以拖回待安排区域取消排期。
- Drag unscheduled tasks onto a date to schedule them, or return them to the unscheduled area.

- 直接在日历中创建行程，设置精确到分钟的开始和结束时间，以及标题、备注、所属清单、颜色和提醒。
- Create events directly in the calendar with minute-level start/end times, a title, notes, linked list, color, and reminder.

- 按日期查看待办完成记录，并按实际完成时间排列。
- Review completed to-dos by date, ordered by their actual completion time.

- 支持明亮和黑暗主题，以及中文和英文界面。
- Supports light and dark themes, plus Chinese and English interfaces.

- 使用本地 JSON 文件保存数据，支持写入保护、自动备份恢复和手动快照。
- Stores data in a local JSON file with protected writes, automatic backup recovery, and manual snapshots.

## 直接运行 Windows 版本 / Run the Windows Release

双击以下文件：

Double-click the following file:

```text
release\v1.3.0\ZenFlow-v1.3.0-windows-x64.exe
```

发布版已经包含所需的 Flet Windows 运行时，不需要单独安装 Python、Flutter、Android Studio、Docker、数据库或云端服务。个人构建未使用商业代码签名证书，因此 Windows SmartScreen 可能在第一次运行时显示提醒。

The release includes the required Flet Windows runtime. Python, Flutter, Android Studio, Docker, a database, and cloud services are not required. This personal build is not signed with a commercial code-signing certificate, so Windows SmartScreen may show a warning on first launch.

## 可用版本 / Available Releases

| 版本 / Version | 内容 / Contents | 文件 / File |
| --- | --- | --- |
| `v1.2.0` | 独立待办与行程系统、今日主页、混合日历；行程页仍为日期列表。 / Separate to-do and event systems, Today home, combined calendar; events remain in a dated list. | `release\v1.2.0\ZenFlow-v1.2.0-windows-x64.exe` |
| `v1.2.1` | 每日课表行程页、分钟级色块、重叠分列和美化横向滚动条。 / Daily timetable, minute-level blocks, overlap columns, and polished horizontal scrollbar. | `release\v1.2.1\ZenFlow-v1.2.1-windows-x64.exe` |
| `v1.3.0` | 每页独立标题、实时时钟，以及支持固定行程和每日待办的“每日必做”系统。 / Per-page titles, live date and time, and Daily Routines for recurring events and to-dos. | `release\v1.3.0\ZenFlow-v1.3.0-windows-x64.exe` |
| `v1.3.1` | 将每日必做整合到今日安排和置顶清单，并为其增加独占颜色。 / Integrated Daily Routines into Today and the pinned Lists card with a reserved color. | `release\v1.3.1\ZenFlow-v1.3.1-windows-x64.exe` |
| `v1.3.2` | 修复首页渲染、缩窄待办卡片，并加入两组独立窗口尺寸。 / Fixed Today rendering, narrowed to-do cards, and added two independent window-size groups. | `release\v1.3.2\ZenFlow-v1.3.2-windows-x64.exe` |
| `v1.3.3` | 将明亮主题背景更新为米白色 `#EBE8D9`。 / Updated the light-theme background to off-white `#EBE8D9`. | `release\v1.3.3\ZenFlow-v1.3.3-windows-x64.exe` |

每个目录都有独立的 `SHA256SUMS.txt`，可以按需验证对应 exe。`v1.3.3` 是当前推荐版本。

Each directory includes its own `SHA256SUMS.txt` for optional verification. `v1.3.3` is the currently recommended release.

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

测试覆盖数据迁移、待办与行程操作、每日固定项目及其按日期完成状态、今日时间排序、行程圆点、独立颜色分类、备份恢复、提醒、日历布局、完成记录、主题和语言设置持久化，以及当前 Flet API 的控件构造。

The tests cover data migration, to-do and event operations, recurring daily items and date-specific completion, Today ordering, event dots, separate color categories, backup recovery, reminders, calendar layout, completion history, theme and language persistence, and control construction with the current Flet API.

## 构建 Windows 发布版 / Build the Windows Release

安装依赖后执行：

After installing the dependencies, run:

```powershell
.\build_release.ps1
```

脚本会校验 `vendor\flet-windows.zip` 的 SHA-256，使用 PyInstaller/Flet 打包应用，并生成：

The script verifies the SHA-256 of `vendor\flet-windows.zip`, packages the app with PyInstaller/Flet, and creates:

```text
release\v1.3.3\ZenFlow-v1.3.3-windows-x64.exe
release\v1.3.3\SHA256SUMS.txt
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
