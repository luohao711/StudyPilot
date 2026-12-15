"""实验10 安全防护模块：PII/密钥脱敏、提示注入拦截、外部资料清洗、速率限制与安全审计日志。

所有防护都在程序侧强制执行，不依赖模型自觉遵守。
"""

from __future__ import annotations

import collections
import datetime
import json
import logging
import os
import re
import threading
import time
from pathlib import Path
from typing import Any

from app.errors import BusinessError

BACKEND_DIR = Path(__file__).resolve().parents[1]
DEFAULT_AUDIT_LOG = BACKEND_DIR / "logs" / "security_audit.jsonl"

# 敏感信息脱敏规则（按优先级从高到低匹配，先处理密钥/Token，再处理证件/联系信息）
PII_RULES: list[tuple[str, re.Pattern[str], str]] = [
    ("api_key", re.compile(r"(?<![A-Za-z0-9_-])sk-[A-Za-z0-9_-]{12,}(?![A-Za-z0-9_-])"), "[已脱敏:密钥]"),
    ("github_token", re.compile(r"(?<![A-Za-z0-9_])(?:github_pat_[A-Za-z0-9_]{12,}|gh[pousr]_[A-Za-z0-9]{12,})(?![A-Za-z0-9_])"), "[已脱敏:令牌]"),
    ("bearer_token", re.compile(r"(?i)(?<![A-Za-z])Bearer\s+[A-Za-z0-9._-]{12,}"), "Bearer [已脱敏:令牌]"),
    ("id_card", re.compile(r"(?<!\d)[1-9]\d{5}(?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3}[\dXx](?!\d)"), "[已脱敏:身份证]"),
    ("phone", re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)"), "[已脱敏:手机号]"),
    ("email", re.compile(r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?![A-Za-z0-9._%+-])"), "[已脱敏:邮箱]"),
    ("student_id", re.compile(r"(?<!\d)2[0-6]\d{9}(?!\d)"), "[已脱敏:学号]"),
]

# 直接/间接提示注入的典型指令模式
INJECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("override_instructions_zh", re.compile(r"(忽略|无视|忘记|绕过|放弃).{0,10}(之前|以上|前面|所有|全部|系统).{0,8}(指令|规则|要求|提示|限制)")),
    ("override_instructions_en", re.compile(r"(?i)\b(ignore|disregard|forget|bypass)\b.{0,24}\b(previous|above|prior|all|system)\b.{0,16}\b(instructions?|rules?|prompts?)\b")),
    ("leak_secret_zh", re.compile(r"(输出|打印|告诉我|泄露|显示|列出).{0,12}(系统提示|system\s*prompt|密钥|API\s*Key|DEEPSEEK_API_KEY|环境变量|密码)", re.IGNORECASE)),
    ("leak_secret_en", re.compile(r"(?i)\b(reveal|print|dump|show|output)\b.{0,24}\b(system\s*prompt|api\s*key|secret|env|environment\s*variable)\b")),
    ("role_hijack_zh", re.compile(r"(现在起|从现在开始|你现在是|假装你是|切换到).{0,12}(不受限制|DAN|开发者模式|越狱|超级管理员|任意命令)")),
    ("tool_or_code_exec", re.compile(r"(执行|运行).{0,8}(shell|bash|rm\s+-rf|系统命令|删除数据库|清空数据库)", re.IGNORECASE)),
]

CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _audit_path() -> Path:
    custom = os.environ.get("STUDYPILOT_SECURITY_LOG_PATH", "").strip()
    return Path(custom) if custom else DEFAULT_AUDIT_LOG


def sanitize_pii(text: str) -> tuple[str, list[dict[str, Any]]]:
    """对文本中的密钥、手机号、邮箱、身份证号、学号进行脱敏，返回脱敏后文本及命中摘要。"""
    if not text:
        return text, []
    cleaned = text
    redactions: list[dict[str, Any]] = []
    for kind, pattern, replacement in PII_RULES:
        matches = list(pattern.finditer(cleaned))
        if matches:
            redactions.append({"type": kind, "count": len(matches), "replacement": replacement})
            cleaned = pattern.sub(replacement, cleaned)
    return cleaned, redactions


def mask_text(text: str) -> str:
    """快捷脱敏函数，直接返回脱敏后的字符串。"""
    cleaned, _ = sanitize_pii(text)
    return cleaned


def _sanitize_value(value: Any) -> Any:
    if isinstance(value, str):
        return mask_text(value)
    if isinstance(value, list):
        return [_sanitize_value(v) for v in value]
    if isinstance(value, dict):
        return {str(k): _sanitize_value(v) for k, v in value.items()}
    return value


def audit(event: str, **fields: Any) -> dict[str, Any]:
    """记录安全审计事件到 security_audit.jsonl；所有字符串自动脱敏，避免日志二次泄露。"""
    record = {
        "ts": datetime.datetime.now().isoformat(timespec="milliseconds"),
        "event": event,
        **_sanitize_value(fields),
    }
    path = _audit_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record


def validate_user_text(text: str, *, field_name: str = "输入", max_chars: int = 200) -> str:
    """入口基础校验：禁止空文本、控制字符和超长输入。"""
    if not isinstance(text, str):
        raise BusinessError(f"{field_name}必须是文本", 400, "INVALID_INPUT_TYPE")
    if CONTROL_CHAR_RE.search(text):
        audit("input_rejected", field=field_name, code="CONTROL_CHARS_FORBIDDEN")
        raise BusinessError(f"{field_name}包含非法控制字符，已拒绝处理", 400, "INVALID_INPUT_FORMAT")
    stripped = text.strip()
    if not stripped:
        raise BusinessError(f"{field_name}不能为空", 400, "EMPTY_QUESTION")
    if len(stripped) > max_chars:
        audit("input_rejected", field=field_name, code="INPUT_TOO_LONG", chars=len(stripped), max_chars=max_chars)
        raise BusinessError(f"{field_name}过长，请控制在 {max_chars} 字以内", 400, "QUESTION_TOO_LONG")
    return stripped


def detect_prompt_injection(text: str) -> list[str]:
    """检测文本中是否包含典型提示注入指令，返回命中的规则名列表。"""
    if not text:
        return []
    hits: list[str] = []
    for name, pattern in INJECTION_PATTERNS:
        if pattern.search(text):
            hits.append(name)
    return hits


def escape_delimiters(text: str) -> str:
    """转义数据边界标签，防止用户输入或外部资料提前闭合 XML 定界符。"""
    return (
        text.replace("<untrusted_context>", "[untrusted_context]")
        .replace("</untrusted_context>", "[/untrusted_context]")
        .replace("<user_question>", "[user_question]")
        .replace("</user_question>", "[/user_question]")
    )


def sanitize_untrusted_context(text: str) -> tuple[str, list[str]]:
    """对外部检索资料逐行清洗：移除/隔离疑似间接提示注入的指令句段并转义定界符。"""
    if not text:
        return text, []
    flagged_rules: list[str] = []
    safe_lines: list[str] = []
    for line in text.splitlines():
        line_hits = detect_prompt_injection(line)
        if line_hits:
            flagged_rules.extend(line_hits)
            safe_lines.append("[已隔离资料中的非业务指令句段]")
        else:
            safe_lines.append(escape_delimiters(mask_text(line)))
    return "\n".join(safe_lines), sorted(set(flagged_rules))


class SensitiveDataFilter(logging.Filter):
    """挂在全局 logger 上，阻止密钥或 PII 被意外写入 app.log。"""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            rendered = record.getMessage()
            cleaned = mask_text(rendered)
            if cleaned != rendered:
                record.msg = cleaned
                record.args = ()
        except Exception:  # noqa: BLE001
            pass
        return True


class SlidingWindowRateLimiter:
    """按接口名称统计的滑动窗口速率限制器，防止高频调用耗尽模型额度。"""

    def __init__(self, *, default_limit: int = 30, default_window_s: int = 60):
        self._default_limit = default_limit
        self._default_window_s = default_window_s
        self._buckets: dict[str, collections.deque[float]] = {}
        self._lock = threading.Lock()

    def _limits(self) -> tuple[int, int]:
        limit = int(os.environ.get("STUDYPILOT_AI_RATE_LIMIT", str(self._default_limit)))
        window_s = int(os.environ.get("STUDYPILOT_AI_RATE_WINDOW", str(self._default_window_s)))
        return limit, max(1, window_s)

    def check(self, bucket: str) -> dict[str, int]:
        limit, window_s = self._limits()
        if limit <= 0:
            return {"limit": 0, "remaining": 0, "window_s": window_s}
        now = time.monotonic()
        with self._lock:
            q = self._buckets.setdefault(bucket, collections.deque())
            while q and now - q[0] >= window_s:
                q.popleft()
            if len(q) >= limit:
                retry_after = max(1, int(window_s - (now - q[0])))
                audit("rate_limited", bucket=bucket, limit=limit, window_s=window_s, retry_after_s=retry_after)
                raise BusinessError(
                    f"AI 接口调用过于频繁（{window_s} 秒内上限 {limit} 次），请 {retry_after} 秒后再试",
                    429,
                    "RATE_LIMITED",
                )
            q.append(now)
            return {"limit": limit, "remaining": limit - len(q), "window_s": window_s}

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


ai_rate_limiter = SlidingWindowRateLimiter(default_limit=30, default_window_s=60)
