# ZenFlow Desktop 3.3.0

这是一个可以完全离线使用的 Windows 本地版，不需要 Flutter、Android Studio、Docker、数据库或云端服务器。

## 直接使用

双击 `release\ZenFlow.exe`。第一次启动时，如果本机还没有 Version 3 数据，程序会复制本版本附带的 `todo_data.json` 作为初始数据。

日常数据保存在：

```text
%LOCALAPPDATA%\ZenFlow\todo_data.json
```

程序每次安全写入时会维护一份 `todo_data.json.bak`。设置页中的“立即备份”会在 `backups` 子目录生成带时间戳的快照，最多保留 20 份。

## 功能

- 小巧 Dashboard 汇总所有清单
- 每个清单可在独立窗口中打开
- 新建清单后自动打开独立窗口
- 新建、编辑、完成和删除任务
- 完成任务时记录本机完成时间
- “已完成计划”按日期生成每日清单，并按当天完成先后显示任务和日程
- 每条完成记录显示所属清单与完成时间，支持取消完成或重新编辑
- 跨清单月历集中显示所有已排期任务和独立日程
- 从“待安排”区把任意清单任务拖到日期，也可在日期之间移动
- 把任务拖回“待安排”区以取消排期
- 点击日期查看当天计划，并直接新建、编辑、完成或删除日程
- 独立日程支持标题、关联清单、日期、起止时间、全天、提醒和备注
- 为任务设置本地日期、时间、全天状态和提醒
- 到期时、提前 10 分钟、1 小时或 1 天提醒
- 使用任务右侧拖拽手柄手动排序
- 明亮与黑暗主题
- 清单颜色和颜色含义设置
- 本地 JSON 持久化、跨窗口写入保护和备份恢复

提醒不需要联网，但 ZenFlow 必须保持运行；程序完全退出后不会作为后台服务唤醒 Windows。

## 从源码测试

```powershell
python -m pip install -r requirements.txt
python -m unittest -v
python dashboard.py
python dashboard.py --calendar
python dashboard.py --completed
```

## 重新打包

```powershell
.\build_release.ps1
```

生成文件位于 `release\ZenFlow.exe`。这是未购买代码签名证书的个人构建，Windows SmartScreen 可能在第一次运行时显示提醒。

构建会把 `vendor\flet-windows.zip` 中的 Flet 0.86.5 Windows 运行时一并封装进 exe，并在打包前校验 SHA-256。成品第一次启动时只会在本机解压运行时，不需要联网下载。

## 当前边界

Version 3 是单机单用户版本，不含账号、云同步、手机端、附件和团队协作。这些功能继续在 Version 2 的 Flutter/FastAPI 架构上开发，后续再提供显式数据迁移。
