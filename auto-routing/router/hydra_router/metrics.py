"""Predictor metrics (paper section 3.4): per-dimension MAE, RMSE, Pearson r, Spearman rho, acc@0.5."""
from __future__ import annotations

import numpy as np

from . import DIMS


def _rank(x: np.ndarray) -> np.ndarray:
    order = x.argsort(kind="mergesort")
    ranks = np.empty(len(x), dtype=float)
    ranks[order] = np.arange(len(x), dtype=float)
    # average ranks for ties
    vals, inv, counts = np.unique(x, return_inverse=True, return_counts=True)
    sums = np.zeros(len(vals))
    np.add.at(sums, inv, ranks)
    return (sums / counts)[inv]


def _corr(a: np.ndarray, b: np.ndarray) -> float:
    if len(a) < 2 or a.std() == 0 or b.std() == 0:
        return float("nan")
    return float(np.corrcoef(a, b)[0, 1])


def dimension_metrics(pred: np.ndarray, gold: np.ndarray, threshold: float = 0.5) -> dict[str, dict[str, float]]:
    """pred, gold: arrays of shape (n, 4) in DIMS order."""
    pred, gold = np.asarray(pred, dtype=float), np.asarray(gold, dtype=float)
    out = {}
    for i, k in enumerate(DIMS):
        p, g = pred[:, i], gold[:, i]
        out[k] = {
            "mae": float(np.abs(p - g).mean()) if len(p) else float("nan"),
            "rmse": float(np.sqrt(((p - g) ** 2).mean())) if len(p) else float("nan"),
            "pearson": _corr(p, g),
            "spearman": _corr(_rank(p), _rank(g)) if len(p) > 1 else float("nan"),
            "acc@0.5": float(((p >= threshold) == (g >= threshold)).mean()) if len(p) else float("nan"),
        }
    out["mean_mae"] = {"value": float(np.nanmean([out[k]["mae"] for k in DIMS]))}
    return out


def format_metrics(m: dict) -> str:
    lines = [f"{'dim':<10} {'MAE':>6} {'RMSE':>6} {'r':>6} {'rho':>6} {'acc':>6}"]
    for k in DIMS:
        d = m[k]
        lines.append(f"{k:<10} {d['mae']:>6.3f} {d['rmse']:>6.3f} {d['pearson']:>6.3f} {d['spearman']:>6.3f} {d['acc@0.5']:>6.3f}")
    lines.append(f"mean MAE {m['mean_mae']['value']:.3f}")
    return "\n".join(lines)
