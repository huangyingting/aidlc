"""Score prompts with a trained predictor and route them with shortfall matching.

    python -m hydra_router.predict --run runs/v1 --profiles profiles.yaml "Fix the race condition in reconnect()"
    python -m hydra_router.predict --run runs/v1 --jsonl prompts/seed.jsonl --out data/pred.jsonl
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

from . import DIMS
from .collect import read_jsonl
from .routing import load_profiles, route
from .signals import PREFIX_VERSION, model_input


class Predictor:
    def __init__(self, run: str | Path, device: str = "cpu"):
        import torch
        from transformers import AutoModel, AutoTokenizer

        run = Path(run)
        self.meta = json.loads((run / "hydra.json").read_text(encoding="utf-8"))
        if self.meta.get("prefix_version") != PREFIX_VERSION:
            raise ValueError(f"{run} was trained with prefix v{self.meta.get('prefix_version')}, code has v{PREFIX_VERSION}")
        self.torch = torch
        self.device = torch.device(device)
        self.tokenizer = AutoTokenizer.from_pretrained(run / "encoder")
        self.encoder = AutoModel.from_pretrained(run / "encoder").to(self.device).eval()
        self.heads = torch.nn.Linear(self.encoder.config.hidden_size, len(DIMS))
        self.heads.load_state_dict(torch.load(run / "heads.pt", map_location=self.device))
        self.heads.to(self.device).eval()
        self.max_length = int(self.meta["max_length"])

    def score(self, texts: list[str], turns: list[int] | None = None, raw_input: bool = False,
              batch_size: int = 32) -> np.ndarray:
        if not raw_input:
            texts = [model_input(t, (turns or [1] * len(texts))[i]) for i, t in enumerate(texts)]
        out = []
        with self.torch.no_grad():
            for i in range(0, len(texts), batch_size):
                enc = self.tokenizer(texts[i:i + batch_size], truncation=True, max_length=self.max_length,
                                     padding=True, return_tensors="pt").to(self.device)
                hidden = self.encoder(**enc).last_hidden_state[:, 0]
                out.append(self.torch.sigmoid(self.heads(hidden)).float().cpu().numpy())
        return np.concatenate(out) if out else np.zeros((0, len(DIMS)))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", required=True)
    ap.add_argument("--profiles", default=None)
    ap.add_argument("--tau", type=float, default=None)
    ap.add_argument("--jsonl", default=None, help="score every prompt in this JSONL (needs 'id' and 'prompt')")
    ap.add_argument("--out", default=None)
    ap.add_argument("prompt", nargs="*")
    args = ap.parse_args(argv)

    predictor = Predictor(args.run)
    profiles = load_profiles(args.profiles) if args.profiles else None
    if args.jsonl:
        rows = read_jsonl(args.jsonl)
        preds = predictor.score([r["prompt"] for r in rows], [int(r.get("turns", 1)) for r in rows])
        out = open(args.out, "w", encoding="utf-8") if args.out else sys.stdout
        try:
            for r, p in zip(rows, preds):
                rec = {"id": r["id"], "pred": dict(zip(DIMS, map(float, p)))}
                if profiles:
                    rec["model"] = route(rec["pred"], profiles, args.tau)[0]
                out.write(json.dumps(rec, ensure_ascii=False) + "\n")
        finally:
            if args.out:
                out.close()
        return 0

    if not args.prompt:
        ap.error("give a prompt or --jsonl")
    text = " ".join(args.prompt)
    req = dict(zip(DIMS, map(float, predictor.score([text])[0])))
    print("requirements: " + "  ".join(f"{k}={v:.2f}" for k, v in req.items()))
    if profiles:
        pick, table = route(req, profiles, args.tau)
        for r in table:
            mark = "→" if r["model"] == pick else " "
            print(f" {mark} {r['model']:<22} cost={r['cost']:<8g} shortfall={r['shortfall']:.3f}"
                  f"{'' if r['eligible'] else '  (over tau)'}")
        print(f"route: {pick}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
