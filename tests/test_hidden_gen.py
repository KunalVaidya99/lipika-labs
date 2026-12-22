import importlib.util
import json
import random
from pathlib import Path
from types import SimpleNamespace

import pytest

_spec = importlib.util.spec_from_file_location(
    "lipika_hidden_gen", Path(__file__).resolve().parents[1] / "eval" / "hidden_gen" / "generate.py")
gen = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gen)


def test_valid_context_checks_slots_and_digits():
    assert gen.valid_context("Mera PAN {PAN} hai, call karo {PHONE}", ["PAN", "PHONE"])
    assert not gen.valid_context("Mera PAN {PAN} hai", ["PAN", "PHONE"])          # missing slot
    assert not gen.valid_context("Mera {PAN} {FOO}", ["PAN"])                       # unknown slot
    assert not gen.valid_context("Order 98765432 ka {PAN} bhejo", ["PAN"])          # long digit run
    assert gen.valid_context("Kal 5 baje milte hain, order 1234 aa gaya", [])


def test_pii_plan_mix():
    plan = gen.pii_plan(random.Random(1), 60)
    assert len(plan) == 60
    assert sum(1 for p in plan if not p["slots"]) == 6
    used = {s for p in plan for s in p["slots"]}
    assert set(gen.SLOTS) <= used
    assert {p["lang"] for p in plan} == {"hi", "hi-Latn", "en"}


def test_budget_stops():
    b = gen.Budget(0.01)
    with pytest.raises(SystemExit):
        b.add("claude-opus-5-5", SimpleNamespace(input_tokens=1000, output_tokens=1000))


class FakeClient:
    """Stands in for the API: writes a roman version, then checks it."""
    def __init__(self):
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

    def create(self, **kw):
        user = kw["messages"][0]["content"]
        items = [json.loads(l) for l in user.splitlines()[1:]]
        if "roman" in items[0]:
            out = [{"qid": x["qid"], "same": x["qid"] != "q2"} for x in items]
        else:
            out = [{"qid": x["qid"], "typed": "dilli kitni door h" if x["qid"] != "q3" else "दिल्ली"} for x in items]
        return SimpleNamespace(model="claude-opus-5-5", stop_reason="end_turn",
                               usage=SimpleNamespace(input_tokens=10, output_tokens=10),
                               content=[SimpleNamespace(type="text", text=json.dumps({"items": out}))])


def test_hinglish_keeps_only_checked_latin_rows(tmp_path):
    sheet = tmp_path / "s.csv"
    sheet.write_text("qid,hindi_query,answer_passage,your_query,still_answers,notes\n"
                     + "".join(f"q{i},दिल्ली कितनी दूर है,पाठ,,,\n" for i in range(4)), encoding="utf-8")
    out = tmp_path / "f.csv"
    c = gen.hinglish(FakeClient(), gen.Budget(5), sheet, out, random.Random(0))
    assert c["written"] == 3 and c["kept"] == 2  # q3 not Latin, q2 failed the check
    text = out.read_text(encoding="utf-8")
    assert "dilli kitni door h" in text and "_style" not in text.splitlines()[0]


class FakePii:
    """Writes valid messages (one near copy, one with a missing blank per batch), then checks them."""
    def __init__(self, tokens=10):
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))
        self.n, self.tokens = 0, tokens

    def create(self, **kw):
        items = [json.loads(l) for l in kw["messages"][0]["content"].splitlines()[1:]]
        if "message" in items[0]:
            out = [{"id": x["id"], "ok": "reject" not in x["message"]} for x in items]
        else:
            out = []
            for j, x in enumerate(items):
                self.n += 1
                uniq = " ".join("w" + "".join(chr(97 + int(d)) for d in str(self.n * 7 + k)) for k in range(6))
                blanks = x["blanks"] if isinstance(x["blanks"], list) else []
                text = uniq + " " + " ".join(blanks)
                if j == 1:
                    text = out[0]["message"].split("{")[0] + " ".join(blanks)
                if j == 2:
                    text += " {BROKEN}"
                if j == 3:
                    text += " reject"
                out.append({"id": x["id"], "message": text})
        return SimpleNamespace(model="claude-opus-5-5", stop_reason="end_turn",
                               usage=SimpleNamespace(input_tokens=10, output_tokens=self.tokens),
                               content=[SimpleNamespace(type="text", text=json.dumps({"items": out}))])


def _first(tmp_path):
    p = tmp_path / "old.csv"
    p.write_text("context,lang,notes\nMera number {PHONE} hai,hi-Latn,x\nreject this old one,en,x\n", encoding="utf-8")
    return p


def test_more_plan_mix():
    plan = gen.more_plan(random.Random(3), 1000)
    none = [p for p in plan if not set(p["slots"]) - set(gen.NEAR)]
    assert len(none) == 300 and 100 < sum(1 for p in none if p["slots"]) < 200
    assert {p["lang"] for p in none} == {"hi", "hi-Latn", "en"}
    assert len({p["id"] for p in plan}) == 1000


def test_pii_more_filters_and_keeps_old(tmp_path):
    out = tmp_path / "v2.csv"
    c = gen.pii_more(FakePii(), gen.Budget(3), _first(tmp_path), out, random.Random(0), n=40)
    assert c["first_60_kept"] == 1 and not c["stopped_early"]
    assert c["near_copies"] == 2 and c["bad_form"] == 2 and c["failed_check"] == 2
    assert c["kept"] == 1 + 40 - 6
    text = out.read_text(encoding="utf-8")
    assert "Mera number {PHONE} hai" in text and "reject" not in text and "BROKEN" not in text


def test_pii_more_never_passes_budget_and_saves(tmp_path):
    out, b = tmp_path / "v2.csv", gen.Budget(1.0)
    c = gen.pii_more(FakePii(tokens=7000), b, _first(tmp_path), out, random.Random(0), n=1000)
    assert c["stopped_early"] and b.cost < 1.0 and c["kept"] > 10
    assert len(out.read_text(encoding="utf-8").splitlines()) == c["kept"] + 1


def test_pii_more_survives_failed_calls(tmp_path):
    class Down:
        def __init__(self):
            self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

        def create(self, **kw):
            raise ConnectionError("private text must not be printed")
    c = gen.pii_more(Down(), gen.Budget(3), _first(tmp_path), tmp_path / "v2.csv", random.Random(0), n=1000)
    assert c["stopped_early"] and c["kept"] == 0
