"""Reranker training recipe v1: one right passage against several wrong ones (see train/contract.md).

For each question the model scores the right passage and its wrong passages together, and is trained to give the right
one the highest score (softmax cross-entropy over the group). A small part of the training questions is held out to watch
for over-fitting; it is never a test set.
"""
import argparse
import json
import math
import random
import time
from pathlib import Path

import torch
from transformers import AutoConfig, AutoModelForSequenceClassification, AutoTokenizer

DEFAULTS = {"epochs": 3, "max_steps": 0, "groups_per_batch": 4, "accumulate": 4, "learning_rate": 3e-5, "warmup": 0.1,
            "weight_decay": 0.01, "max_length": 512, "layers": 0, "seed": 1, "held_out": 0.02}


def read(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def split(rows, share, seed):
    """Hold out whole questions, so a question is never on both sides."""
    questions = sorted({r["query"] for r in rows})
    random.Random(seed).shuffle(questions)
    out = set(questions[:max(1, int(len(questions) * share))])
    return [r for r in rows if r["query"] not in out], [r for r in rows if r["query"] in out]


def config_of(base, layers):
    """One score per pair. Practice runs keep only the first layers; newer transformers versions also list each
    layer's type and refuse a list that is longer than the model."""
    config = AutoConfig.from_pretrained(base, num_labels=1)
    if not layers:
        return config
    d = {**config.to_dict(), "num_hidden_layers": layers}
    if d.get("layer_types"):
        d["layer_types"] = d["layer_types"][:layers]
    return type(config).from_dict(d)


def batch_of(rows, tok, max_length, device):
    queries, passages = [], []
    for r in rows:
        group = [r["pos"], *r["neg"]]
        queries += [r["query"]] * len(group)
        passages += group
    enc = tok(queries, passages, truncation="only_second", max_length=max_length, padding=True, return_tensors="pt")
    return {k: v.to(device) for k, v in enc.items() if k in ("input_ids", "attention_mask")}


def loss_of(model, rows, tok, p, device):
    size = 1 + len(rows[0]["neg"])
    with torch.autocast(device.type, dtype=torch.float16, enabled=device.type == "cuda"):
        scores = model(**batch_of(rows, tok, p["max_length"], device)).logits
    scores = scores.float().view(len(rows), size)
    return torch.nn.functional.cross_entropy(scores, torch.zeros(len(rows), dtype=torch.long, device=device)), scores


def held_out_loss(model, rows, tok, p, device):
    model.eval()
    total = right = 0.0
    with torch.no_grad():
        for i in range(0, len(rows), p["groups_per_batch"]):
            part = rows[i:i + p["groups_per_batch"]]
            loss, scores = loss_of(model, part, tok, p, device)
            total += loss.item() * len(part)
            right += (scores.argmax(1) == 0).sum().item()
    model.train()
    return {"loss": round(total / len(rows), 4), "right_passage_first": round(right / len(rows), 4)}


def main():
    ap = argparse.ArgumentParser()
    for x in ("--data", "--base", "--params", "--out"):
        ap.add_argument(x, required=True)
    a = ap.parse_args()
    p = {**DEFAULTS, **json.loads(a.params)}
    if set(p) != set(DEFAULTS):
        raise SystemExit(f"unknown settings: {sorted(set(p) - set(DEFAULTS))}")
    t0 = time.time()
    torch.manual_seed(p["seed"])
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    tok = AutoTokenizer.from_pretrained(a.base)
    config = config_of(a.base, int(p["layers"]))
    model = AutoModelForSequenceClassification.from_pretrained(a.base, config=config, dtype=torch.float32).to(device)
    train, held = split(read(a.data), p["held_out"], p["seed"])
    per_epoch = math.ceil(len(train) / (p["groups_per_batch"] * p["accumulate"]))
    steps = int(p["max_steps"] or per_epoch * p["epochs"])
    decay = [w for n, w in model.named_parameters() if w.ndim > 1]
    plain = [w for n, w in model.named_parameters() if w.ndim <= 1]
    opt = torch.optim.AdamW([{"params": decay, "weight_decay": p["weight_decay"]}, {"params": plain, "weight_decay": 0.0}],
                            lr=p["learning_rate"])
    warm = max(1, int(steps * p["warmup"]))
    plan = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min((s + 1) / warm, max(0.0, (steps - s) / max(1, steps - warm))))
    scaler = torch.amp.GradScaler(device.type, enabled=device.type == "cuda")
    log = {"settings": p, "rows": len(train), "held_out_rows": len(held), "steps": steps,
           "gpu": torch.cuda.get_device_name(0) if device.type == "cuda" else "none",
           "torch": torch.__version__, "before": held_out_loss(model, held, tok, p, device), "loss": []}
    rng, queue, running = random.Random(p["seed"]), [], 0.0
    model.train()
    for step in range(1, steps + 1):
        for _ in range(p["accumulate"]):
            if len(queue) < p["groups_per_batch"]:
                queue = rng.sample(train, len(train))
            part, queue = queue[:p["groups_per_batch"]], queue[p["groups_per_batch"]:]
            loss, _ = loss_of(model, part, tok, p, device)
            scaler.scale(loss / p["accumulate"]).backward()
            running += loss.item() / p["accumulate"]
        scaler.unscale_(opt)
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        scaler.step(opt)
        scaler.update()
        opt.zero_grad(set_to_none=True)
        plan.step()
        if step % max(1, steps // 20) == 0:
            log["loss"].append([step, round(running / max(1, steps // 20), 4)])
            print(f"step {step} of {steps}, loss {log['loss'][-1][1]}", flush=True)
            running = 0.0
    log["after"] = held_out_loss(model, held, tok, p, device)
    log["minutes"] = round((time.time() - t0) / 60, 1)
    out = Path(a.out)
    model.save_pretrained(out)
    tok.save_pretrained(out)
    (out / "train_log.json").write_text(json.dumps(log, indent=1) + "\n")


if __name__ == "__main__":
    main()
