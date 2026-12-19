"""Generators for INVENTED Indian identifier values (brief 2.2: no real personal data).

Every value is random and only *shaped* like a real one (checksums valid where a public rule
exists). Each generator also has a near-miss form for hard negatives. Written fresh from the
public format rules cited in discovery/pii.md section 2 (python-stdnum read, not copied).

All functions take a random.Random so training and hidden builds use separate seeds.
"""
from __future__ import annotations

import random
import string

# ---------- Verhoeff (Aadhaar check digit) ----------
_D = [[0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [1, 2, 3, 4, 0, 6, 7, 8, 9, 5], [2, 3, 4, 0, 1, 7, 8, 9, 5, 6],
      [3, 4, 0, 1, 2, 8, 9, 5, 6, 7], [4, 0, 1, 2, 3, 9, 5, 6, 7, 8], [5, 9, 8, 7, 6, 0, 4, 3, 2, 1],
      [6, 5, 9, 8, 7, 1, 0, 4, 3, 2], [7, 6, 5, 9, 8, 2, 1, 0, 4, 3], [8, 7, 6, 5, 9, 3, 2, 1, 0, 4],
      [9, 8, 7, 6, 5, 4, 3, 2, 1, 0]]
_P = [[0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [1, 5, 7, 6, 2, 8, 3, 0, 9, 4], [5, 8, 0, 3, 7, 9, 6, 1, 4, 2],
      [8, 9, 1, 6, 0, 4, 3, 5, 2, 7], [9, 4, 5, 3, 1, 2, 6, 8, 7, 0], [4, 2, 8, 6, 5, 7, 3, 9, 0, 1],
      [2, 7, 9, 3, 8, 0, 6, 4, 1, 5], [7, 0, 4, 6, 9, 1, 3, 2, 5, 8]]
_INV = [0, 4, 3, 2, 1, 5, 6, 7, 8, 9]


def verhoeff_check(num: str) -> str:
    c = 0
    for i, ch in enumerate(reversed(num)):
        c = _D[c][_P[(i + 1) % 8][int(ch)]]
    return str(_INV[c])


def verhoeff_valid(num: str) -> bool:
    c = 0
    for i, ch in enumerate(reversed(num)):
        c = _D[c][_P[i % 8][int(ch)]]
    return c == 0


def aadhaar(rng: random.Random, valid: bool = True) -> str:
    """12 digits, first 2-9, Verhoeff check digit; not a palindrome. valid=False fails Verhoeff."""
    while True:
        body = str(rng.randint(2, 9)) + "".join(rng.choice(string.digits) for _ in range(10))
        good = verhoeff_check(body)
        last = good if valid else rng.choice([d for d in string.digits if d != good])
        n = body + last
        if n != n[::-1]:
            return n


# ---------- PAN ----------
PAN_HOLDER = "PCHFATBGJL"  # 4th letter: holder type


def pan(rng: random.Random, holder: str | None = None, surname_initial: str | None = None) -> str:
    """AAAPL1234C shape. The 10th letter's algorithm is unpublished, so it is random."""
    a = "".join(rng.choice(string.ascii_uppercase) for _ in range(3))
    h = holder or rng.choice(PAN_HOLDER)
    s = (surname_initial or rng.choice(string.ascii_uppercase)).upper()
    return f"{a}{h}{s}{rng.randint(0, 9999):04d}{rng.choice(string.ascii_uppercase)}"


def pan_near_miss(rng: random.Random) -> str:
    """PAN-shaped but impossible 4th letter (e.g. an invoice code)."""
    bad = rng.choice([c for c in string.ascii_uppercase if c not in PAN_HOLDER])
    p = pan(rng)
    return p[:3] + bad + p[4:]


# ---------- GSTIN (Luhn mod 36 check character) ----------
_GST_CHARS = string.digits + string.ascii_uppercase
GST_STATE_CODES = [f"{i:02d}" for i in range(1, 38)]


def gstin_check(body14: str) -> str:
    total = 0
    for i, ch in enumerate(body14):
        v = _GST_CHARS.index(ch) * (2 if i % 2 else 1)
        total += v // 36 + v % 36
    return _GST_CHARS[(36 - total % 36) % 36]


def gstin(rng: random.Random, valid: bool = True, pan_value: str | None = None) -> str:
    body = (rng.choice(GST_STATE_CODES) + (pan_value or pan(rng))
            + rng.choice(string.digits[1:] + string.ascii_uppercase) + "Z")
    good = gstin_check(body)
    last = good if valid else rng.choice([c for c in _GST_CHARS if c != good])
    return body + last


# ---------- others ----------
FAKE_BANK_CODES = ["LIPB", "ZXCB", "QWRT", "MNOP", "KLMB", "VRTX"]  # deliberately not real banks


def ifsc(rng: random.Random) -> str:
    bank = rng.choice(FAKE_BANK_CODES + ["".join(rng.choice(string.ascii_uppercase) for _ in range(4))])
    return bank + "0" + "".join(rng.choice(string.digits + string.ascii_uppercase) for _ in range(6))


PSP_HANDLES = ["okpay", "lipi", "ybank", "upix", "paynow", "axn"]  # invented handles


def upi_id(rng: random.Random, local: str | None = None) -> str:
    if local is None:
        local = rng.choice([
            "".join(rng.choice(string.ascii_lowercase) for _ in range(rng.randint(4, 9))) + str(rng.randint(1, 99)),
            mobile(rng, fmt="plain"),
        ])
    return f"{local}@{rng.choice(PSP_HANDLES)}"


def mobile(rng: random.Random, fmt: str | None = None) -> str:
    n = str(rng.randint(6, 9)) + "".join(rng.choice(string.digits) for _ in range(9))
    fmt = fmt or rng.choice(["plain", "+91", "91-", "0", "split", "dash"])
    return {"plain": n, "+91": "+91 " + n, "91-": "91-" + n, "0": "0" + n,
            "split": f"{n[:5]} {n[5:]}", "dash": f"{n[:3]}-{n[3:6]}-{n[6:]}"}[fmt]


STATE_RTO = ["MH", "DL", "KA", "TN", "UP", "WB", "GJ", "RJ", "TS", "KL", "PB", "HR", "MP", "BR"]


def vehicle_reg(rng: random.Random) -> str:
    if rng.random() < 0.1:  # Bharat series: YY BH #### XX
        return f"{rng.randint(21, 26)} BH {rng.randint(0, 9999):04d} {rng.choice(string.ascii_uppercase)}{rng.choice(string.ascii_uppercase)}"
    series = "".join(rng.choice(string.ascii_uppercase) for _ in range(rng.randint(1, 2)))
    sep = rng.choice([" ", "-", ""])
    return f"{rng.choice(STATE_RTO)}{sep}{rng.randint(1, 99):02d}{sep}{series}{sep}{rng.randint(1, 9999):04d}"


def voter_id(rng: random.Random) -> str:
    return "".join(rng.choice(string.ascii_uppercase) for _ in range(3)) + f"{rng.randint(0, 9999999):07d}"


def bank_account(rng: random.Random) -> str:
    return str(rng.randint(1, 9)) + "".join(rng.choice(string.digits) for _ in range(rng.randint(8, 15)))


HI_MONTHS = ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"]
EN_MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
             "October", "November", "December"]
_DEV_DIGITS = str.maketrans("0123456789", "०१२३४५६७८९")


def date_of_birth(rng: random.Random, script: str = "latin") -> str:
    y, m, d = rng.randint(1950, 2008), rng.randint(1, 12), rng.randint(1, 28)
    if script == "devanagari":
        s = rng.choice([f"{d} {HI_MONTHS[m - 1]} {y}", f"{d:02d}/{m:02d}/{y}"])
        return s.translate(_DEV_DIGITS) if rng.random() < 0.5 else s
    return rng.choice([f"{d:02d}/{m:02d}/{y}", f"{d:02d}-{m:02d}-{y % 100:02d}",
                       f"{d} {EN_MONTHS[m - 1]} {y}", f"{y}-{m:02d}-{d:02d}"])


def spaced(value: str, rng: random.Random) -> str:
    """Write a 12-digit number as 4-4-4 with spaces or dashes, as people do."""
    if len(value) == 12 and value.isdigit():
        sep = rng.choice([" ", "-", ""])
        return sep.join([value[:4], value[4:8], value[8:]])
    return value


def masked_aadhaar(rng: random.Random) -> str:
    return f"XXXX XXXX {aadhaar(rng)[-4:]}"


# ---------- names, addresses, emails (random combinations; no real person is meant) ----------
FIRST = [("Aarav", "आरव"), ("Vihaan", "विहान"), ("Ishita", "इशिता"), ("Meera", "मीरा"), ("Kabir", "कबीर"),
         ("Ananya", "अनन्या"), ("Rohan", "रोहन"), ("Sneha", "स्नेहा"), ("Arjun", "अर्जुन"), ("Pooja", "पूजा"),
         ("Farhan", "फ़रहान"), ("Zoya", "ज़ोया"), ("Harpreet", "हरप्रीत"), ("Lakshmi", "लक्ष्मी"), ("Devika", "देविका"),
         ("Nikhil", "निखिल"), ("Sana", "सना"), ("Tanvi", "तन्वी"), ("Yash", "यश"), ("Gaurav", "गौरव")]
LAST = [("Sharma", "शर्मा"), ("Verma", "वर्मा"), ("Iyer", "अय्यर"), ("Reddy", "रेड्डी"), ("Khan", "ख़ान"),
        ("Patel", "पटेल"), ("Gill", "गिल"), ("Nair", "नायर"), ("Mishra", "मिश्रा"), ("Das", "दास"),
        ("Joshi", "जोशी"), ("Kulkarni", "कुलकर्णी"), ("Bose", "बोस"), ("Yadav", "यादव"), ("Siddiqui", "सिद्दीक़ी")]
CITIES = [("Pune", "पुणे", "411"), ("Lucknow", "लखनऊ", "226"), ("Jaipur", "जयपुर", "302"),
          ("Indore", "इंदौर", "452"), ("Patna", "पटना", "800"), ("Nagpur", "नागपुर", "440"),
          ("Bhopal", "भोपाल", "462"), ("Kanpur", "कानपुर", "208")]


def person(rng: random.Random, script: str = "latin") -> str:
    i = 1 if script == "devanagari" else 0
    return f"{rng.choice(FIRST)[i]} {rng.choice(LAST)[i]}"


def address(rng: random.Random, script: str = "latin") -> str:
    city = rng.choice(CITIES)
    pin = city[2] + f"{rng.randint(0, 999):03d}"
    if script == "devanagari":
        return f"मकान नं. {rng.randint(1, 400)}, गली {rng.randint(1, 30)}, {city[1]} {pin}"
    return rng.choice([f"Flat {rng.randint(101, 1204)}, Lotus Residency, Sector {rng.randint(1, 60)}, {city[0]} {pin}",
                       f"H.No. {rng.randint(1, 400)}, Gali {rng.randint(1, 30)}, {city[0]} - {pin}"])


def email(rng: random.Random) -> str:
    f, l = rng.choice(FIRST)[0].lower(), rng.choice(LAST)[0].lower()
    return f"{rng.choice([f + '.' + l, f + l[:1], f + str(rng.randint(1, 99))])}@{rng.choice(['example.com', 'example.org', 'example.net'])}"


GENERATORS = {
    "AADHAAR": lambda r: spaced(aadhaar(r), r),
    "PAN": pan, "GSTIN": gstin, "IFSC": ifsc, "UPI_ID": upi_id, "PHONE": mobile,
    "VEHICLE_REG": vehicle_reg, "VOTER_ID": voter_id, "BANK_ACCOUNT": bank_account,
    "DATE_OF_BIRTH": date_of_birth, "PERSON": person, "ADDRESS": address,
    "EMAIL": lambda r: email(r),
}
NEAR_MISSES = {
    "AADHAAR": lambda r: spaced(aadhaar(r, valid=False), r),
    "PAN": pan_near_miss,
    "GSTIN": lambda r: gstin(r, valid=False),
}
