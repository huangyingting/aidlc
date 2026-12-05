"""Model access for label collection: the Copilot SDK backend and an offline mock.

The Copilot backend runs each generation and each judge call in its own short-lived session
with every built-in tool disabled, so responses are plain answers (no files touched, no
commands run) and sessions are deleted afterwards.
"""
from __future__ import annotations

import asyncio
import hashlib
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from .labels import JUDGE_SYSTEM, JudgeVerdict, judge_prompt

GEN_SYSTEM = (
    "Answer the user's request directly and completely. In this session you have no tools, no shell and no "
    "repository access. If the task needs commands, files or API calls, say exactly what you would run or change."
)


@dataclass
class Generation:
    model: str
    text: str
    seconds: float
    input_tokens: int = 0
    output_tokens: int = 0


@dataclass
class Prices:
    """Per-model token prices from list_models() (Copilot billing units per 1M tokens)."""

    by_model: dict[str, dict[str, float]] = field(default_factory=dict)


class Backend(Protocol):
    async def generate(self, model: str, prompt: str, context: str = "") -> Generation: ...

    async def judge(self, model: str, prompt: str, a: str, b: str, context: str = "") -> JudgeVerdict: ...

    async def prices(self) -> Prices: ...

    async def close(self) -> None: ...


def render_context(history: list[dict] | None, max_turns: int = 10, max_chars: int = 8000) -> str:
    """Up to the last `max_turns` prior turns, assistant text truncated (paper section 4.2)."""
    lines = []
    for turn in (history or [])[-max_turns:]:
        role = turn.get("role", "user")
        text = str(turn.get("content", ""))
        if role == "assistant" and len(text) > max_chars:
            text = text[:max_chars] + " …[truncated]"
        lines.append(f"{role}: {text}")
    return "\n".join(lines)


class CopilotBackend:
    def __init__(self, base_directory: str | os.PathLike, timeout: float = 300.0):
        self.base_directory = str(Path(base_directory).resolve())
        self.timeout = timeout
        self._client = None
        self._lock = asyncio.Lock()

    async def _ensure(self):
        async with self._lock:
            if self._client is None:
                from copilot import CopilotClient
                from copilot.client import RuntimeConnection

                Path(self.base_directory).mkdir(parents=True, exist_ok=True)
                self._client = CopilotClient(
                    mode="empty", runtime=RuntimeConnection.for_default(base_directory=self.base_directory)
                )
                await self._client.start()
        return self._client

    async def _session(self, model: str, system: str):
        client = await self._ensure()
        return await client.create_session(
            model=model,
            tools={"available_tools": []},
            system_message={"mode": "append", "content": system},
        )

    async def _drop(self, session) -> None:
        try:
            await session.disconnect()
        finally:
            try:
                await self._client.delete_session(session.session_id)
            except Exception:
                pass

    async def generate(self, model: str, prompt: str, context: str = "") -> Generation:
        from copilot.session_events import AssistantUsageData

        text = prompt if not context else f"<conversation_context>\n{context}\n</conversation_context>\n\n{prompt}"
        session = await self._session(model, GEN_SYSTEM)
        usage = {"in": 0, "out": 0}

        def on_event(event):
            if isinstance(event.data, AssistantUsageData):
                usage["in"] += event.data.input_tokens or 0
                usage["out"] += event.data.output_tokens or 0

        session.on(on_event)
        started = time.monotonic()
        try:
            event = await session.send_and_wait(text, timeout=self.timeout)
        finally:
            await self._drop(session)
        content = getattr(getattr(event, "data", None), "content", None) or ""
        return Generation(model, content, round(time.monotonic() - started, 2), usage["in"], usage["out"])

    async def judge(self, model: str, prompt: str, a: str, b: str, context: str = "") -> JudgeVerdict:
        session = await self._session(model, JUDGE_SYSTEM)
        try:
            return await session.send_and_wait_typed(
                judge_prompt(prompt, a, b, context), JudgeVerdict, timeout=self.timeout
            )
        finally:
            await self._drop(session)

    async def prices(self) -> Prices:
        client = await self._ensure()
        out = {}
        for m in await client.list_models():
            d = m.to_dict()
            tp = (d.get("billing") or {}).get("tokenPrices") or {}
            if tp.get("inputPrice") is not None:
                out[d["id"]] = {"input": float(tp["inputPrice"]), "output": float(tp["outputPrice"])}
        return Prices(out)

    async def close(self) -> None:
        if self._client is not None:
            await self._client.stop()
            self._client = None


class MockBackend:
    """Deterministic, model-free backend for tests and dry runs.

    The 'strong' model scores higher than the 'cheap' one on dimensions the prompt looks like it
    needs (keyword heuristics), so collected labels have a realistic, reproducible shape.
    """

    STRENGTH = {"reasoning": ("why", "design", "trade", "explain", "架构", "设计"),
                "code_gen": ("write", "implement", "function", "code", "实现", "写"),
                "debugging": ("error", "bug", "fix", "traceback", "报错", "修复"),
                "tool_use": ("run", "deploy", "command", "api", "部署", "命令")}

    def __init__(self, strong: str, prices: dict[str, dict[str, float]] | None = None):
        self.strong = strong
        self._prices = prices or {}
        self.calls = 0

    async def generate(self, model: str, prompt: str, context: str = "") -> Generation:
        self.calls += 1
        return Generation(model, f"[{model}] answer to: {prompt[:60]}", 0.01, len(prompt) // 4, 50)

    async def judge(self, model: str, prompt: str, a: str, b: str, context: str = "") -> JudgeVerdict:
        self.calls += 1
        low = prompt.lower()
        a_is_strong = a.startswith(f"[{self.strong}]")
        jitter = int(hashlib.sha256(prompt.encode()).hexdigest(), 16) % 2

        def scores(strong: bool) -> dict:
            out = {}
            for dim, words in self.STRENGTH.items():
                needed = any(w in low for w in words)
                out[dim] = (5 if strong else 2 + jitter) if needed else 1
            return out

        a_s, b_s = scores(a_is_strong), scores(not a_is_strong)
        winner = "tie" if a_s == b_s else ("A" if sum(a_s.values()) > sum(b_s.values()) else "B")
        return JudgeVerdict(a=a_s, b=b_s, winner=winner, quality_gap="none" if winner == "tie" else "large",
                            rationale="mock")

    async def prices(self) -> Prices:
        return Prices(dict(self._prices))

    async def close(self) -> None:
        return None
