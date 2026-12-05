"""Collect HyDRA requirement labels with the Copilot SDK.

    python -m hydra_router.collect --prompts prompts/seed.jsonl --out data/labeled.jsonl

Per prompt: cheap and strong generations in parallel, then the judge twice with positions
swapped, then r_k = max(0, strong_k - cheap_k) / 5. Prompts marked needs_repo get the paper's
conservative constant label (0.8 on every dimension) without any model call. Output is
append-only JSONL; re-running skips prompts already labelled.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import yaml

from . import DIMS
from .backend import Backend, CopilotBackend, MockBackend, render_context
from .labels import capability, debias, requirement_labels, winner_agreement
from .signals import PREFIX_VERSION, flags, model_input

ROOT = Path(__file__).resolve().parents[1]


def load_config(path: str | Path) -> dict:
    cfg = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    for key in ("cheap", "strong", "judge"):
        if not cfg.get(key):
            raise SystemExit(f"config: '{key}' model is required")
    cfg.setdefault("extra_models", [])
    cfg.setdefault("repo_default", 0.8)
    cfg.setdefault("concurrency", 4)
    cfg.setdefault("timeout", 300)
    cfg.setdefault("base_directory", ".copilot-sdk")
    return cfg


def read_jsonl(path: str | Path) -> list[dict]:
    rows = []
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if line:
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError as e:
                    raise SystemExit(f"{path}:{n}: invalid JSON ({e})")
    return rows


def load_prompts(paths: list[str]) -> list[dict]:
    seen, out = set(), []
    for p in paths:
        for row in read_jsonl(p):
            if not row.get("id") or not str(row.get("prompt", "")).strip():
                raise SystemExit(f"{p}: every prompt needs 'id' and 'prompt'")
            if row["id"] in seen:
                raise SystemExit(f"{p}: duplicate prompt id {row['id']!r}")
            seen.add(row["id"])
            out.append(row)
    return out


async def label_one(backend: Backend, cfg: dict, item: dict) -> dict:
    prompt = item["prompt"].strip()
    history = item.get("history") or []
    turns = 1 + sum(1 for t in history if t.get("role") == "user")
    base = {
        "id": item["id"],
        "prompt": prompt,
        "lang": item.get("lang"),
        "category": item.get("category"),
        "turns": turns,
        "input": model_input(prompt, turns),
        "prefix_version": PREFIX_VERSION,
        "flags": flags(prompt, turns),
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    if item.get("needs_repo"):
        value = float(cfg["repo_default"])
        return base | {"source": "repo-default", "labels": {k: value for k in DIMS}}

    cheap_m, strong_m, judge_m = cfg["cheap"], cfg["strong"], cfg["judge"]
    context = render_context(history)
    models = [cheap_m, strong_m, *[m for m in cfg["extra_models"] if m not in (cheap_m, strong_m)]]
    gens = await asyncio.gather(*(backend.generate(m, prompt, context) for m in models))
    by_model = dict(zip(models, gens))
    cheap, strong = by_model[cheap_m], by_model[strong_m]

    v_cheap_first, v_strong_first = await asyncio.gather(
        backend.judge(judge_m, prompt, cheap.text, strong.text, context),
        backend.judge(judge_m, prompt, strong.text, cheap.text, context),
    )
    scores = debias(v_cheap_first, v_strong_first)
    row = base | {
        "source": "judge",
        "models": {"cheap": cheap_m, "strong": strong_m, "judge": judge_m},
        "labels": requirement_labels(scores["cheap"], scores["strong"]),
        "scores": {cheap_m: scores["cheap"], strong_m: scores["strong"]},
        "winner_agreement": winner_agreement(v_cheap_first, v_strong_first),
        "verdicts": [v_cheap_first.model_dump(), v_strong_first.model_dump()],
    }

    for m in models[2:]:
        # Extra models are judged against the strong reference only to build capability profiles.
        v1, v2 = await asyncio.gather(
            backend.judge(judge_m, prompt, by_model[m].text, strong.text, context),
            backend.judge(judge_m, prompt, strong.text, by_model[m].text, context),
        )
        row["scores"][m] = debias(v1, v2)["cheap"]

    row["capability"] = {m: capability(s) for m, s in row["scores"].items()}
    row["responses"] = {
        m: {"text": g.text, "seconds": g.seconds, "input_tokens": g.input_tokens, "output_tokens": g.output_tokens}
        for m, g in by_model.items()
    }
    return row


async def collect(backend: Backend, cfg: dict, prompts: list[dict], out: Path, concurrency: int,
                  log=print) -> dict:
    out.parent.mkdir(parents=True, exist_ok=True)
    done = {r["id"] for r in read_jsonl(out)} if out.exists() else set()
    todo = [p for p in prompts if p["id"] not in done]
    errors_path = out.with_suffix(".errors.jsonl")
    models_path = out.parent / "models.json"
    try:
        prices = (await backend.prices()).by_model
    except Exception as e:  # prices are a convenience for profiles; labelling can continue without them
        log(f"warning: could not read model prices ({e})")
        prices = {}
    if prices:
        models_path.write_text(json.dumps(prices, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    log(f"{len(prompts)} prompts, {len(done)} already labelled, {len(todo)} to go "
        f"(cheap={cfg['cheap']} strong={cfg['strong']} judge={cfg['judge']})")
    sem = asyncio.Semaphore(max(1, concurrency))
    write_lock = asyncio.Lock()
    stats = {"ok": 0, "failed": 0}
    started = time.monotonic()

    async def run(item: dict):
        async with sem:
            try:
                row = await label_one(backend, cfg, item)
            except Exception as e:
                stats["failed"] += 1
                async with write_lock:
                    with open(errors_path, "a", encoding="utf-8") as f:
                        f.write(json.dumps({"id": item["id"], "error": f"{type(e).__name__}: {e}"}) + "\n")
                log(f"  ✕ {item['id']}: {type(e).__name__}: {e}")
                return
            async with write_lock:
                with open(out, "a", encoding="utf-8") as f:
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
            stats["ok"] += 1
            lab = " ".join(f"{k[:4]}={row['labels'][k]:.2f}" for k in DIMS)
            log(f"  ✓ {item['id']} [{row['source']}] {lab}  ({stats['ok'] + stats['failed']}/{len(todo)}, "
                f"{time.monotonic() - started:.0f}s)")

    await asyncio.gather(*(run(p) for p in todo))
    return stats


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default=str(ROOT / "config.yaml"))
    ap.add_argument("--prompts", nargs="+", default=[str(ROOT / "prompts" / "seed.jsonl")])
    ap.add_argument("--out", default=str(ROOT / "data" / "labeled.jsonl"))
    ap.add_argument("--limit", type=int, default=None, help="label at most N prompts (after skipping done ones)")
    ap.add_argument("--concurrency", type=int, default=None)
    ap.add_argument("--mock", action="store_true", help="use the offline mock backend (no model calls)")
    args = ap.parse_args(argv)

    cfg = load_config(args.config)
    prompts = load_prompts(args.prompts)
    out = Path(args.out)
    if args.limit is not None:
        done = {r["id"] for r in read_jsonl(out)} if out.exists() else set()
        prompts = [p for p in prompts if p["id"] in done] + [p for p in prompts if p["id"] not in done][: args.limit]
    if args.mock:
        backend = MockBackend(cfg["strong"], {cfg["cheap"]: {"input": 10, "output": 50},
                                              cfg["strong"]: {"input": 200, "output": 1000}})
    else:
        backend = CopilotBackend(ROOT / cfg["base_directory"], timeout=float(cfg["timeout"]))

    async def go():
        try:
            return await collect(backend, cfg, prompts, out, args.concurrency or int(cfg["concurrency"]))
        finally:
            await backend.close()

    stats = asyncio.run(go())
    print(f"done: {stats['ok']} labelled, {stats['failed']} failed -> {out}")
    return 1 if stats["failed"] and not stats["ok"] else 0


if __name__ == "__main__":
    sys.exit(main())
