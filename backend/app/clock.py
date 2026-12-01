"""可替换的时钟：评测时固定“基准日期”，保证同一测试集在不同日期重跑得到同一窗口。

默认使用系统日期；评测脚本通过环境变量 STUDYPILOT_FIXED_TODAY 固定为用例的
base_date，这样计划窗口、考试日期判断和任务日期都不随运行日期漂移。
"""

import os
from datetime import date


def today() -> date:
    """返回当前基准日期；设置 STUDYPILOT_FIXED_TODAY=YYYY-MM-DD 时返回该日期。"""
    fixed = os.environ.get("STUDYPILOT_FIXED_TODAY", "").strip()
    if fixed:
        try:
            return date.fromisoformat(fixed)
        except ValueError:
            pass
    return date.today()
