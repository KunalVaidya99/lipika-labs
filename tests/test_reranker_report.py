import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval" / "reranker"))
import report  # noqa: E402


def _shard(tmp, model, sets, rows, secs=1.0):
    p = tmp / f"{model.replace('/', '_')}-{sets.replace(',', '_')}.json"
    p.write_text(json.dumps({"model": model, "sets": sets, "seconds": secs, "pairs": 10,
                             "params": 100e6, "per_query": rows}))
    return p


def test_merge_marks_incomplete_and_recomputes(tmp_path):
    q = lambda s, v: {"set": s, "lang": "hi", "slice": "native", "qid": s + str(v), "ndcg10": v}  # noqa: E731
    files = [_shard(tmp_path, "m/a", "miracl", [q("miracl", 1.0)]),
             _shard(tmp_path, "m/a", "indicqa", [q("indicqa", 0.5)]),
             _shard(tmp_path, "m/b", "miracl", [q("miracl", 0.2)])]
    out = report.merge(files, {"miracl", "indicqa"})
    assert out["m/a"]["complete"] and out["m/a"]["ndcg10_macro"] == 0.75
    assert not out["m/b"]["complete"] and out["m/b"]["missing_sets"] == ["indicqa"]
    md = report.table(out)
    assert "incomplete: indicqa" in md and md.index("m/a") < md.index("m/b")
