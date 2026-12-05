"""Build model capability profiles (YAML) for shortfall routing.

    python -m hydra_router.profiles --labeled data/labeled.jsonl --out profiles.yaml \
        [--pred runs/latest/pred_test.jsonl] [--manual manual_caps.yaml]

Raw capability per model and dimension is the mean judge-derived c_k = (s_k - 1) / 4 over all
judged prompts (paper: c_k = (s_k - 1) / 4). The paper anchors raw capability on public
benchmarks instead; pass --manual to override or add models (YAML: {model: {dim: value}}).
Raw values are then mapped into the predictor's empirical score band (eq. 3), taken from
--pred predictions when given, otherwise from the training-label distribution. Cost comes
from data/models.json (prices saved by collect) as a blended per-1M-token price.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import yaml

from . import DIMS
from .collect import ROOT, read_jsonl
from .routing import ModelProfile, Profiles, blended_cost, normalize, save_profiles


def raw_capabilities(rows: list[dict]) -> dict[str, dict[str, float]]:
    sums: dict[str, dict[str, list[float]]] = {}
    for row in rows:
        for model, cap in (row.get("capability") or {}).items():
            for k in DIMS:
                sums.setdefault(model, {d: [] for d in DIMS})[k].append(float(cap[k]))
    return {m: {k: round(float(np.mean(v[k])), 4) for k in DIMS} for m, v in sums.items() if v[DIMS[0]]}


def score_band(values: dict[str, list[float]], lo_pct: float, hi_pct: float) -> dict[str, tuple[float, float]]:
    band = {}
    for k in DIMS:
        arr = np.asarray(values[k], dtype=float)
        lo, hi = (float(np.percentile(arr, lo_pct)), float(np.percentile(arr, hi_pct))) if arr.size else (0.0, 0.8)
        if hi - lo < 0.05:  # degenerate band (tiny or constant data): widen around its centre
            centre = (lo + hi) / 2
            lo, hi = max(0.0, centre - 0.025), min(1.0, centre + 0.025)
        band[k] = (round(lo, 4), round(hi, 4))
    return band


def build(labeled: Path, prices_path: Path, pred: Path | None, manual: Path | None,
          lo_pct: float, hi_pct: float, input_share: float, tau: float) -> tuple[Profiles, dict]:
    rows = [r for r in read_jsonl(labeled) if r.get("source") == "judge"]
    raw = raw_capabilities(rows)
    if manual:
        for m, cap in (yaml.safe_load(manual.read_text(encoding="utf-8")) or {}).items():
            raw[m] = {k: float(cap[k]) for k in DIMS}
    if len(raw) < 2:
        raise SystemExit("need capability data for at least two models (collect labels first, or pass --manual)")

    if pred:
        values = {k: [float(r["pred"][k]) for r in read_jsonl(pred)] for k in DIMS}
        band_source = str(pred)
    else:
        values = {k: [float(r["labels"][k]) for r in rows] for k in DIMS}
        band_source = f"labels in {labeled}"
    band = score_band(values, lo_pct, hi_pct)
    caps = normalize(raw, band)

    prices = json.loads(prices_path.read_text(encoding="utf-8")) if prices_path.exists() else {}
    missing = [m for m in raw if m not in prices]
    if missing:
        raise SystemExit(f"no price for {missing} in {prices_path}; run collect (it saves prices) or add them")
    models = sorted((ModelProfile(m, blended_cost(prices[m], input_share), caps[m]) for m in raw),
                    key=lambda p: p.cost)
    profiles = Profiles(models=models, weights={k: 1.0 for k in DIMS}, tau=tau, band=band)
    meta = {"source": {"labeled": str(labeled), "judged_prompts": len(rows), "band_from": band_source,
                       "band_percentiles": [lo_pct, hi_pct], "cost": f"blended price, input share {input_share}"},
            "raw_capability": raw}
    return profiles, meta


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--labeled", default=str(ROOT / "data" / "labeled.jsonl"))
    ap.add_argument("--prices", default=None, help="defaults to models.json next to --labeled")
    ap.add_argument("--pred", default=None, help="predictions JSONL (from predict/train) for the score band")
    ap.add_argument("--manual", default=None, help="YAML with extra or overriding raw capabilities")
    ap.add_argument("--band", nargs=2, type=float, default=(10.0, 90.0), metavar=("LO_PCT", "HI_PCT"))
    ap.add_argument("--input-share", type=float, default=0.75)
    ap.add_argument("--tau", type=float, default=0.05)
    ap.add_argument("--out", default=str(ROOT / "profiles.yaml"))
    args = ap.parse_args(argv)

    labeled = Path(args.labeled)
    prices = Path(args.prices) if args.prices else labeled.parent / "models.json"
    profiles, meta = build(labeled, prices, Path(args.pred) if args.pred else None,
                           Path(args.manual) if args.manual else None, args.band[0], args.band[1],
                           args.input_share, args.tau)
    save_profiles(args.out, profiles, meta)
    for m in profiles.models:
        caps = " ".join(f"{k[:4]}={m.capability[k]:.2f}" for k in DIMS)
        print(f"{m.id:<22} cost={m.cost:<8g} {caps}")
    print(f"saved {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
