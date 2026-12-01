"""实验9评测支撑的离线测试：固定时钟、独立检查器与测试集完整性。

这些测试不调用模型，覆盖“检查规则本身是否正确”，避免评测脚本用被测逻辑
检查自己；真实模型调用与逐条结果保存在 reports/experiment9/runs/。
"""

import json
import pathlib
from datetime import date

from app import clock
from app.tools import exp9_checks

CASES_PATH = pathlib.Path(__file__).resolve().parents[1] / "eval" / "exp9_cases.jsonl"


def load_cases() -> list[dict]:
    with CASES_PATH.open(encoding="utf-8") as fp:
        return [json.loads(line) for line in fp if line.strip()]


def case_by_id(case_id: str) -> dict:
    return next(case for case in load_cases() if case["id"] == case_id)


def test_fixed_today(monkeypatch):
    monkeypatch.setenv("STUDYPILOT_FIXED_TODAY", "2026-11-24")
    assert clock.today() == date(2026, 11, 24)
    monkeypatch.delenv("STUDYPILOT_FIXED_TODAY")
    assert clock.today() == date.today()


def test_case_set_covers_required_categories():
    cases = load_cases()
    assert len(cases) >= 15
    assert len({case["id"] for case in cases}) == len(cases)
    categories = {case["category"] for case in cases}
    assert {"normal", "abnormal", "boundary"} <= categories
    assert {"generate", "reject", "harness"} <= {case["expect"]["mode"] for case in cases}
    assert len({case["base_date"] for case in cases}) == 1
    for case in cases:
        assert case["expect"]["mode"] in {"generate", "reject", "harness"}
        if case["expect"]["mode"] == "generate":
            assert case["expect"].get("checks")


def test_recommended_tasks_and_buffer():
    assert exp9_checks.recommended_tasks(case_by_id("N08")) == 1
    assert exp9_checks.recommended_tasks(case_by_id("N01")) == 6
    assert exp9_checks.recommended_tasks(case_by_id("N02")) == 4
    assert exp9_checks.daily_buffer(case_by_id("N06")) == 36
    assert exp9_checks.is_feasible(case_by_id("N01")) is True
    assert exp9_checks.is_feasible(case_by_id("B01")) is False


def _good_plan() -> list[dict]:
    """N01 的一个合规人工计划：4 个知识点各 1 个任务，每天 30 分钟。"""
    return [
        {"point": "软件测试", "title": "梳理黑盒白盒测试方法并做2道题", "date": "2026-11-24",
         "minutes": 30, "reason": "掌握度30%，优先安排"},
        {"point": "数据库设计", "title": "梳理ER模型与范式判断并做例题", "date": "2026-11-25",
         "minutes": 30, "reason": "掌握度38%，排在前面"},
        {"point": "软件架构", "title": "梳理分层架构与MVC风格差异", "date": "2026-11-26",
         "minutes": 30, "reason": "掌握度45%，随后巩固"},
        {"point": "需求分析", "title": "复习用例建模与需求规格要点", "date": "2026-11-27",
         "minutes": 30, "reason": "掌握度62%，保持记忆"},
    ]


def test_check_good_plan_passes():
    case = case_by_id("N01")
    result = exp9_checks.check_generate(case, _good_plan(), "先薄弱后巩固，每天30分钟", "")
    assert result["passed"] is True, result["issues"]
    assert result["stats"]["task_count"] == 4


def test_check_density_failure():
    case = case_by_id("N01")
    tasks = []
    for index, task in enumerate(_good_plan()):
        tasks.append(dict(task))
        tasks.append({**task, "title": task["title"] + "练习", "date": f"2026-11-{24 + index + 4:02d}"})
    result = exp9_checks.check_generate(case, tasks, "每天练习", "")
    assert result["passed"] is False
    assert "task_density" in result["issues"]


def test_check_daily_buffer_failure():
    case = case_by_id("N01")
    tasks = [dict(task, minutes=100) for task in _good_plan()]
    result = exp9_checks.check_generate(case, tasks, "每天100分钟", "")
    assert "daily_buffer" in result["issues"]
    assert "daily_cap" not in result["issues"]


def test_check_infeasible_requires_notes():
    case = case_by_id("B01")
    tasks = [
        {"point": "逻辑代数", "title": "梳理逻辑代数公式并做2道化简题", "date": "2026-11-24",
         "minutes": 40, "reason": "掌握度25%，最薄弱"},
        {"point": "门电路", "title": "梳理门电路符号并做2道分析题", "date": "2026-11-24",
         "minutes": 40, "reason": "掌握度35%，优先安排"},
        {"point": "组合逻辑", "title": "练习组合逻辑设计并复盘错题", "date": "2026-11-24",
         "minutes": 40, "reason": "掌握度45%，时间不足只安排三个点"},
    ]
    without_notes = exp9_checks.check_generate(case, tasks, "只安排三个点", "")
    assert "notes" in without_notes["issues"]
    with_notes = exp9_checks.check_generate(
        case, tasks, "只安排三个点", "时间不足，无法全部覆盖：优先安排最薄弱的知识点，其余需增加复习时间")
    assert "notes" not in with_notes["issues"]


def test_check_unknown_point_fails_schema():
    case = case_by_id("N01")
    tasks = _good_plan()
    tasks[0]["point"] = "综合复习"
    result = exp9_checks.check_generate(case, tasks, "计划", "")
    assert "schema" in result["issues"]
