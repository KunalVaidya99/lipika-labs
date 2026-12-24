"""Overlap check (brief 6.5): no test question and no test answer may be in the training data.
[P] protected: fixed code, run by CI. It reads the hidden tests, so it prints and writes counts only.

A training row is a match when
  same question   its question equals a test question after normalising (case, punctuation, spacing)
  near question   the two questions share at least 80% of their 3-letter pieces
  same meaning    an embedding model puts the two questions at a similarity of at least MEANING
  test answer     one of its passages is an answer passage of a test question, or shares half of its
                  13-word pieces with one (passages of fewer than 13 words: exact match)

`clean` removes matching rows while the data is built. `check` is a separate pass on the final file:
any match left blocks the run. A row that was planted or slipped in after cleaning is caught there.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter, defaultdict

NEAR, GRAM, SHARE = 0.8, 13, 0.5
MEANING = 0.95
MEANING_MODEL = "intfloat/multilingual-e5-small"
KINDS = ("same question", "near question", "same meaning", "test answer")


def norm(text: str) -> str:
    """Letters, digits and vowel signs only, one space between words, zero-width characters gone."""
    t = unicodedata.normalize("NFKC", text).casefold()
    t = "".join(c if unicodedata.category(c)[0] in "LMN" else "" if unicodedata.category(c) == "Cf" else " " for c in t)
    return re.sub(r" +", " ", t).strip()


def pieces(text: str) -> set[str]:
    t = f"  {text}  "
    return {t[i:i + 3] for i in range(len(t) - 2)}


def grams(text: str) -> set[int]:
    w = text.split()
    return {hash(tuple(w[i:i + GRAM])) for i in range(len(w) - GRAM + 1)}


class Tests:
    """Every test list: [{"set", "query", "answers": [text]}]. `embed` turns questions into unit vectors."""

    def __init__(self, items: list[dict], embed=None):
        import numpy as np
        self.np, self.embed = np, embed
        self.sets = Counter(t["set"] for t in items)
        self.set_of = [t["set"] for t in items]
        queries = [norm(t["query"]) for t in items]
        self.exact = {q: i for i, q in enumerate(queries)}
        sets = [pieces(q) for q in queries]
        self.size = np.array([len(s) for s in sets] or [0])
        post: dict[str, list[int]] = defaultdict(list)
        for i, s in enumerate(sets):
            for g in s:
                post[g].append(i)
        self.post = {g: np.array(v) for g, v in post.items()}
        self.vec = embed([t["query"] for t in items]) if embed and items else None
        self.answers: dict[str, int] = {}
        self.gram: dict[int, list[int]] = defaultdict(list)
        self.gram_n, self.answer_set = [], []
        for i, t in enumerate(items):
            for a in t["answers"]:
                a = norm(a)
                if a in self.answers:
                    continue
                self.answers[a] = i
                g = grams(a)
                for x in g:
                    self.gram[x].append(len(self.gram_n))
                self.gram_n.append(len(g))
                self.answer_set.append(i)

    def question(self, q: str) -> tuple[str, int] | None:
        q = norm(q)
        if q in self.exact:
            return KINDS[0], self.exact[q]
        s = pieces(q)
        hits = [self.post[g] for g in s if g in self.post]
        if hits:
            both = self.np.bincount(self.np.concatenate(hits), minlength=len(self.size))
            j = both / (self.size + len(s) - both)
            i = int(j.argmax())
            if j[i] >= NEAR:
                return KINDS[1], i
        return None

    def passage(self, p: str) -> tuple[str, int] | None:
        p = norm(p)
        if p in self.answers:
            return KINDS[3], self.answers[p]
        g = grams(p)
        c = Counter(i for x in g for i in self.gram.get(x, ()))
        for i, n in c.items():
            if n >= SHARE * min(len(g), self.gram_n[i]):
                return KINDS[3], self.answer_set[i]
        return None

    def matches(self, rows: list[dict]) -> list[tuple[str, str] | None]:
        """For each row, the first (kind, test set) it matches."""
        seen: dict[str, tuple[str, int] | None] = {}
        out: list = []
        for r in rows:
            m = self.question(r["query"])
            for p in (r["pos"], *r["neg"]) if m is None else ():
                if p not in seen:
                    seen[p] = self.passage(p)
                m = m or seen[p]
            out.append(m)
        if self.vec is not None:
            left = [i for i, m in enumerate(out) if m is None]
            texts = sorted({rows[i]["query"] for i in left})
            near = {}
            for k in range(0, len(texts), 1000):
                sim = self.embed(texts[k:k + 1000]) @ self.vec.T
                near.update({t: int(s.argmax()) for t, s in zip(texts[k:k + 1000], sim) if s.max() >= MEANING})
            for i in left:
                if rows[i]["query"] in near:
                    out[i] = (KINDS[2], near[rows[i]["query"]])
        return [m and (m[0], self.set_of[m[1]]) for m in out]


def count(found: list) -> dict:
    c = Counter(m for m in found if m)
    return {"rows": len(found), "matched": sum(c.values()),
            "by_kind": {k: sum(n for (kind, _), n in c.items() if kind == k) for k in KINDS}}


def clean(rows: list[dict], tests: Tests) -> tuple[list[dict], dict]:
    found = tests.matches(rows)
    return [r for r, m in zip(rows, found) if not m], count(found)


def check(rows: list[dict], tests: Tests) -> dict:
    """The blocking pass. passed is False if anything matches or a part of the check could not run."""
    n = count(tests.matches(rows))
    whole = tests.vec is not None and bool(rows) and bool(tests.sets)
    return {"passed": whole and n["matched"] == 0, "meaning_check_ran": tests.vec is not None, **n,
            "tests": dict(sorted(tests.sets.items())),
            "rules": {"near_question": NEAR, "same_meaning": MEANING, "meaning_model": MEANING_MODEL,
                      "words_per_piece": GRAM, "answer_share": SHARE}}


def embedder(name: str = MEANING_MODEL):
    from sentence_transformers import SentenceTransformer
    m = SentenceTransformer(name, device="cpu")
    return lambda texts: m.encode([f"query: {t}" for t in texts], batch_size=128, normalize_embeddings=True,
                                  show_progress_bar=False)
