"""The reranker training code runs from start to finish on a tiny random model (skipped where torch is missing)."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WORDS = ["<pad>", "<s>", "</s>", "<unk>", "question", "answer", "other", *map(str, range(60))]


@pytest.mark.parametrize("layers, kept", [(2, 2), (0, 4)])
def test_trains_from_a_base_like_the_real_one(tmp_path, layers, kept):
    pytest.importorskip("torch")
    tf = pytest.importorskip("transformers")
    from tokenizers import Tokenizer, models, pre_tokenizers

    base, out = tmp_path / "base", tmp_path / "out"
    tf.ModernBertForMaskedLM(tf.ModernBertConfig(
        vocab_size=len(WORDS), hidden_size=32, intermediate_size=64, num_hidden_layers=4, num_attention_heads=2,
        pad_token_id=0, bos_token_id=1, eos_token_id=2, cls_token_id=1, sep_token_id=2)).save_pretrained(base)
    cfg = json.loads((base / "config.json").read_text())
    cfg.pop("layer_types", None)  # mmBERT's config is older and does not list them
    (base / "config.json").write_text(json.dumps(cfg))
    t = Tokenizer(models.WordLevel({w: i for i, w in enumerate(WORDS)}, unk_token="<unk>"))
    t.pre_tokenizer = pre_tokenizers.Whitespace()
    tf.PreTrainedTokenizerFast(tokenizer_object=t, pad_token="<pad>", unk_token="<unk>").save_pretrained(base)
    (tmp_path / "train.jsonl").write_text("".join(json.dumps(
        {"query": f"question {i}", "pos": f"answer {i}", "neg": [f"other {i + j}" for j in (1, 2, 3)], "lang": "hi"}) + "\n"
        for i in range(50)))

    r = subprocess.run([sys.executable, "train/recipes/reranker.py", "--data", str(tmp_path / "train.jsonl"), "--base", str(base),
                        "--params", json.dumps({"layers": layers, "max_steps": 3, "max_length": 64}), "--out", str(out)],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-1500:]
    assert json.loads((out / "config.json").read_text())["num_hidden_layers"] == kept
    c = subprocess.run([sys.executable, "ci/model_check.py", str(out), "--max-params", "150000000"], cwd=ROOT, capture_output=True, text=True)
    assert c.returncode == 0, c.stderr
