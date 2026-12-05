"""The 7-flag signal prefix HyDRA prepends to the current user message (paper section 3.1).

Flags: turn-count bin, error, file, URL, command, code, short message. The exact text format
is not published, so this module defines one fixed layout; keep it identical at training and
inference time (PREFIX_VERSION is saved with every checkpoint).
"""
from __future__ import annotations

import re

PREFIX_VERSION = 1

_ERR = re.compile(
    r"(?i)\b(error|exception|traceback|stack ?trace|panic|segfault|failed|failing|fails|crash(es|ed)?|"
    r"undefined is not|cannot find|not found|errno|exit code [1-9])\b|报错|错误|异常|崩溃|失败|エラー|오류"
)
_FILE = re.compile(
    r"(?i)(?:^|[\s`'\"(])(?:[\w.-]+/)*[\w-]+\.(?:py|js|mjs|ts|tsx|jsx|java|kt|go|rs|c|cc|cpp|h|hpp|cs|rb|php|swift|"
    r"scala|sql|sh|ps1|yaml|yml|json|toml|ini|xml|html|css|md|ipynb|csv|tf|bicep|gradle|lock)\b"
)
_URL = re.compile(r"(?i)\bhttps?://\S+|\bwww\.\S+")
_CMD = re.compile(
    r"(?m)(?:^\s*[$>#]\s+\S)|(?i:\b(?:npm|npx|pnpm|yarn|pip|uv|python|node|git|docker|kubectl|helm|az|azd|gh|"
    r"terraform|make|cargo|go (?:run|build|test)|dotnet|mvn|gradle|curl|wget|ssh|sudo|apt|brew)\s+[\w-])"
)
_CODE = re.compile(
    r"(?m)```|^(?: {4}|\t)\S|\b(?:def|class|function|const|let|var|import|return|public|private|static|async|await|fn|impl|"
    r"struct|interface)\b[^\n]*[({=:;]|[{};]\s*$|=>|->|::"
)


def turn_bin(turns: int) -> str:
    if turns <= 1:
        return "1"
    if turns <= 3:
        return "2-3"
    if turns <= 9:
        return "4-9"
    return "10+"


def flags(text: str, turns: int = 1) -> dict[str, object]:
    stripped = text.strip()
    return {
        "tc": turn_bin(turns),
        "err": bool(_ERR.search(text)),
        "file": bool(_FILE.search(text)),
        "url": bool(_URL.search(text)),
        "cmd": bool(_CMD.search(text)),
        "code": bool(_CODE.search(text)),
        "short": len(stripped) < 40,
    }


def prefix(text: str, turns: int = 1) -> str:
    f = flags(text, turns)
    bits = " ".join(f"{k}={int(v)}" for k, v in f.items() if k != "tc")
    return f"[tc={f['tc']} {bits}]"


def model_input(text: str, turns: int = 1) -> str:
    """The exact string the predictor sees: flag prefix + current user message (single turn)."""
    return f"{prefix(text, turns)} {text.strip()}"
