"""Weekly market scan (brief 6.4).  [P] protected: fixed code, run by CI.

Reads config/market_areas.yaml, queries the public Hugging Face API (no token), and writes:
  metrics/market_scan.json  - every model seen, per area, with 30-day downloads, likes,
                              last-modified, licence, parameter count
  metrics/market_scan.md    - short human summary

Usage: python ci/market_scan.py [--out metrics] [--config config/market_areas.yaml]
Only the Python standard library and PyYAML are used.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import ssl
import time
import urllib.parse
import urllib.request
from pathlib import Path

import yaml

API = "https://huggingface.co/api/models"
EXPAND = ["downloads", "likes", "lastModified", "cardData", "safetensors", "pipeline_tag"]
USER_AGENT = "lipika-labs-market-scan/1.0"
SEARCH_LIMIT = 25
INDIC_LANGS = {"hi", "bn", "te", "ta", "mr", "gu", "kn", "ml", "pa", "or", "as", "ur", "ne",
               "sa", "sd", "ks", "kok", "mai", "doi", "brx", "mni", "sat"}
INDIC_WORDS = ("indic", "hindi", "hinglish", "india", "bharat", "aadhaar", "bengali", "bangla",
               "telugu", "tamil", "marathi", "gujarati", "kannada", "malayalam", "punjabi",
               "odia", "urdu", "codemix", "code-mix", "devanagari")

try:  # python.org builds on macOS ship without CA certificates; CI runners have them.
    import certifi
    _SSL = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    _SSL = ssl.create_default_context()


def _get(url: str, retries: int = 3) -> object:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=30, context=_SSL) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if attempt == retries - 1:
                raise
        except urllib.error.URLError:
            if attempt == retries - 1:
                raise
        time.sleep(2 * (attempt + 1))
    return None


def _expand_qs() -> list[tuple[str, str]]:
    return [("expand[]", e) for e in EXPAND]


def summarise_model(raw: dict) -> dict:
    """Keep only the fields the portfolio rubric uses."""
    card = raw.get("cardData") or {}
    st = raw.get("safetensors") or {}
    lic = card.get("license")
    if isinstance(lic, list):
        lic = ",".join(map(str, lic))
    langs = card.get("language") or []
    if isinstance(langs, str):
        langs = [langs]
    return {
        "id": raw.get("id"),
        "languages": langs,
        "downloads_30d": raw.get("downloads"),
        "likes": raw.get("likes"),
        "last_modified": (raw.get("lastModified") or "")[:10] or None,
        "license": lic,
        "params": st.get("total"),
        "pipeline_tag": raw.get("pipeline_tag") or card.get("pipeline_tag"),
        "base_model": card.get("base_model"),
    }


def is_indic_focused(m: dict) -> bool:
    """True if the model targets Indian languages, not merely lists Hindi among many.

    Name says so (e.g. "indic", "hinglish"), or its card lists at most 12 languages of
    which at least a third are Indian.
    """
    if any(w in (m.get("id") or "").lower() for w in INDIC_WORDS):
        return True
    langs = [str(x).lower() for x in m.get("languages") or []]
    n_indic = sum(1 for x in langs if x in INDIC_LANGS)
    return 0 < len(langs) <= 12 and n_indic * 3 >= len(langs)


def fetch_model(model_id: str) -> dict | None:
    url = f"{API}/{model_id}?" + urllib.parse.urlencode(_expand_qs())
    raw = _get(url)
    return summarise_model(raw) if isinstance(raw, dict) else None


def search(query: dict) -> list[dict]:
    qs = [(k, str(v)) for k, v in query.items()]
    qs += [("sort", "downloads"), ("direction", "-1"), ("limit", str(SEARCH_LIMIT))]
    raw = _get(f"{API}?" + urllib.parse.urlencode(qs + _expand_qs()))
    return [summarise_model(m) for m in (raw or [])]


def scan_area(area: dict, fetch=fetch_model, find=search) -> dict:
    leaders, missing = [], []
    for mid in area.get("global_leaders", []):
        m = fetch(mid)
        (leaders.append(m) if m else missing.append(mid))
    leader_ids = {m["id"] for m in leaders}
    indic: dict[str, dict] = {}
    for q in area.get("indic_queries", []):
        for m in find(q):
            if m["id"] and m["id"] not in leader_ids:
                indic.setdefault(m["id"], {**m, "found_by": []})["found_by"].append(q)
    hits = sorted(indic.values(), key=lambda m: m["downloads_30d"] or 0, reverse=True)
    tasks = set(area.get("tasks") or [])

    def relevant(m: dict) -> bool:
        return is_indic_focused(m) and (not tasks or m.get("pipeline_tag") in tasks)

    indic_list = [m for m in hits if relevant(m)]
    other_tagged = [m for m in hits if not relevant(m)]
    dl = [m["downloads_30d"] or 0 for m in leaders]
    idl = [m["downloads_30d"] or 0 for m in indic_list]
    return {
        "title": area.get("title"),
        "summary": {
            "leaders_downloads_30d_total": sum(dl),
            "leaders_downloads_30d_max": max(dl, default=0),
            "indic_models_found": len(indic_list),
            "indic_best_downloads_30d": max(idl, default=0),
            "indic_models_over_1000_30d": sum(1 for d in idl if d >= 1000),
        },
        "global_leaders": leaders,
        "global_leaders_missing": missing,
        "indic_models": indic_list,
        "other_hits_not_indic_focused": other_tagged,
    }


def to_markdown(scan: dict) -> str:
    lines = [f"# Market scan — {scan['date']}", "",
             "Downloads = Hugging Face 30-day count (noisy; see brief section 3).", ""]
    for key, a in scan["areas"].items():
        s = a["summary"]
        lines += [f"## {key}: {a['title']}", "",
                  f"- Global leaders: max {s['leaders_downloads_30d_max']:,}/month, "
                  f"total {s['leaders_downloads_30d_total']:,}/month",
                  f"- Indian-language models found: {s['indic_models_found']}; best "
                  f"{s['indic_best_downloads_30d']:,}/month; "
                  f"{s['indic_models_over_1000_30d']} over 1,000/month", ""]
        if a["global_leaders_missing"]:
            lines += [f"- Leader ids not found: {', '.join(a['global_leaders_missing'])}", ""]
        lines += ["| Model | Group | Params | Licence | 30d downloads | Likes | Modified |",
                  "| --- | --- | --- | --- | --- | --- | --- |"]
        for grp, models in (("leader", a["global_leaders"]), ("indic", a["indic_models"][:12])):
            for m in models:
                p = f"{m['params'] / 1e6:.0f}M" if m["params"] else "?"
                lines.append(f"| `{m['id']}` | {grp} | {p} | {m['license'] or '?'} | "
                             f"{(m['downloads_30d'] or 0):,} | {m['likes'] or 0} | "
                             f"{m['last_modified'] or '?'} |")
        lines.append("")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config/market_areas.yaml")
    ap.add_argument("--out", default="metrics")
    args = ap.parse_args()
    cfg = yaml.safe_load(Path(args.config).read_text())
    scan = {"date": dt.date.today().isoformat(), "source": API,
            "areas": {k: scan_area(v) for k, v in cfg["areas"].items()}}
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "market_scan.json").write_text(json.dumps(scan, indent=1, ensure_ascii=False) + "\n")
    (out / "market_scan.md").write_text(to_markdown(scan))
    for k, a in scan["areas"].items():
        print(k, a["summary"])


if __name__ == "__main__":
    main()
