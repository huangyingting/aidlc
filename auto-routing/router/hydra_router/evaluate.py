"""Offline router evaluation: sweep tau and report quality retention, cost savings and misroutes.

    python -m hydra_router.evaluate --labeled data/labeled.jsonl --pred runs/v1/pred_test.jsonl \
        --profiles profiles.yaml

Uses the judge scores already collected, so it makes no model calls. A model "resolves" a
prompt when its debiased judge score on every dimension is within --delta of the best model's
score. Mirrors the paper's metrics (section 3.4) with judge scores standing in for task
resolution: QR = share of prompts the routed model resolves (the oracle resolves all of them),
CS = cost saved vs. always using the most expensive model, Mis = share of prompts where a
cheaper model would also have resolved. Per-prompt cost uses the recorded token counts and
prices when available, otherwise the profile cost.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import DIMS
from .collect import ROOT, read_jsonl
from .routing import Profiles, load_profiles, route

DEFAULT_TAUS = (0.0, 0.02, 0.05, 0.1, 0.15, 0.2, 0.3, 0.5, 1.0)


def row_cost(row: dict, model: str, prices: dict, profiles: Profiles) -> float:
    resp = (row.get("responses") or {}).get(model) or {}
    if model in prices and resp.get("output_tokens"):
        p = prices[model]
        return (resp.get("input_tokens", 0) * p["input"] + resp["output_tokens"] * p["output"]) / 1e6
    return next(m.cost for m in profiles.models if m.id == model)


def resolves(row: dict, model: str, pool: list[str], delta: float) -> bool:
    scores = row["scores"]
    return all(scores[model][k] >= max(scores[m][k] for m in pool) - delta for k in DIMS)


def evaluate(rows: list[dict], preds: dict[str, dict], profiles: Profiles, prices: dict,
             taus=DEFAULT_TAUS, delta: float = 0.5) -> dict:
    pool = [m.id for m in profiles.models]
    usable = [r for r in rows if r.get("source") == "judge" and r["id"] in preds
              and all(m in (r.get("scores") or {}) for m in pool)]
    if not usable:
        raise SystemExit("no rows with predictions and judge scores for every profile model")
    by_cost = sorted(profiles.models, key=lambda m: m.cost)
    priciest = by_cost[-1].id
    base_cost = sum(row_cost(r, priciest, prices, profiles) for r in usable)

    def summarize(picks: list[str]) -> dict:
        resolved = mis = 0
        cost = 0.0
        share: dict[str, int] = {}
        for r, m in zip(usable, picks):
            ok = resolves(r, m, pool, delta)
            resolved += ok
            cost += row_cost(r, m, prices, profiles)
            share[m] = share.get(m, 0) + 1
            cheaper = [p.id for p in by_cost if p.cost < next(x.cost for x in by_cost if x.id == m)]
            mis += ok and any(resolves(r, c, pool, delta) for c in cheaper)
        n = len(usable)
        return {"QR": round(100 * resolved / n, 1), "CS": round(100 * (1 - cost / base_cost), 1) if base_cost else 0.0,
                "Mis": round(100 * mis / n, 1), "share": {k: round(100 * v / n, 1) for k, v in sorted(share.items())}}

    report = {"n": len(usable), "delta": delta, "pool": pool, "baselines": {}, "sweep": []}
    for m in by_cost:
        report["baselines"][f"always {m.id}"] = summarize([m.id] * len(usable))
    oracle = [next(p.id for p in by_cost if resolves(r, p.id, pool, delta)) for r in usable]
    report["baselines"]["oracle"] = summarize(oracle)
    for tau in taus:
        picks = [route(preds[r["id"]], profiles, tau)[0] for r in usable]
        report["sweep"].append({"tau": tau, **summarize(picks)})
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--labeled", default=str(ROOT / "data" / "labeled.jsonl"))
    ap.add_argument("--pred", required=True, help="JSONL with {id, pred: {dim: score}}")
    ap.add_argument("--profiles", default=str(ROOT / "profiles.yaml"))
    ap.add_argument("--prices", default=None)
    ap.add_argument("--delta", type=float, default=0.5)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    labeled = Path(args.labeled)
    prices_path = Path(args.prices) if args.prices else labeled.parent / "models.json"
    prices = json.loads(prices_path.read_text(encoding="utf-8")) if prices_path.exists() else {}
    preds = {r["id"]: {k: float(r["pred"][k]) for k in DIMS} for r in read_jsonl(args.pred)}
    report = evaluate(read_jsonl(labeled), preds, load_profiles(args.profiles), prices, delta=args.delta)
    if args.json:
        print(json.dumps(report, indent=2))
        return 0
    print(f"{report['n']} prompts · pool {', '.join(report['pool'])} · resolve = within {report['delta']} of best")
    print(f"{'policy':<28} {'QR%':>6} {'CS%':>6} {'Mis%':>6}  share")
    for name, s in report["baselines"].items():
        print(f"{name:<28} {s['QR']:>6} {s['CS']:>6} {s['Mis']:>6}  {s['share']}")
    for s in report["sweep"]:
        print(f"{'HyDRA tau=' + str(s['tau']):<28} {s['QR']:>6} {s['CS']:>6} {s['Mis']:>6}  {s['share']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
