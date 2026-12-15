"""安全配置、依赖版本与密钥泄露扫描工具（实验10 / 2.5）。"""

from __future__ import annotations

import importlib.metadata
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from app.integration import config as job_config
from app.logging_conf import log
from app.planning import config as plan_config
from app.service import llm_client

ROOT_DIR = Path(__file__).resolve().parents[3]
BACKEND_DIR = ROOT_DIR / "backend"
WEB_DIR = ROOT_DIR / "web"

SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("api_key_sk", re.compile(r"sk-[A-Za-z0-9]{20,}")),
    ("github_pat", re.compile(r"github_pat_[A-Za-z0-9_]{20,}")),
    ("github_ghp", re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}")),
    ("private_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
]

SKIP_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".pdf", ".db", ".sqlite", ".woff", ".woff2", ".ico"}


def check_dependencies() -> dict:
    req_path = BACKEND_DIR / "requirements.txt"
    py_deps = []
    for raw in req_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        name = re.split(r"[=<>!~]", line, maxsplit=1)[0].strip()
        declared = line
        try:
            installed = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            installed = "not_installed"
        py_deps.append({"package": name, "declared": declared, "installed": installed})

    pkg_json = json.loads((WEB_DIR / "package.json").read_text(encoding="utf-8"))
    lock_exists = (WEB_DIR / "package-lock.json").exists()
    web_deps = []
    for group in ("dependencies", "devDependencies"):
        for name, spec in (pkg_json.get(group) or {}).items():
            web_deps.append({"package": name, "group": group, "declared": spec})
    return {
        "python_version": sys.version.split()[0],
        "python_dependencies": py_deps,
        "web_dependencies": web_deps,
        "web_lockfile_present": lock_exists,
    }


def check_runtime_config() -> dict:
    return {
        "simulation_enabled": job_config.SIMULATION_ENABLED,
        "job_workers": job_config.JOB_WORKERS,
        "job_retention_days": job_config.JOB_RETENTION_DAYS,
        "log_level": log.level,
        "log_level_name": "INFO" if log.level == 20 else str(log.level),
        "llm_configured": llm_client.is_available(),
        "llm_key_masked": llm_client.mask(llm_client.api_key()) if llm_client.is_available() else "NOT_SET",
        "llm_model": plan_config.MODEL,
        "llm_timeout_s": plan_config.TIMEOUT,
        "plan_max_repair": plan_config.MAX_REPAIR,
        "ai_rate_limit": int(os.environ.get("STUDYPILOT_AI_RATE_LIMIT", "30")),
        "ai_rate_window_s": int(os.environ.get("STUDYPILOT_AI_RATE_WINDOW", "60")),
    }


def scan_secrets() -> dict:
    tracked = subprocess.check_output(["git", "ls-files"], cwd=ROOT_DIR, text=True).splitlines()
    dist_files: list[str] = []
    dist_dir = WEB_DIR / "dist"
    if dist_dir.exists():
        for p in dist_dir.rglob("*"):
            if p.is_file():
                dist_files.append(str(p.relative_to(ROOT_DIR)))

    file_hits: list[dict] = []
    scanned_files = 0
    for rel in sorted(set(tracked + dist_files)):
        fp = ROOT_DIR / rel
        if not fp.is_file() or fp.suffix.lower() in SKIP_EXTS:
            continue
        scanned_files += 1
        try:
            text = fp.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for kind, pat in SECRET_PATTERNS:
            if pat.search(text):
                file_hits.append({"file": rel, "pattern": kind})

    commits = subprocess.check_output(["git", "rev-list", "--all"], cwd=ROOT_DIR, text=True).splitlines()
    history_hits: list[dict] = []
    for kind, pat in SECRET_PATTERNS:
        out = subprocess.run(
            ["git", "log", "--all", "-G", pat.pattern, "--oneline"],
            cwd=ROOT_DIR,
            capture_output=True,
            text=True,
        ).stdout.strip()
        if out:
            history_hits.append({"pattern": kind, "commits": out.splitlines()[:5]})

    return {
        "tracked_files_count": len(tracked),
        "web_dist_files_count": len(dist_files),
        "scanned_text_files": scanned_files,
        "commits_scanned": len(commits),
        "working_tree_and_dist_hits": file_hits,
        "git_history_hits": history_hits,
        "clean": len(file_hits) == 0 and len(history_hits) == 0,
    }


def run_audit() -> dict:
    return {
        "dependencies": check_dependencies(),
        "runtime_config": check_runtime_config(),
        "secret_scan": scan_secrets(),
    }


def main() -> None:
    report = run_audit()
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
