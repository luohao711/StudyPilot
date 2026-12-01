"""实验9评测脚本：读取用例 → 通过集成接口执行 → 独立检查 → 保存逐条记录和汇总。

评测走真实软件路径：FastAPI TestClient → POST /api/plans/ai-jobs → 线程池后台执行
→ 生成器（Prompt、程序校验、有限修复、规则降级）→ 结果落库 → 轮询任务 → 确认保存。
脚本固定用例的 base_date（STUDYPILOT_FIXED_TODAY）并给每个用例建立独立临时数据库，
因此可以在同一测试集、同一判断规则下重跑基线、第一轮和第二轮。

用法（在 backend 目录执行，需先配置 DEEPSEEK_API_KEY）：
    source ../tmp/env.sh
    python3 -m app.tools.exp9_eval --tag baseline --versions v2
    python3 -m app.tools.exp9_eval --tag iter1 --versions v3
    python3 -m app.tools.exp9_eval --tag iter2 --versions v4
    python3 -m app.tools.exp9_eval --tag stability --versions v2,v4 \
        --repeats 3 --repeat-cases N01,B02,N08

产物：
    reports/experiment9/runs/exp9-eval-<version>-<tag>.jsonl   逐条执行记录
    reports/experiment9/runs/exp9-summary-<tag>.json            汇总与检查通过率
    reports/experiment9/runs/exp9-compare-<tag>.json            多版本逐用例对比
    reports/experiment9/runs/logs/<tag>/                        本次运行的运行日志与任务日志
"""

import argparse
import json
import os
import platform
import shutil
import statistics
import subprocess
import tempfile
import time
from datetime import datetime
from pathlib import Path

# 评测需要本地故障注入开关（默认关闭），必须在导入集成配置前设置
os.environ["AI_JOB_SIMULATION"] = "1"
os.environ.setdefault("PYTHONHASHSEED", "0")

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_DIR = BACKEND_DIR.parent
REPORTS_DIR = PROJECT_DIR / "reports" / "experiment9"

from fastapi.testclient import TestClient  # noqa: E402

from app.integration import config as job_config  # noqa: E402
from app.main import app  # noqa: E402
from app.planning import config as plan_config  # noqa: E402
from app.repository import course_repo, db, goal_repo, job_repo, knowledge_repo  # noqa: E402
from app.tools import exp9_checks  # noqa: E402

VERSION_LABELS = {
    "v2": "基线 v0.7（Prompt v2，实验8集成版本）",
    "v3": "第一轮 v0.8-a（Prompt v3）",
    "v4": "第二轮 v0.8-b（Prompt v4 + 程序校验与上下文）",
}
TERMINAL = ("succeeded", "failed", "canceled")


def now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def load_cases(path: Path) -> list[dict]:
    cases = []
    with path.open(encoding="utf-8") as fp:
        for line in fp:
            if line.strip():
                cases.append(json.loads(line))
    return cases


def load_scores(path: Path) -> dict:
    """读取人工评分（用例编号 -> 版本 -> {action, reason, note}）；文件不存在时返回空。"""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def merge_scores(records: list[dict], scores: dict) -> None:
    """把人工评分合并到逐条记录；人工评分只用于质量趋势，不改变自动判断的通过率。"""
    for row in records:
        human = (scores.get(row["case_id"]) or {}).get(row["version"])
        if human:
            row["human"] = human


def git_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=PROJECT_DIR,
                              capture_output=True, text=True, check=True).stdout.strip()
    except Exception:  # noqa: BLE001 - 评测信息允许缺失
        return "unknown"


def seed_case(case: dict) -> tuple[int, str]:
    """把用例写入独立临时数据库，返回课程编号和临时目录。"""
    tmpdir = tempfile.mkdtemp(prefix="studypilot-exp9-")
    db.DB_PATH = os.path.join(tmpdir, "studypilot.db")
    db.init_db()
    data = case["input"]
    course = course_repo.insert_course(data["course"], data.get("term", ""))
    if data.get("exam_date") and data.get("available_minutes"):
        goal_repo.save_goal(course["course_id"], data["exam_date"],
                            data["target_score"], data["available_minutes"])
    for point in data.get("points", []):
        knowledge_repo.insert_point(course["course_id"], point["name"], point["mastery"])
    return course["course_id"], tmpdir


def wait_job(client: TestClient, job_id: str, timeout: float = 240.0) -> tuple[dict, int]:
    """轮询任务直到终态；返回最后一次任务快照和轮询次数。"""
    deadline = time.time() + timeout
    polls = 0
    job: dict = {}
    while time.time() < deadline:
        resp = client.get(f"/api/plans/ai-jobs/{job_id}")
        if resp.status_code != 200:
            raise RuntimeError(f"查询任务失败：HTTP {resp.status_code} {resp.text[:120]}")
        job = resp.json()
        polls += 1
        if job["status"] in TERMINAL:
            return job, polls
        time.sleep(0.2)
    raise RuntimeError(f"任务 {job_id} 未在 {timeout} 秒内结束，最后状态 {job.get('status')}")


def read_events(path: Path, job_id: str) -> list[dict]:
    if not path.exists():
        return []
    events = []
    with path.open(encoding="utf-8") as fp:
        for line in fp:
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if record.get("job_id") == job_id:
                events.append(record)
    return events


def wait_for_event(path: Path, job_id: str, event_name: str, timeout: float = 180.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if any(item.get("event") == event_name for item in read_events(path, job_id)):
            return True
        time.sleep(0.3)
    return False


def log_contains(path: Path, token: str) -> bool:
    if not path.exists() or not token:
        return False
    with path.open(encoding="utf-8") as fp:
        return token in fp.read()


def base_record(case: dict, version: str, tag: str) -> dict:
    return {
        "tag": tag,
        "version": version,
        "case_id": case["id"],
        "case_category": case["category"],
        "case_title": case["title"],
        "expect_mode": case["expect"]["mode"],
        "base_date": case["base_date"],
        "input_snapshot": case["input"],
        "scored": False,
        "passed": None,
        "executed": True,
    }


def run_generate(client: TestClient, case: dict, version: str, tag: str,
                 log_dir: Path, course_id: int) -> dict:
    record = base_record(case, version, tag)
    record["course_id"] = course_id
    payload = {
        "course_id": course_id,
        "available_minutes": case["input"]["available_minutes"],
        "start_date": case["input"]["start_date"],
        "idempotency_key": f"exp9-{tag}-{case['id']}",
    }
    started = time.time()
    resp = client.post("/api/plans/ai-jobs", json=payload)
    record["submit_ms"] = int((time.time() - started) * 1000)
    if resp.status_code != 202:
        record.update({"http_status": resp.status_code, "status": "rejected",
                       "error": resp.json(), "passed": False, "scored": True,
                       "note": "任务未创建（接口返回错误）"})
        record["checks"] = {"create": {"goal": "G7", "passed": False,
                                       "detail": f"HTTP {resp.status_code} {resp.text[:120]}"}}
        return record
    created = resp.json()
    job_id = created["job_id"]
    record["job_id"] = job_id
    record["http_status"] = resp.status_code
    try:
        job, polls = wait_job(client, job_id)
    except RuntimeError as exc:
        record.update({"status": "timeout", "passed": False, "scored": True,
                       "note": str(exc)})
        return record
    total_ms = int((time.time() - started) * 1000)
    result = job.get("result") or {}
    tasks = result.get("tasks", [])
    summary = result.get("summary", "")
    notes = result.get("notes", "")
    checks = exp9_checks.check_generate(case, tasks, summary, notes)
    check_map = checks["checks"]
    check_map["trace"] = {
        "goal": "G7",
        "passed": log_contains(log_dir / "plan_ai_runs.jsonl", result.get("run_id", ""))
        and log_contains(log_dir / "ai_jobs.jsonl", job_id),
        "detail": f"run_id={result.get('run_id', '')} job_id={job_id}",
    }
    confirm_ok = None
    if job["status"] == "succeeded":
        confirm = client.post(f"/api/plans/ai-jobs/{job_id}/confirm", json={})
        confirm_ok = confirm.status_code == 200
        record["confirm"] = {"http_status": confirm.status_code,
                             "plan_id": (confirm.json() or {}).get("plan_id"),
                             "task_count": (confirm.json() or {}).get("task_count")}
        check_map["confirm"] = {
            "goal": "G7", "passed": confirm_ok,
            "detail": f"HTTP {confirm.status_code}，计划 {(confirm.json() or {}).get('plan_id')}，"
                      f"{len(tasks)} 个任务",
        }
    else:
        check_map["confirm"] = {"goal": "G7", "passed": False,
                                "detail": f"任务状态 {job['status']}，无法保存"}
    applicable = [entry["passed"] for entry in check_map.values() if entry["passed"] is not None]
    record.update({
        "status": job["status"],
        "run_id": result.get("run_id"),
        "trace": {"run_log": str(log_dir / "plan_ai_runs.jsonl"),
                  "job_log": str(log_dir / "ai_jobs.jsonl")},
        "result_status": result.get("status"),
        "generator": result.get("generator"),
        "prompt_version": result.get("prompt_version"),
        "error": job.get("error"),
        "tasks": tasks,
        "summary": summary,
        "notes": notes,
        "meta": result.get("meta") or {},
        "total_ms": total_ms,
        "polls": polls,
        "checks": check_map,
        "issues": checks["issues"] + [code for code, entry in check_map.items()
                                      if entry["passed"] is False and code not in checks["issues"]],
        "stats": checks["stats"],
        "passed": bool(applicable) and all(applicable),
        "scored": True,
        "human": None,
    })
    if result.get("fallback_reason"):
        record["fallback_reason"] = result["fallback_reason"]
    return record


def run_reject(client: TestClient, case: dict, version: str, tag: str,
               course_id: int) -> dict:
    record = base_record(case, version, tag)
    record["course_id"] = course_id
    resp = client.post("/api/plans/ai-jobs", json={
        "course_id": course_id,
        "available_minutes": case["input"]["available_minutes"],
        "start_date": case["input"]["start_date"],
    })
    body = {}
    try:
        body = resp.json()
    except ValueError:
        body = {}
    jobs = client.get("/api/plans/ai-jobs").json()
    expect = case["expect"]
    passed = (resp.status_code == expect["http_status"]
              and body.get("code") == expect["error_code"]
              and jobs.get("total", 0) == 0)
    record.update({
        "http_status": resp.status_code,
        "status": "rejected",
        "error": body,
        "job_created": jobs.get("total", 0),
        "checks": {
            "reject_code": {"goal": "G4", "passed": passed,
                            "detail": f"HTTP {resp.status_code}，code={body.get('code')}，"
                                      f"创建任务 {jobs.get('total', 0)} 个"},
        },
        "issues": [] if passed else ["reject_code"],
        "passed": passed,
        "scored": True,
        "meta": {"calls": 0, "total_tokens": 0, "cost_yuan": 0},
        "total_ms": 0,
    })
    return record


def run_harness(client: TestClient, case: dict, version: str, tag: str,
                log_dir: Path, course_id: int) -> dict:
    record = base_record(case, version, tag)
    record["course_id"] = course_id
    action = case["expect"]["action"]
    job_log = log_dir / "ai_jobs.jsonl"
    observations: dict = {}
    checks: dict[str, dict] = {}
    passed = False
    harness_started = time.time()
    try:
        if action == "timeout_retry":
            resp = client.post("/api/plans/ai-jobs", json={"course_id": course_id,
                                                           "simulate": "timeout"})
            job1, _ = wait_job(client, resp.json()["job_id"])
            observations["failed_status"] = job1["status"]
            observations["failed_code"] = (job1.get("error") or {}).get("code")
            checks["failed_with_timeout"] = {
                "goal": "G8", "passed": job1["status"] == "failed"
                and observations["failed_code"] == case["expect"]["error_code"],
                "detail": f"{job1['status']} / {observations['failed_code']}"}
            retry = client.post(f"/api/plans/ai-jobs/{job1['job_id']}/retry")
            observations["retry_http"] = retry.status_code
            job2, _ = wait_job(client, retry.json()["job_id"])
            observations["retry_status"] = job2["status"]
            observations["retry_tasks"] = len((job2.get("result") or {}).get("tasks", []))
            checks["retry_succeeded"] = {
                "goal": "G8", "passed": job2["status"] == "succeeded"
                and observations["retry_tasks"] > 0,
                "detail": f"{job2['status']}，{observations['retry_tasks']} 个任务"}
            record["meta"] = (job2.get("result") or {}).get("meta") or {}
        elif action == "error":
            resp = client.post("/api/plans/ai-jobs", json={"course_id": course_id,
                                                           "simulate": "error"})
            job, _ = wait_job(client, resp.json()["job_id"])
            code = (job.get("error") or {}).get("code")
            observations.update({"status": job["status"], "code": code})
            checks["failed_terminal"] = {
                "goal": "G8", "passed": job["status"] == "failed"
                and code == case["expect"]["error_code"],
                "detail": f"{job['status']} / {code}"}
            record["meta"] = {"calls": 0, "total_tokens": 0, "cost_yuan": 0}
        elif action == "idempotent":
            key = f"exp9-idem-{tag}-{case['id']}"
            first = client.post("/api/plans/ai-jobs", json={"course_id": course_id,
                                                             "idempotency_key": key}).json()
            second = client.post("/api/plans/ai-jobs", json={"course_id": course_id,
                                                              "idempotency_key": key}).json()
            job, _ = wait_job(client, first["job_id"])
            events = read_events(job_log, first["job_id"])
            created = sum(1 for item in events if item.get("event") == "job_created")
            jobs = client.get("/api/plans/ai-jobs").json()
            observations.update({"first_job": first["job_id"], "second_job": second["job_id"],
                                 "deduplicated": second.get("deduplicated"),
                                 "job_created_events": created, "job_total": jobs.get("total", 0),
                                 "status": job["status"]})
            checks["same_job"] = {"goal": "G8",
                                  "passed": first["job_id"] == second["job_id"],
                                  "detail": f"{first['job_id']} / {second['job_id']}"}
            checks["deduplicated"] = {"goal": "G8", "passed": bool(second.get("deduplicated")),
                                      "detail": f"deduplicated={second.get('deduplicated')}"}
            checks["one_model_call"] = {
                "goal": "G8", "passed": created == 1 and jobs.get("total", 0) == 1
                and job["status"] == "succeeded",
                "detail": f"job_created={created}，任务总数={jobs.get('total', 0)}，"
                          f"状态={job['status']}"}
            record["meta"] = (job.get("result") or {}).get("meta") or {}
        elif action == "slow_cancel":
            resp = client.post("/api/plans/ai-jobs", json={"course_id": course_id,
                                                           "simulate": "slow"})
            job_id = resp.json()["job_id"]
            time.sleep(0.3)
            cancel = client.post(f"/api/plans/ai-jobs/{job_id}/cancel").json()
            observations["cancel_status"] = cancel["status"]
            time.sleep(max(2.5, job_config.SIMULATION_DELAY_SECONDS + 0.5))
            discarded = wait_for_event(job_log, job_id, "late_result_discarded", timeout=180)
            final = client.get(f"/api/plans/ai-jobs/{job_id}").json()
            observations.update({"discarded_event": discarded, "final_status": final["status"],
                                 "has_result": final.get("result") is not None})
            checks["canceled"] = {"goal": "G8", "passed": cancel["status"] == "canceled",
                                  "detail": cancel["status"]}
            checks["late_result_discarded"] = {
                "goal": "G8", "passed": discarded and final["status"] == "canceled"
                and final.get("result") is None,
                "detail": f"discarded={discarded}，最终状态={final['status']}"}
        elif action == "persist_confirm":
            resp = client.post("/api/plans/ai-jobs", json={"course_id": course_id})
            job_id = resp.json()["job_id"]
            job, _ = wait_job(client, job_id)
            first = client.get(f"/api/plans/ai-jobs/{job_id}").json()
            second = client.get(f"/api/plans/ai-jobs/{job_id}").json()
            same = first.get("result") == second.get("result") and first["status"] == "succeeded"
            confirm1 = client.post(f"/api/plans/ai-jobs/{job_id}/confirm", json={}).json()
            confirm2 = client.post(f"/api/plans/ai-jobs/{job_id}/confirm", json={}).json()
            tasks = len((first.get("result") or {}).get("tasks", []))
            confirm_ok = (confirm1.get("plan_id") == confirm2.get("plan_id")
                          and confirm2.get("duplicate") is True
                          and confirm1.get("task_count") == tasks)
            observations.update({"persist_same": same, "plan_id": confirm1.get("plan_id"),
                                 "duplicate": confirm2.get("duplicate"),
                                 "task_count": confirm1.get("task_count")})
            checks["result_persisted"] = {"goal": "G7", "passed": same,
                                          "detail": f"两次查询结果一致={same}"}
            checks["confirm_idempotent"] = {
                "goal": "G8", "passed": confirm_ok,
                "detail": f"plan_id={confirm1.get('plan_id')}，duplicate={confirm2.get('duplicate')}"}
            record["meta"] = (first.get("result") or {}).get("meta") or {}
        else:
            raise RuntimeError(f"未知的可靠性用例动作：{action}")
        applicable = [entry["passed"] for entry in checks.values() if entry["passed"] is not None]
        passed = bool(applicable) and all(applicable)
    except Exception as exc:  # noqa: BLE001 - 单条用例失败不能中断整轮评测
        record["note"] = f"执行异常：{exc.__class__.__name__}: {exc}"
        passed = False
        checks["exception"] = {"goal": "G8", "passed": False, "detail": str(exc)[:160]}
    record.update({
        "action": action,
        "status": "harness",
        "observations": observations,
        "checks": checks,
        "issues": [code for code, entry in checks.items() if entry["passed"] is False],
        "passed": passed,
        "scored": True,
        "total_ms": int((time.time() - harness_started) * 1000),
    })
    return record


def run_case(case: dict, version: str, tag: str, log_dir: Path, repeat: int = 0) -> dict:
    plan_config.PROMPT_VERSION = version
    os.environ["STUDYPILOT_FIXED_TODAY"] = case["base_date"]
    course_id, tmpdir = seed_case(case)
    record: dict = {}
    try:
        with TestClient(app) as client:
            if case["expect"]["mode"] == "generate":
                record = run_generate(client, case, version, tag, log_dir, course_id)
            elif case["expect"]["mode"] == "reject":
                record = run_reject(client, case, version, tag, course_id)
            else:
                record = run_harness(client, case, version, tag, log_dir, course_id)
    except Exception as exc:  # noqa: BLE001
        record = base_record(case, version, tag)
        record.update({"status": "error", "passed": False, "scored": False, "executed": False,
                       "note": f"未执行：{exc.__class__.__name__}: {exc}"})
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
    record["course_id"] = course_id
    record["repeat"] = repeat
    record["time"] = now()
    return record


def summarize(records: list[dict], versions: list[str]) -> dict:
    summary: dict = {}
    for version in versions:
        rows = [row for row in records if row["version"] == version]
        executed = [row for row in rows if row.get("scored")]
        passed = [row for row in executed if row.get("passed")]
        generate = [row for row in executed if row["expect_mode"] == "generate"]
        generate_success = [row for row in generate if row["status"] == "succeeded"]
        latencies_all = [row["total_ms"] for row in generate if row.get("total_ms")]
        latencies_success = [row["total_ms"] for row in generate_success]
        model_latencies = [float((row.get("meta") or {}).get("latency_ms", 0))
                           for row in generate_success]
        goals: dict[str, dict] = {}
        codes: dict[str, dict] = {}
        for row in executed:
            for code, entry in (row.get("checks") or {}).items():
                if entry.get("passed") is None:
                    continue
                for bucket, key in ((goals, entry.get("goal", "?")), (codes, code)):
                    stat = bucket.setdefault(key, {"applicable": 0, "passed": 0})
                    stat["applicable"] += 1
                    stat["passed"] += 1 if entry["passed"] else 0
        human_action = [row["human"]["action"] for row in rows
                        if row.get("human") and row["human"].get("action") is not None]
        human_reason = [row["human"]["reason"] for row in rows
                        if row.get("human") and row["human"].get("reason") is not None]
        result_status = {}
        for row in generate:
            key = row.get("result_status") or row.get("status")
            result_status[key] = result_status.get(key, 0) + 1
        summary[version] = {
            "label": VERSION_LABELS.get(version, version),
            "cases": len(rows),
            "executed": len(executed),
            "scored_total": len(executed),
            "passed": len(passed),
            "pass_rate": round(len(passed) / len(executed), 4) if executed else 0,
            "generate_cases": len(generate),
            "generate_passed": sum(1 for row in generate if row.get("passed")),
            "reject_cases": sum(1 for row in executed if row["expect_mode"] == "reject"),
            "reject_passed": sum(1 for row in executed if row["expect_mode"] == "reject"
                                 and row.get("passed")),
            "harness_cases": sum(1 for row in executed if row["expect_mode"] == "harness"),
            "harness_passed": sum(1 for row in executed if row["expect_mode"] == "harness"
                                  and row.get("passed")),
            "avg_latency_ms_all_generate": round(statistics.mean(latencies_all), 0)
            if latencies_all else 0,
            "avg_latency_ms_generate_success": round(statistics.mean(latencies_success), 0)
            if latencies_success else 0,
            "avg_model_latency_ms": round(statistics.mean(model_latencies), 0)
            if model_latencies else 0,
            "total_calls": sum(int((row.get("meta") or {}).get("calls", 0)) for row in rows),
            "total_tokens": sum(int((row.get("meta") or {}).get("total_tokens", 0)) for row in rows),
            "total_cost_yuan": round(sum(float((row.get("meta") or {}).get("cost_yuan", 0))
                                         for row in rows), 6),
            "result_status": result_status,
            "fallback_cases": [row["case_id"] for row in generate
                               if row.get("result_status") == "fallback"],
            "goal_rates": {goal: f"{stat['passed']}/{stat['applicable']}"
                           for goal, stat in sorted(goals.items())},
            "check_rates": {code: f"{stat['passed']}/{stat['applicable']}"
                            for code, stat in sorted(codes.items())},
            "avg_human_action": round(statistics.mean(human_action), 2) if human_action else None,
            "avg_human_reason": round(statistics.mean(human_reason), 2) if human_reason else None,
            "failed_cases": [
                {"case_id": row["case_id"], "category": row["case_category"],
                 "issues": row.get("issues", []), "status": row.get("status"),
                 "error": (row.get("error") or {}).get("code") if isinstance(row.get("error"), dict) else None}
                for row in executed if not row.get("passed")
            ],
            "not_executed": [row["case_id"] for row in rows if not row.get("scored")],
        }
    return summary


def compare_table(records: list[dict], cases: list[dict], versions: list[str]) -> dict:
    rows = []
    for case in cases:
        cells = {}
        for version in versions:
            match = [row for row in records if row["case_id"] == case["id"]
                     and row["version"] == version]
            if not match:
                cells[version] = "未执行"
                continue
            row = match[0]
            if not row.get("scored"):
                cells[version] = "未执行"
            elif row.get("passed"):
                cells[version] = "通过"
            else:
                cells[version] = "失败(" + ",".join(row.get("issues", [])[:3]) + ")"
        rows.append({"case_id": case["id"], "category": case["category"],
                     "title": case["title"], **cells})
    return {"versions": versions, "rows": rows}


def print_table(records: list[dict], cases: list[dict], versions: list[str]) -> None:
    print()
    print("=" * 108)
    print(f"{'用例':<6}{'类别':<14}" + "".join(f"{'v' + version[1:]:<18}" for version in versions))
    print("-" * 108)
    for case in cases:
        line = f"{case['id']:<6}{case['category']:<14}"
        for version in versions:
            match = [row for row in records if row["case_id"] == case["id"]
                     and row["version"] == version]
            if not match or not match[0].get("scored"):
                cell = "未执行"
            elif match[0].get("passed"):
                cell = "通过"
            else:
                cell = "失败"
            line += f"{cell:<18}"
        print(line)
    print("=" * 108)


def print_summary(summary: dict) -> None:
    print()
    print("=" * 112)
    print(f"{'版本':<44}{'通过':>8}{'通过率':>9}{'生成通过':>9}{'平均耗时':>11}"
          f"{'调用':>6}{'tokens':>9}{'费用(元)':>9}")
    print("-" * 112)
    for version, item in summary.items():
        print(f"{item['label']:<44}{item['passed']:>4}/{item['scored_total']:<3}"
              f"{item['pass_rate'] * 100:>8.1f}%{item['generate_passed']:>5}/{item['generate_cases']:<3}"
              f"{item['avg_latency_ms_all_generate']:>9.0f}ms{item['total_calls']:>6}"
              f"{item['total_tokens']:>9}{item['total_cost_yuan']:>9.4f}")
    print("=" * 112)
    for version, item in summary.items():
        print(f"v{version[1:]} 质量目标通过率：" + "  ".join(
            f"{goal} {rate}" for goal, rate in item["goal_rates"].items()))
        print(f"v{version[1:]} 检查项通过率：" + "  ".join(
            f"{code} {rate}" for code, rate in item["check_rates"].items()))
        if item["failed_cases"]:
            print(f"v{version[1:]} 失败用例：" + "；".join(
                f"{row['case_id']}({','.join(row['issues']) or row['status']})"
                for row in item["failed_cases"]))
        print()


def main() -> int:
    parser = argparse.ArgumentParser(description="实验9 Harness 可靠性与迭代优化评测")
    parser.add_argument("--cases", default=str(BACKEND_DIR / "eval" / "exp9_cases.jsonl"))
    parser.add_argument("--versions", default="v2", help="逗号分隔：v2,v3,v4")
    parser.add_argument("--tag", default="baseline", help="轮次标签，用于输出文件名")
    parser.add_argument("--out-dir", default=str(REPORTS_DIR / "runs"))
    parser.add_argument("--only", default="", help="只运行指定用例，逗号分隔")
    parser.add_argument("--repeats", type=int, default=0, help="重复运行次数（稳定性检查）")
    parser.add_argument("--repeat-cases", default="", help="重复运行的关键用例，逗号分隔")
    parser.add_argument("--scores", default=str(REPORTS_DIR / "human_scores.json"),
                        help="人工评分文件（用例编号 -> 版本 -> action/reason/note）")
    parser.add_argument("--scores-only", action="store_true",
                        help="不重新调用模型，只合并人工评分并重算汇总")
    args = parser.parse_args()

    versions = [item.strip() for item in args.versions.split(",") if item.strip()]
    cases = load_cases(Path(args.cases))
    if args.only:
        wanted = {item.strip() for item in args.only.split(",")}
        cases = [case for case in cases if case["id"] in wanted]
    if args.repeats:
        wanted = {item.strip() for item in args.repeat_cases.split(",") if item.strip()}
        repeat_cases = [case for case in cases if case["id"] in wanted]
        if not repeat_cases:
            print("--repeats 需要同时给出 --repeat-cases")
            return 2
    else:
        repeat_cases = []

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    scores = load_scores(Path(args.scores))
    log_dir = out_dir / "logs" / args.tag
    log_dir.mkdir(parents=True, exist_ok=True)
    plan_config.RUN_LOG_PATH = log_dir / "plan_ai_runs.jsonl"
    job_config.JOB_LOG_PATH = log_dir / "ai_jobs.jsonl"

    meta = {
        "tag": args.tag,
        "started_at": now(),
        "commit": git_commit(),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "model": plan_config.MODEL,
        "temperature": plan_config.TEMPERATURE,
        "max_tokens": plan_config.MAX_TOKENS,
        "timeout_seconds": plan_config.TIMEOUT,
        "max_repair": plan_config.MAX_REPAIR,
        "simulation_enabled": job_config.SIMULATION_ENABLED,
        "cases": len(cases),
        "versions": versions,
        "base_dates": sorted({case["base_date"] for case in cases}),
        "logs": str(log_dir),
    }
    print(json.dumps(meta, ensure_ascii=False, indent=2))

    if args.scores_only:
        # 只合并人工评分时保留原始运行元数据（Commit、开始/结束时间），不被当前工作区覆盖
        summary_path = out_dir / f"exp9-summary-{args.tag}.json"
        if summary_path.exists():
            try:
                meta = json.loads(summary_path.read_text(encoding="utf-8")).get("meta", meta)
            except json.JSONDecodeError:
                pass
        records = []
        for version in versions:
            path = out_dir / f"exp9-eval-{version}-{args.tag}.jsonl"
            if not path.exists():
                print(f"缺少明细文件：{path}")
                return 2
            with path.open(encoding="utf-8") as fp:
                version_records = [json.loads(line) for line in fp if line.strip()]
            merge_scores(version_records, scores)
            records.extend(version_records)
        summary = summarize(records, versions)
        compare = compare_table(records, cases, versions)
        summary_path = out_dir / f"exp9-summary-{args.tag}.json"
        summary_path.write_text(json.dumps({"meta": meta, "summary": summary, "compare": compare},
                                           ensure_ascii=False, indent=2), encoding="utf-8")
        print_summary(summary)
        print(f"已合并人工评分并重算汇总：{summary_path}")
        return 0

    records: list[dict] = []
    if repeat_cases:
        for version in versions:
            for repeat in range(1, args.repeats + 1):
                for case in repeat_cases:
                    record = run_case(case, version, args.tag, log_dir, repeat=repeat)
                    records.append(record)
                    mark = "通过" if record.get("passed") else "失败"
                    print(f"[{version}][第{repeat}次] {record['case_id']} {mark} "
                          f"{record.get('total_ms', 0)}ms", flush=True)
        path = out_dir / f"exp9-repeats-{args.tag}.jsonl"
        with path.open("w", encoding="utf-8") as fp:
            for record in records:
                fp.write(json.dumps(record, ensure_ascii=False) + "\n")
        merge_scores(records, scores)
        summary = summarize(records, versions)
        summary_path = out_dir / f"exp9-summary-{args.tag}.json"
        summary_path.write_text(json.dumps({"meta": meta, "summary": summary},
                                           ensure_ascii=False, indent=2), encoding="utf-8")
        print_summary(summary)
        print(f"重复运行明细：{path}")
        return 0

    for version in versions:
        version_records = []
        for case in cases:
            record = run_case(case, version, args.tag, log_dir)
            version_records.append(record)
            mark = "通过" if record.get("passed") else ("未执行" if not record.get("scored") else "失败")
            detail = ""
            if record.get("status") == "fallback":
                detail = "(规则降级)"
            if record.get("issues") and not record.get("passed"):
                detail = "(" + ",".join(record["issues"][:3]) + ")"
            print(f"[{version}] {record['case_id']} {record['case_category']:<12} {mark} "
                  f"{record.get('total_ms', 0)}ms {detail}", flush=True)
        path = out_dir / f"exp9-eval-{version}-{args.tag}.jsonl"
        with path.open("w", encoding="utf-8") as fp:
            for record in version_records:
                fp.write(json.dumps(record, ensure_ascii=False) + "\n")
        records.extend(version_records)

    meta["finished_at"] = now()
    merge_scores(records, scores)
    summary = summarize(records, versions)
    compare = compare_table(records, cases, versions)
    summary_path = out_dir / f"exp9-summary-{args.tag}.json"
    summary_path.write_text(json.dumps({"meta": meta, "summary": summary, "compare": compare},
                                       ensure_ascii=False, indent=2), encoding="utf-8")
    compare_path = out_dir / f"exp9-compare-{args.tag}.json"
    compare_path.write_text(json.dumps(compare, ensure_ascii=False, indent=2), encoding="utf-8")
    print_table(records, cases, versions)
    print_summary(summary)
    print(f"明细：{out_dir}/exp9-eval-<version>-{args.tag}.jsonl")
    print(f"汇总：{summary_path}")
    print(f"对比：{compare_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
