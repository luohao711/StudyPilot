"""按用例编号查看实验9评测的完整 Trace。

从逐条评测记录出发，打印任务编号、生成运行编号、关键结果与检查，再按编号读取
任务日志（ai_jobs.jsonl）和生成日志（plan_ai_runs.jsonl），展示模型调用、程序
校验、修复、降级和任务状态变化的完整过程。

用法（在 backend 目录执行）：
    python3 -m app.tools.exp9_trace --tag baseline --version v2 --case N01
    python3 -m app.tools.exp9_trace --tag iter2 --version v4 --case B04
"""

import argparse
import json
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_DIR = BACKEND_DIR.parent
RUNS_DIR = PROJECT_DIR / "reports" / "experiment9" / "runs"


def load_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows = []
    with path.open(encoding="utf-8") as fp:
        for line in fp:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


def find_record(tag: str, version: str, case_id: str) -> dict:
    path = RUNS_DIR / f"exp9-eval-{version}-{tag}.jsonl"
    for row in load_jsonl(path):
        if row["case_id"] == case_id:
            return row
    raise SystemExit(f"未找到用例 {case_id}（{path}）")


def print_record(row: dict) -> None:
    print(f"用例 {row['case_id']}（{row['case_category']}）：{row['case_title']}")
    print(f"  版本 {row['version']}  标签 {row['tag']}  基准日期 {row['base_date']}")
    print(f"  任务状态 {row.get('status')}  生成方式 {row.get('generator')}  "
          f"结果 {row.get('result_status')}  是否通过 {row.get('passed')}")
    print(f"  job_id {row.get('job_id')}  run_id {row.get('run_id')}  "
          f"耗时 {row.get('total_ms')}ms  调用 {row.get('meta', {}).get('calls')} 次  "
          f"tokens {row.get('meta', {}).get('total_tokens')}")
    if row.get("error"):
        print(f"  错误 {row['error']}")
    if row.get("stats"):
        print(f"  质量统计 {json.dumps(row['stats'], ensure_ascii=False)}")
    for code, entry in (row.get("checks") or {}).items():
        mark = "通过" if entry.get("passed") else ("不适用" if entry.get("passed") is None else "失败")
        print(f"  [{entry.get('goal')}] {code:<16} {mark}  {entry.get('detail', '')[:100]}")
    if row.get("human"):
        print(f"  人工评分 {json.dumps(row['human'], ensure_ascii=False)}")
    print()


def main() -> int:
    parser = argparse.ArgumentParser(description="实验9 用例 Trace 查看")
    parser.add_argument("--tag", default="baseline")
    parser.add_argument("--version", default="v2")
    parser.add_argument("--case", required=True)
    args = parser.parse_args()

    row = find_record(args.tag, args.version, args.case)
    print_record(row)

    job_id = row.get("job_id")
    job_log = Path(row.get("trace", {}).get("job_log", ""))
    run_log = Path(row.get("trace", {}).get("run_log", ""))
    run_id = row.get("run_id")

    print("—— 任务日志（ai_jobs.jsonl）——")
    for event in load_jsonl(job_log):
        if event.get("job_id") == job_id:
            fields = {key: value for key, value in event.items() if key not in ("time", "job_id", "event")}
            print(f"  {event.get('time') or event.get('ts')} {event.get('event'):<24} "
                  f"{json.dumps(fields, ensure_ascii=False)}")

    print("\n—— 生成日志（plan_ai_runs.jsonl）——")
    for event in load_jsonl(run_log):
        if event.get("run_id") == run_id:
            fields = {key: value for key, value in event.items() if key not in ("time", "run_id", "event")}
            print(f"  {event.get('time') or event.get('ts')} {event.get('event'):<16} "
                  f"{json.dumps(fields, ensure_ascii=False)[:300]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
