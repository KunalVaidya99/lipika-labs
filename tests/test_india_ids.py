import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "synth"))
import india_ids as ids  # noqa: E402


def test_verhoeff_known_vector():
    # Classic published test vector: 236 -> check digit 3
    assert ids.verhoeff_check("236") == "3" and ids.verhoeff_valid("2363")
    assert not ids.verhoeff_valid("2364")


def test_aadhaar_valid_and_near_miss():
    r = random.Random(1)
    for _ in range(200):
        a = ids.aadhaar(r)
        assert len(a) == 12 and a[0] in "23456789" and ids.verhoeff_valid(a) and a != a[::-1]
        assert not ids.verhoeff_valid(ids.aadhaar(r, valid=False))


def test_pan_and_gstin():
    r = random.Random(2)
    for _ in range(200):
        p = ids.pan(r)
        assert re.fullmatch(r"[A-Z]{3}[PCHFATBGJL][A-Z][0-9]{4}[A-Z]", p)
        assert not re.fullmatch(r"[A-Z]{3}[PCHFATBGJL][A-Z][0-9]{4}[A-Z]", ids.pan_near_miss(r))
        g = ids.gstin(r)
        assert len(g) == 15 and g[13] == "Z" and ids.gstin_check(g[:14]) == g[14]
        b = ids.gstin(r, valid=False)
        assert ids.gstin_check(b[:14]) != b[14]


def test_gstin_check_matches_python_stdnum_rule_on_a_hand_worked_body():
    # Luhn mod 36 worked by hand for body "27AAPFU0939F1Z": independent re-implementation
    body = "27AAPFU0939F1Z"
    chars = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    total = 0
    for i, ch in enumerate(body):
        v = chars.index(ch) * (2 if i % 2 else 1)
        total += v // 36 + v % 36
    assert ids.gstin_check(body) == chars[(36 - total % 36) % 36]


def test_other_shapes():
    r = random.Random(3)
    for _ in range(100):
        assert re.fullmatch(r"[A-Z]{4}0[A-Z0-9]{6}", ids.ifsc(r))
        assert re.fullmatch(r"[a-z0-9.\-]+@[a-z]+", ids.upi_id(r))
        digits = re.sub(r"\D", "", ids.mobile(r))
        assert digits[-10] in "6789"
        assert re.fullmatch(r"[A-Z]{3}[0-9]{7}", ids.voter_id(r))
        assert ids.date_of_birth(r, "devanagari")
    assert set(ids.GENERATORS) >= {"AADHAAR", "PAN", "GSTIN", "IFSC", "UPI_ID", "PHONE",
                                   "VEHICLE_REG", "VOTER_ID", "BANK_ACCOUNT", "DATE_OF_BIRTH"}


def test_bank_codes_and_handles_are_invented():
    for real in ("SBIN", "HDFC", "ICIC", "UTIB"):
        assert real not in ids.FAKE_BANK_CODES
    for real in ("okaxis", "oksbi", "ybl", "paytm"):
        assert real not in ids.PSP_HANDLES
