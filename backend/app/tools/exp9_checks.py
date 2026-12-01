"""实验9独立检查器：按 2.1 的质量目标检查一次生成的计划。

检查器只读取评测用例和生成结果，不调用生成器或 validator 的内部函数，
避免“用被测逻辑检查自己”。检查项按质量目标编号：
  G1 结构完整与任务标题可执行
  G2 业务硬约束（窗口、每天时长、覆盖、优先级、任务时长、规模、总预算）
  G3 不可行时说明取舍并优先最薄弱点
  G5 任务数量适度（不超过知识点数×1.5）
  G6 每天负荷留缓冲（可行时不超过可用时间80%）
G4（无效输入提示）、G7（可追溯）、G8（集成可靠性）由评测脚本在接口层检查。
"""

from datetime import date

from app.planning import config

# 任务标题里应出现的具体动作词；只有“复习X”这类标题不算可执行
ACTION_WORDS = (
    "梳理", "练习", "复盘", "模拟", "总结", "推导", "背诵", "阅读", "听力", "写作",
    "翻译", "记忆", "计算", "整理", "回顾", "错题", "限时", "默写", "证明", "画图",
    "编程", "代码", "实验", "讨论", "讲解", "自测", "刷题", "做", "复习", "巩固",
    "归纳", "完成", "分析", "比较", "精听", "跟读", "朗读", "听", "读", "写", "译",
    "背", "练", "算", "画", "查", "记", "列", "默", "复述", "练习", "应用", "解决",
)
GENERIC_TITLES = ("复习", "学习", "巩固", "看看", "做题", "练习")


def window_days(case: dict) -> list[date]:
    start = date.fromisoformat(case["input"]["start_date"])
    exam = date.fromisoformat(case["input"]["exam_date"])
    days: list[date] = []
    cursor = start
    while cursor < exam and len(days) < config.MAX_PLAN_DAYS:
        days.append(cursor)
        cursor = date.fromordinal(cursor.toordinal() + 1)
    return days


def is_feasible(case: dict) -> bool:
    days = window_days(case)
    points = case["input"]["points"]
    minutes = int(case["input"]["available_minutes"] or 0)
    return (len(points) * config.MIN_PER_POINT_MINUTES <= len(days) * minutes
            and len(points) <= len(days) * config.MAX_TASKS_PER_DAY)


def recommended_tasks(case: dict) -> int:
    """G5：总任务数上限为知识点数的 1.5 倍（向下取整，至少 1 个）。"""
    return max(1, int(len(case["input"]["points"]) * 1.5))


def daily_buffer(case: dict) -> int:
    """G6：可行场景下每天任务总时长上限为可用时间的 80%。"""
    return int(int(case["input"]["available_minutes"]) * 0.8)


def _entry(goal: str, passed, detail: str = "") -> dict:
    return {"goal": goal, "passed": passed, "detail": detail}


def check_generate(case: dict, tasks: list[dict], summary: str = "", notes: str = "") -> dict:
    """检查一次生成结果；返回逐项检查、失败项和质量统计。"""
    points = case["input"]["points"]
    names = [point["name"] for point in points]
    mastery = {point["name"]: point["mastery"] for point in points}
    available = int(case["input"]["available_minutes"])
    days = window_days(case)
    feasible = is_feasible(case)
    checks: dict[str, dict] = {}
    issues: list[str] = []

    def add(code: str, goal: str, passed, detail: str = "") -> None:
        checks[code] = _entry(goal, passed, detail)
        if passed is False:
            issues.append(code)

    if not tasks:
        add("schema", "G1", False, "没有任务")
        return {"passed": False, "checks": checks, "issues": issues,
                "stats": {"task_count": 0, "total_minutes": 0, "coverage_rate": 0,
                          "max_daily_minutes": 0, "density_limit": recommended_tasks(case),
                          "buffer_minutes": daily_buffer(case) if feasible else None}}

    # ---------- G1 结构与标题 ----------
    schema_problems, title_problems, reason_problems = [], [], []
    parsed: list[dict] = []
    for index, task in enumerate(tasks, start=1):
        point = str(task.get("point", "")).strip()
        title = str(task.get("title", "")).strip()
        reason = str(task.get("reason", "")).strip()
        text_date = str(task.get("date", "")).strip()
        minutes = task.get("minutes")
        if point not in names:
            schema_problems.append(f"第{index}条知识点“{point}”不在输入中")
        if not title:
            schema_problems.append(f"第{index}条缺少任务名称")
        try:
            task_date = date.fromisoformat(text_date)
        except ValueError:
            schema_problems.append(f"第{index}条日期格式错误")
            task_date = None
        if not isinstance(minutes, int) or isinstance(minutes, bool):
            schema_problems.append(f"第{index}条时长不是整数")
        if not reason:
            reason_problems.append(f"第{index}条缺少理由")
        elif len(reason) > 60:
            reason_problems.append(f"第{index}条理由{len(reason)}字，超过60字")
        parsed.append({"point": point, "title": title, "reason": reason,
                       "date": task_date, "minutes": minutes})
        # 标题：4—50 字、含具体动作词、不能只是“复习+知识点名称”
        stripped = title.replace(" ", "")
        has_action = any(word in stripped for word in ACTION_WORDS)
        generic = (stripped in {f"复习{point}", f"巩固{point}", f"学习{point}"}
                   or (len(stripped) <= 5 and stripped.startswith(GENERIC_TITLES)))
        if not (4 <= len(title) <= 50):
            title_problems.append(f"第{index}条标题{len(title)}字，应在4—50字")
        elif not has_action or generic:
            title_problems.append(f"第{index}条标题“{title}”缺少具体动作")
    add("schema", "G1", not schema_problems, "；".join(schema_problems) or "字段完整")
    add("title_quality", "G1", not title_problems,
        "；".join(title_problems) or "标题均写明具体动作与内容")
    add("summary_text", "G1", bool(summary.strip()) and len(summary) <= 120,
        f"{len(summary)}字" + ("" if summary.strip() else "（空）"))
    add("reason_text", "G1", not reason_problems, "；".join(reason_problems) or "理由齐全且不超过60字")

    # ---------- G2 硬约束 ----------
    index_of = {day: index for index, day in enumerate(days)}
    exam = date.fromisoformat(case["input"]["exam_date"])
    out_of_window = [f"第{i + 1}条{t['date']}" for i, t in enumerate(parsed)
                     if t["date"] is None or t["date"] >= exam or t["date"] not in index_of]
    add("date", "G2", not out_of_window,
        "；".join(out_of_window) or f"{days[0]} 至 {days[-1]}")

    daily_minutes: dict[date, int] = {}
    daily_tasks: dict[date, int] = {}
    for task in parsed:
        if task["date"] is not None and isinstance(task["minutes"], int):
            daily_minutes[task["date"]] = daily_minutes.get(task["date"], 0) + task["minutes"]
            daily_tasks[task["date"]] = daily_tasks.get(task["date"], 0) + 1
    overload = [f"{day} 共 {minutes} 分钟" for day, minutes in daily_minutes.items()
                if minutes > available]
    add("daily_cap", "G2", not overload, "；".join(overload) or f"每天不超过 {available} 分钟")

    covered = {task["point"] for task in parsed if task["point"] in names}
    coverage_rate = round(len(covered) / len(names), 3) if names else 0
    if feasible:
        missing = [name for name in names if name not in covered]
        add("coverage", "G2", not missing,
            "缺少：" + "、".join(missing) if missing else f"覆盖 {len(covered)}/{len(names)}")
    else:
        add("coverage", "G2", None, f"窗口不足，不要求全覆盖（覆盖 {len(covered)}/{len(names)}）")

    weak = [name for name in names if mastery[name] < 60]
    strong = [name for name in names if mastery[name] >= 60]
    if feasible and weak and strong:
        weak_dates = [index_of[t["date"]] for t in parsed if t["point"] in weak and t["date"] in index_of]
        strong_dates = [index_of[t["date"]] for t in parsed if t["point"] in strong and t["date"] in index_of]
        if weak_dates and strong_dates:
            weak_mean = sum(weak_dates) / len(weak_dates)
            strong_mean = sum(strong_dates) / len(strong_dates)
            add("priority", "G2", weak_mean <= strong_mean + 0.5,
                f"薄弱点平均第 {weak_mean:.1f} 天，高掌握度平均第 {strong_mean:.1f} 天")
        else:
            add("priority", "G2", None, "缺少薄弱点或高掌握度任务，无法比较")
    elif not feasible:
        weakest = min(names, key=lambda name: mastery[name]) if names else None
        weakest_dates = [t["date"] for t in parsed if t["point"] == weakest and t["date"] is not None]
        all_dates = sorted(t["date"] for t in parsed if t["date"] is not None)
        if weakest and weakest_dates and all_dates:
            median = all_dates[len(all_dates) // 2]
            add("priority", "G2", min(weakest_dates) <= median,
                f"最薄弱点“{weakest}”首次安排 {min(weakest_dates)}，任务中位日期 {median}")
        else:
            add("priority", "G2", False, f"未安排最薄弱点“{weakest}”")
    else:
        add("priority", "G2", None, "没有同时存在薄弱点和高掌握度点，不适用")

    bad_minutes = [f"第{i + 1}条 {t['minutes']} 分钟" for i, t in enumerate(parsed)
                   if not isinstance(t["minutes"], int)
                   or not (config.MIN_TASK_MINUTES <= t["minutes"] <= config.MAX_TASK_MINUTES)]
    add("minutes", "G2", not bad_minutes,
        "；".join(bad_minutes) or f"{config.MIN_TASK_MINUTES}—{config.MAX_TASK_MINUTES} 分钟")

    max_tasks = min(config.MAX_TASKS, max(1, len(names) * config.MAX_TASKS_PER_POINT))
    add("max_tasks", "G2", len(parsed) <= max_tasks,
        f"任务数 {len(parsed)}，上限 {max_tasks}")

    total_minutes = sum(t["minutes"] for t in parsed if isinstance(t["minutes"], int))
    budget = len(days) * available
    add("capacity", "G2", total_minutes <= budget, f"总 {total_minutes} 分钟，预算 {budget} 分钟")

    # ---------- G3 不可行时的损失说明 ----------
    if not feasible:
        keywords = ("不足", "无法", "优先", "取舍", "时间", "至少", "覆盖")
        noted = bool(notes.strip()) and any(word in notes for word in keywords)
        add("notes", "G3", noted, "notes=" + (notes[:80] or "（空）"))
    else:
        add("notes", "G3", None, "可覆盖全部知识点，不强制说明取舍")

    # ---------- G5 任务数量适度 ----------
    limit = recommended_tasks(case)
    add("task_density", "G5", len(parsed) <= limit,
        f"任务数 {len(parsed)}，建议上限 {limit}（知识点数×1.5）")

    # ---------- G6 每日缓冲 ----------
    if feasible:
        buffer = daily_buffer(case)
        over = [f"{day} 共 {minutes} 分钟" for day, minutes in daily_minutes.items()
                if minutes > buffer]
        add("daily_buffer", "G6", not over,
            "；".join(over) or f"每天不超过 {buffer} 分钟（可用时间80%）")
    else:
        add("daily_buffer", "G6", None, "窗口不足，优先保证覆盖薄弱点，不强制缓冲")

    applicable = [entry["passed"] for entry in checks.values() if entry["passed"] is not None]
    passed = bool(applicable) and all(applicable)
    return {
        "passed": passed,
        "checks": checks,
        "issues": issues,
        "stats": {
            "task_count": len(parsed),
            "total_minutes": total_minutes,
            "coverage_rate": coverage_rate,
            "max_daily_minutes": max(daily_minutes.values()) if daily_minutes else 0,
            "density_limit": limit,
            "buffer_minutes": daily_buffer(case) if feasible else None,
        },
    }


def summarize_goal_rates(records: list[dict]) -> dict:
    """按质量目标汇总检查通过率，供报告表格使用。"""
    goals: dict[str, dict] = {}
    for record in records:
        for entry in (record.get("checks") or {}).values():
            if entry.get("passed") is None:
                continue
            goal = entry["goal"]
            stat = goals.setdefault(goal, {"applicable": 0, "passed": 0})
            stat["applicable"] += 1
            stat["passed"] += 1 if entry["passed"] else 0
    return {goal: f"{stat['passed']}/{stat['applicable']}" for goal, stat in sorted(goals.items())}
