"""Judge rubric, position debiasing and requirement labels (paper section 4.2-4.3).

The judge scores two responses to the same query 1-5 on each dimension. It runs twice with
positions swapped; each response's per-dimension score is the mean of its two scores. The
requirement label is where the strong model adds value:

    r_k = max(0, s_strong_k - s_cheap_k) / 5        (eq. 7, range [0, 0.8])

A model's capability on dimension k is c_k = (s_k - 1) / 4 (used to build profiles).
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from . import DIMS

Score = Field(ge=1, le=5)


class DimScores(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reasoning: int = Score
    code_gen: int = Score
    debugging: int = Score
    tool_use: int = Score


class JudgeVerdict(BaseModel):
    model_config = ConfigDict(extra="forbid")
    a: DimScores
    b: DimScores
    winner: Literal["A", "B", "tie"]
    quality_gap: Literal["none", "small", "large"]
    rationale: str = Field(max_length=600)


JUDGE_SYSTEM = """You are a strict evaluator comparing two assistant responses to the same user request.
Score EACH response from 1 to 5 on four dimensions, judging how well it handles what the request needs:

- reasoning: multi-step analysis, correct logic, sound trade-offs and conclusions.
- code_gen: correctness, completeness and quality of code it writes.
- debugging: finding the real root cause and giving a fix that works.
- tool_use: correctly planning or using tools, commands, APIs, files or the environment to get the task done.

Rules:
- If the request does not exercise a dimension (for example, no code is needed), give BOTH responses the
  same score on it (use 1). Only score differences where the request really needs that capability.
- Judge substance, not length, formatting or confidence. A short correct answer beats a long wrong one.
- Response A and Response B are anonymous; ignore their order.
- "winner" is the overall better response; "quality_gap" is how big the overall difference is."""

JUDGE_TEMPLATE = """<conversation_context>
{context}
</conversation_context>

<user_request>
{prompt}
</user_request>

<response_a>
{a}
</response_a>

<response_b>
{b}
</response_b>

Return the JSON verdict."""


def judge_prompt(prompt: str, a: str, b: str, context: str = "") -> str:
    return JUDGE_TEMPLATE.format(context=context or "(none)", prompt=prompt, a=a, b=b)


def _scores(d: DimScores | dict) -> dict[str, float]:
    d = d.model_dump() if isinstance(d, BaseModel) else d
    return {k: float(d[k]) for k in DIMS}


def debias(cheap_first: JudgeVerdict | dict, strong_first: JudgeVerdict | dict) -> dict[str, dict[str, float]]:
    """Average each response's scores across the (cheap=A) and (strong=A) judge calls."""
    v1 = cheap_first.model_dump() if isinstance(cheap_first, BaseModel) else cheap_first
    v2 = strong_first.model_dump() if isinstance(strong_first, BaseModel) else strong_first
    c1, s1 = _scores(v1["a"]), _scores(v1["b"])
    s2, c2 = _scores(v2["a"]), _scores(v2["b"])
    return {
        "cheap": {k: (c1[k] + c2[k]) / 2 for k in DIMS},
        "strong": {k: (s1[k] + s2[k]) / 2 for k in DIMS},
    }


def requirement_labels(cheap: dict[str, float], strong: dict[str, float]) -> dict[str, float]:
    return {k: round(max(0.0, strong[k] - cheap[k]) / 5.0, 4) for k in DIMS}


def capability(scores: dict[str, float]) -> dict[str, float]:
    return {k: round((scores[k] - 1.0) / 4.0, 4) for k in DIMS}


def winner_agreement(cheap_first: JudgeVerdict | dict, strong_first: JudgeVerdict | dict) -> bool:
    """True when both orderings pick the same response (or both call a tie)."""
    w1 = (cheap_first.model_dump() if isinstance(cheap_first, BaseModel) else cheap_first)["winner"]
    w2 = (strong_first.model_dump() if isinstance(strong_first, BaseModel) else strong_first)["winner"]
    norm1 = {"A": "cheap", "B": "strong", "tie": "tie"}[w1]
    norm2 = {"A": "strong", "B": "cheap", "tie": "tie"}[w2]
    return norm1 == norm2
