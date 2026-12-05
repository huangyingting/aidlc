"""Fine-tune ModernBERT with four sigmoid heads on the collected requirement labels.

    python -m hydra_router.train --labeled data/labeled.jsonl --out runs/v1

Architecture and recipe follow the paper (section 3.1): [CLS] -> dropout(0.1) -> K=4 linear
heads -> sigmoid; per-dimension weighted binary cross-entropy on soft labels; 512-token cap;
5 epochs, batch 32, lr 2e-5, cosine schedule with 10% warmup, weight decay 0.01, seed 42.
Writes the best checkpoint (lowest validation MAE), metrics.json and pred_test.jsonl.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import sys
import time
from pathlib import Path

import numpy as np

from . import DIMS
from .collect import ROOT, read_jsonl
from .metrics import dimension_metrics, format_metrics
from .signals import PREFIX_VERSION, model_input

BASE_MODEL = "answerdotai/ModernBERT-base"


def split_of(row_id: str, val_frac: float, test_frac: float) -> str:
    """Deterministic split by id hash, so re-collecting more data never moves old rows."""
    h = int(hashlib.sha256(row_id.encode("utf-8")).hexdigest()[:8], 16) / 0xFFFFFFFF
    if h < test_frac:
        return "test"
    if h < test_frac + val_frac:
        return "val"
    return "train"


def load_rows(paths: list[str], val_frac: float, test_frac: float) -> dict[str, list[dict]]:
    splits = {"train": [], "val": [], "test": []}
    for p in paths:
        for row in read_jsonl(p):
            item = {
                "id": row["id"],
                "text": model_input(row["prompt"], int(row.get("turns", 1))),
                "labels": [float(row["labels"][k]) for k in DIMS],
            }
            splits[row.get("split") or split_of(row["id"], val_frac, test_frac)].append(item)
    return splits


def build_model(base_model: str, dropout: float = 0.1):
    import torch
    from torch import nn
    from transformers import AutoModel

    class HydraPredictor(nn.Module):
        def __init__(self, encoder):
            super().__init__()
            self.encoder = encoder
            self.dropout = nn.Dropout(dropout)
            # K independent linear heads (K x (hidden + 1) params) packed into one Linear layer.
            self.heads = nn.Linear(encoder.config.hidden_size, len(DIMS))

        def forward(self, input_ids, attention_mask):
            hidden = self.encoder(input_ids=input_ids, attention_mask=attention_mask).last_hidden_state
            return self.heads(self.dropout(hidden[:, 0]))

    return HydraPredictor(AutoModel.from_pretrained(base_model)), torch


def batches(items: list[dict], size: int, shuffle: bool, rng: random.Random):
    idx = list(range(len(items)))
    if shuffle:
        rng.shuffle(idx)
    for i in range(0, len(idx), size):
        yield [items[j] for j in idx[i:i + size]]


def predict(model, tokenizer, torch, texts: list[str], max_length: int, batch_size: int, device) -> np.ndarray:
    model.eval()
    out = []
    with torch.no_grad():
        for i in range(0, len(texts), batch_size):
            enc = tokenizer(texts[i:i + batch_size], truncation=True, max_length=max_length, padding=True,
                            return_tensors="pt").to(device)
            out.append(torch.sigmoid(model(enc["input_ids"], enc["attention_mask"])).float().cpu().numpy())
    return np.concatenate(out) if out else np.zeros((0, len(DIMS)))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--labeled", nargs="+", default=[str(ROOT / "data" / "labeled.jsonl")])
    ap.add_argument("--out", default=str(ROOT / "runs" / "latest"))
    ap.add_argument("--base-model", default=BASE_MODEL)
    ap.add_argument("--max-length", type=int, default=512)
    ap.add_argument("--epochs", type=int, default=5)
    ap.add_argument("--batch-size", type=int, default=32)
    ap.add_argument("--lr", type=float, default=2e-5)
    ap.add_argument("--warmup", type=float, default=0.10)
    ap.add_argument("--weight-decay", type=float, default=0.01)
    ap.add_argument("--dim-weights", nargs=4, type=float, default=(1.0, 1.0, 1.0, 1.0), metavar=DIMS)
    ap.add_argument("--val-frac", type=float, default=0.10)
    ap.add_argument("--test-frac", type=float, default=0.10)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--max-steps", type=int, default=None, help="stop early (smoke tests)")
    args = ap.parse_args(argv)

    splits = load_rows(args.labeled, args.val_frac, args.test_frac)
    print({k: len(v) for k, v in splits.items()})
    if not splits["train"]:
        raise SystemExit("no training rows")

    from transformers import AutoTokenizer, get_cosine_schedule_with_warmup

    random.seed(args.seed)
    np.random.seed(args.seed)
    model, torch = build_model(args.base_model)
    torch.manual_seed(args.seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model.to(device)
    tokenizer = AutoTokenizer.from_pretrained(args.base_model)

    steps_per_epoch = math.ceil(len(splits["train"]) / args.batch_size)
    total = steps_per_epoch * args.epochs if args.max_steps is None else min(args.max_steps, steps_per_epoch * args.epochs)
    no_decay = ("bias", "LayerNorm.weight", "norm.weight")
    groups = [
        {"params": [p for n, p in model.named_parameters() if not any(x in n for x in no_decay)], "weight_decay": args.weight_decay},
        {"params": [p for n, p in model.named_parameters() if any(x in n for x in no_decay)], "weight_decay": 0.0},
    ]
    opt = torch.optim.AdamW(groups, lr=args.lr)
    sched = get_cosine_schedule_with_warmup(opt, int(args.warmup * total), total)
    alpha = torch.tensor(args.dim_weights, device=device)
    bce = torch.nn.BCEWithLogitsLoss(reduction="none")
    use_amp = device.type == "cuda"
    scaler = torch.amp.GradScaler("cuda", enabled=use_amp)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed)
    eval_split = "val" if splits["val"] else "train"
    best, step, history, started = math.inf, 0, [], time.monotonic()
    for epoch in range(1, args.epochs + 1):
        model.train()
        losses = []
        for batch in batches(splits["train"], args.batch_size, True, rng):
            enc = tokenizer([b["text"] for b in batch], truncation=True, max_length=args.max_length, padding=True,
                            return_tensors="pt").to(device)
            target = torch.tensor([b["labels"] for b in batch], device=device)
            with torch.autocast(device_type=device.type, dtype=torch.float16, enabled=use_amp):
                logits = model(enc["input_ids"], enc["attention_mask"])
            loss = (bce(logits.float(), target) * alpha).sum(dim=1).div(alpha.sum()).mean()
            opt.zero_grad(set_to_none=True)
            scaler.scale(loss).backward()
            scaler.unscale_(opt)
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            scaler.step(opt)
            scaler.update()
            sched.step()
            losses.append(loss.item())
            step += 1
            if args.max_steps is not None and step >= args.max_steps:
                break
        items = splits[eval_split]
        preds = predict(model, tokenizer, torch, [i["text"] for i in items], args.max_length, args.batch_size, device)
        m = dimension_metrics(preds, np.array([i["labels"] for i in items]))
        mae = m["mean_mae"]["value"]
        history.append({"epoch": epoch, "train_loss": float(np.mean(losses)) if losses else None, f"{eval_split}_mae": mae})
        print(f"epoch {epoch}: loss={history[-1]['train_loss']:.4f} {eval_split} MAE={mae:.4f} ({time.monotonic() - started:.0f}s)")
        if mae < best:
            best = mae
            model.encoder.save_pretrained(out / "encoder")
            tokenizer.save_pretrained(out / "encoder")
            torch.save(model.heads.state_dict(), out / "heads.pt")
        if args.max_steps is not None and step >= args.max_steps:
            break

    meta = {"base_model": args.base_model, "dims": list(DIMS), "max_length": args.max_length, "dropout": 0.1,
            "prefix_version": PREFIX_VERSION, "best_eval_mae": best, "eval_split": eval_split, "history": history,
            "sizes": {k: len(v) for k, v in splits.items()}, "args": vars(args)}
    (out / "hydra.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    from .predict import Predictor  # reload the best checkpoint for the test report

    predictor = Predictor(out, device=str(device))
    test = splits["test"] or splits[eval_split]
    preds = predictor.score([t["text"] for t in test], raw_input=True)
    metrics = dimension_metrics(preds, np.array([t["labels"] for t in test]))
    print(("test" if splits["test"] else eval_split) + " metrics:\n" + format_metrics(metrics))
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    with open(out / "pred_test.jsonl", "w", encoding="utf-8") as f:
        for t, p in zip(test, preds):
            f.write(json.dumps({"id": t["id"], "pred": dict(zip(DIMS, map(float, p)))}) + "\n")
    print(f"saved {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
