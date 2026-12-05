"""Model capability profiles and shortfall matching (paper sections 3.2-3.3).

    shortfall(m) = sum_k w~_k * max(0, r_k - c_mk)                     (eq. 5)

Eligible models have shortfall <= tau; the cheapest eligible (healthy) model wins. If none is
eligible, routing fails open to the least-shortfall model. Profiles live in YAML, so adding,
removing or re-pricing a model never requires retraining the predictor.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import yaml

from . import DIMS


@dataclass(frozen=True)
class ModelProfile:
    id: str
    cost: float
    capability: dict[str, float]


@dataclass
class Profiles:
    models: list[ModelProfile]
    weights: dict[str, float]
    tau: float = 0.05
    band: dict[str, tuple[float, float]] | None = None

    def effective_weights(self) -> dict[str, float]:
        return compensate_weights(self.weights, self.band)


def blended_cost(price: dict[str, float], input_share: float = 0.75) -> float:
    """One number per model for cost ordering: weighted mix of input and output token price."""
    return round(input_share * price["input"] + (1 - input_share) * price["output"], 4)


def normalize(raw: dict[str, dict[str, float]], band: dict[str, tuple[float, float]]) -> dict[str, dict[str, float]]:
    """Pool-relative affine map of raw capabilities into the predictor's score band (eq. 3)."""
    out = {m: {} for m in raw}
    for k in DIMS:
        lo, hi = band[k]
        vals = [raw[m][k] for m in raw]
        mn, mx = min(vals), max(vals)
        for m in raw:
            frac = 0.5 if mx == mn else (raw[m][k] - mn) / (mx - mn)
            out[m][k] = round(lo + frac * (hi - lo), 4)
    return out


def compensate_weights(weights: dict[str, float], band: dict[str, tuple[float, float]] | None) -> dict[str, float]:
    """Rescale operator weights inversely to band width so stated intent is preserved (eq. 4)."""
    if not band:
        return {k: float(weights.get(k, 1.0)) for k in DIMS}
    w = {k: float(weights.get(k, 1.0)) for k in DIMS}
    width = {k: max(band[k][1] - band[k][0], 1e-6) for k in DIMS}
    denom = sum(w[k] / width[k] for k in DIMS)
    total = sum(w.values())
    return {k: (w[k] / width[k]) / denom * total for k in DIMS}


def shortfall(req: dict[str, float], cap: dict[str, float], weights: dict[str, float]) -> float:
    return sum(weights[k] * max(0.0, req[k] - cap[k]) for k in DIMS)


def route(req: dict[str, float], profiles: Profiles, tau: float | None = None,
          healthy: Iterable[str] | None = None) -> tuple[str, list[dict]]:
    tau = profiles.tau if tau is None else tau
    weights = profiles.effective_weights()
    allowed = set(healthy) if healthy is not None else None
    table = []
    for m in profiles.models:
        if allowed is not None and m.id not in allowed:
            continue
        table.append({"model": m.id, "cost": m.cost, "shortfall": round(shortfall(req, m.capability, weights), 4)})
    if not table:
        raise ValueError("no healthy model in the profile pool")
    eligible = [r for r in table if r["shortfall"] <= tau + 1e-12]
    if eligible:
        pick = min(eligible, key=lambda r: (r["cost"], r["shortfall"]))
    else:
        pick = min(table, key=lambda r: (r["shortfall"], r["cost"]))
    for r in table:
        r["eligible"] = r["shortfall"] <= tau + 1e-12
    return pick["model"], sorted(table, key=lambda r: r["cost"])


def load_profiles(path: str | Path) -> Profiles:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    models = []
    for m in data.get("models", []):
        cap = m.get("capability") or {}
        missing = [k for k in DIMS if k not in cap]
        if missing:
            raise ValueError(f"profile {m.get('id')}: missing capability {missing}")
        models.append(ModelProfile(m["id"], float(m["cost"]), {k: float(cap[k]) for k in DIMS}))
    if not models:
        raise ValueError(f"{path}: no models")
    band = data.get("band")
    return Profiles(
        models=models,
        weights={k: float((data.get("weights") or {}).get(k, 1.0)) for k in DIMS},
        tau=float(data.get("tau", 0.05)),
        band={k: (float(band[k][0]), float(band[k][1])) for k in DIMS} if band else None,
    )


def save_profiles(path: str | Path, profiles: Profiles, extra: dict | None = None) -> None:
    data = {
        "dims": list(DIMS),
        "tau": profiles.tau,
        "weights": profiles.weights,
        **({"band": {k: list(v) for k, v in profiles.band.items()}} if profiles.band else {}),
        "models": [{"id": m.id, "cost": m.cost, "capability": m.capability} for m in profiles.models],
        **(extra or {}),
    }
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
