"""兼容旧启动方式：统一进入 Flet 版 ZenFlow 看板。"""

import flet as ft

from dashboard import main


if __name__ == "__main__":
    ft.run(main)
