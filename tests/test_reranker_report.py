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


def test_merge_skips_non_result_json(tmp_path):
    (tmp_path / "run_info.json").write_text('{"gpu": "T4"}')
    f = _shard(tmp_path, "m/a", "all", [{"set": "miracl", "lang": "hi", "slice": "native", "qid": "x", "ndcg10": 1.0}])
    out = report.merge(sorted(tmp_path.glob("*.json")), {"miracl"})
    assert list(out) == ["m/a"] and out["m/a"]["complete"]


def test_kaggle_bundle_self_extracts(tmp_path, monkeypatch):
    import runpy
    import sys as _s
    from pathlib import Path as P
    _s.path.insert(0, str(P(__file__).resolve().parents[1] / "ci"))
    import kaggle as kg
    monkeypatch.setenv("KAGGLE_USERNAME", "someone")
    src = tmp_path / "a.txt"
    src.write_text("hello")
    monkeypatch.chdir(tmp_path)
    out = kg.bundle("slug-x", ["a.txt"], "cat a.txt", tmp_path / "k", max_hours=1)
    meta = __import__("json").loads((out / "kernel-metadata.json").read_text())
    assert meta["id"] == "someone/slug-x" and meta["is_private"] and meta["enable_gpu"]
    code = (out / "run.py").read_text().replace("/kaggle/working/src", str(tmp_path / "x"))
    (out / "run2.py").write_text(code)
    try:
        runpy.run_path(str(out / "run2.py"))
    except SystemExit as e:
        assert e.code == 0
    assert (tmp_path / "x" / "a.txt").read_text() == "hello"
