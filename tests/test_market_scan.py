import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ci"))

import market_scan as ms  # noqa: E402


def _raw(mid, dl, lic="apache-2.0", params=100_000_000):
    return {"id": mid, "downloads": dl, "likes": 1, "lastModified": "2026-12-01T00:00:00Z",
            "cardData": {"license": lic}, "safetensors": {"total": params}}


def test_summarise_model_keeps_rubric_fields():
    m = ms.summarise_model(_raw("a/b", 42, lic=["mit"]))
    assert m == {"id": "a/b", "languages": [], "downloads_30d": 42, "likes": 1, "last_modified": "2026-12-01",
                 "license": "mit", "params": 100_000_000, "pipeline_tag": None, "base_model": None}


def test_scan_area_separates_leaders_and_dedupes_indic():
    leaders = {"g/one": ms.summarise_model(_raw("g/one", 1000))}
    hits = {"q1": [_raw("g/one", 1000), _raw("i/x-hindi", 5)],
            "q2": [_raw("i/x-hindi", 5), _raw("i/y-indic", 2000), _raw("big/multi", 9000)]}
    area = {"title": "t", "global_leaders": ["g/one", "g/missing"],
            "indic_queries": [{"search": "q1"}, {"search": "q2"}]}
    out = ms.scan_area(area, fetch=leaders.get,
                       find=lambda q: [ms.summarise_model(r) for r in hits[q["search"]]])
    assert [m["id"] for m in out["global_leaders"]] == ["g/one"]
    assert out["global_leaders_missing"] == ["g/missing"]
    assert [m["id"] for m in out["indic_models"]] == ["i/y-indic", "i/x-hindi"]  # sorted
    assert [m["id"] for m in out["other_hits_not_indic_focused"]] == ["big/multi"]
    assert len(out["indic_models"][1]["found_by"]) == 2
    assert out["summary"]["indic_models_over_1000_30d"] == 1
    assert "g/one" in ms.to_markdown({"date": "d", "areas": {"r": out}})


def test_is_indic_focused():
    assert ms.is_indic_focused({"id": "x/hinglish-intent", "languages": []})
    assert ms.is_indic_focused({"id": "x/model", "languages": ["hi", "en", "bn"]})
    assert not ms.is_indic_focused({"id": "x/model", "languages": ["hi"] + ["en"] * 20})
    assert not ms.is_indic_focused({"id": "x/model", "languages": ["en", "de", "fr", "hi"]})


def test_tasks_filter_moves_other_tasks_out():
    raw = [_raw("i/a-indic", 10), {**_raw("i/b-indic", 20), "pipeline_tag": "text-generation"}]
    for r in raw[:1]:
        r["pipeline_tag"] = "token-classification"
    area = {"title": "t", "tasks": ["token-classification"], "indic_queries": [{"search": "q"}]}
    out = ms.scan_area(area, fetch=lambda _: None, find=lambda q: [ms.summarise_model(r) for r in raw])
    assert [m["id"] for m in out["indic_models"]] == ["i/a-indic"]
    assert [m["id"] for m in out["other_hits_not_indic_focused"]] == ["i/b-indic"]
