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
