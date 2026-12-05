"""Generate a diverse prompt set with the Copilot SDK (categories x languages x difficulty).

    python -m hydra_router.make_prompts --per-cell 8 --langs en zh --out prompts/generated.jsonl

Prompts that only make sense with repository context are kept but flagged needs_repo, so
collect gives them the conservative default label instead of judging context-free answers.
Near-duplicates (case/space-insensitive) of prompts already in --existing or --out are dropped.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .collect import ROOT, load_config, read_jsonl

CATEGORIES = {
    "chit_chat": "small talk, greetings, quick facts, unit conversions or one-line translations; no real work needed",
    "explain": "explain a programming concept, API or error message in plain terms",
    "design": "architecture or system design with trade-offs, capacity estimates or migration plans",
    "codegen_small": "write one small function, regex, query or script with clear inputs and outputs",
    "codegen_large": "implement a non-trivial module, algorithm, data structure or API endpoint with tests",
    "debug": "a bug report with an error message, stack trace or failing test plus the relevant code snippet",
    "devops_tools": "shell, git, Docker, Kubernetes, CI pipelines or cloud CLI commands to get something done",
    "agentic": "multi-step tasks that need running commands, reading files or calling APIs and checking the results",
    "data_sql": "SQL, pandas or data-analysis questions, often with a small schema or sample data",
    "docs_writing": "README sections, commit messages, code comments, release notes or technical emails",
    "repo_edit": "requests that point at the user's own repository (\"this file\", \"our service\", \"the failing test\")",
}
LANG_NAMES = {"en": "English", "zh": "Simplified Chinese", "ja": "Japanese", "ko": "Korean", "es": "Spanish",
              "fr": "French", "de": "German", "pt": "Portuguese", "ru": "Russian"}


class GenPrompt(BaseModel):
    model_config = ConfigDict(extra="forbid")
    prompt: str = Field(min_length=2, max_length=6000)
    difficulty: Literal["easy", "medium", "hard"]
    needs_repo: bool


class PromptBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    prompts: list[GenPrompt]


INSTRUCTION = """Write {n} different, realistic messages that developers actually send to an AI coding assistant in chat.
Category: {category} — {description}.
Language: write every message natively in {language} (as a native speaker would type it; keep code, identifiers,
commands and error text as they would really appear).
Mix difficulty (easy, medium, hard) and length: some one-liners, some with pasted code, logs or data.
Vary domains (web, backend, data, mobile, infra, ML, scripting) and programming languages.
Do not number them, do not mention that they are examples, and do not include answers.
Set needs_repo=true only when the message cannot be answered without seeing the user's own repository or files."""


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


async def generate(model: str, cells: list[tuple[str, str]], per_cell: int, base_directory: Path,
                   concurrency: int, timeout: float) -> list[dict]:
    from copilot import CopilotClient
    from copilot.client import RuntimeConnection

    out: list[dict] = []
    sem = asyncio.Semaphore(concurrency)
    base_directory.mkdir(parents=True, exist_ok=True)
    async with CopilotClient(mode="empty", runtime=RuntimeConnection.for_default(base_directory=str(base_directory))) as client:
        async def one(category: str, lang: str):
            async with sem:
                session = await client.create_session(model=model, tools={"available_tools": []})
                try:
                    batch = await session.send_and_wait_typed(
                        INSTRUCTION.format(n=per_cell, category=category, description=CATEGORIES[category],
                                           language=LANG_NAMES.get(lang, lang)),
                        PromptBatch, timeout=timeout)
                except Exception as e:
                    print(f"  ✕ {category}/{lang}: {type(e).__name__}: {e}")
                    return
                finally:
                    await session.disconnect()
                    try:
                        await client.delete_session(session.session_id)
                    except Exception:
                        pass
                for p in batch.prompts:
                    out.append({"prompt": p.prompt.strip(), "lang": lang, "category": category,
                                "difficulty": p.difficulty, "needs_repo": p.needs_repo or category == "repo_edit"})
                print(f"  ✓ {category}/{lang}: {len(batch.prompts)}")

        await asyncio.gather(*(one(c, l) for c, l in cells))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default=str(ROOT / "config.yaml"))
    ap.add_argument("--model", default=None, help="generator model (default: config 'generator' or 'strong')")
    ap.add_argument("--categories", nargs="+", default=list(CATEGORIES), choices=list(CATEGORIES))
    ap.add_argument("--langs", nargs="+", default=["en", "zh"])
    ap.add_argument("--per-cell", type=int, default=8)
    ap.add_argument("--existing", nargs="*", default=[str(ROOT / "prompts" / "seed.jsonl")])
    ap.add_argument("--out", default=str(ROOT / "prompts" / "generated.jsonl"))
    ap.add_argument("--concurrency", type=int, default=4)
    args = ap.parse_args(argv)

    cfg = load_config(args.config)
    model = args.model or cfg.get("generator") or cfg["strong"]
    out = Path(args.out)
    seen = set()
    for p in [*args.existing, str(out)]:
        if Path(p).exists():
            seen.update(norm(r["prompt"]) for r in read_jsonl(p))

    cells = [(c, l) for c in args.categories for l in args.langs]
    print(f"generating {args.per_cell} x {len(cells)} cells with {model}")
    rows = asyncio.run(generate(model, cells, args.per_cell, ROOT / cfg["base_directory"],
                                args.concurrency, float(cfg["timeout"])))
    kept = 0
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "a", encoding="utf-8") as f:
        for r in rows:
            key = norm(r["prompt"])
            if key in seen:
                continue
            seen.add(key)
            r["id"] = f"gen-{r['category']}-{r['lang']}-{hashlib.sha256(key.encode()).hexdigest()[:10]}"
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
            kept += 1
    print(f"kept {kept} new prompts (dropped {len(rows) - kept} duplicates) -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
