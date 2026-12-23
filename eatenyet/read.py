"""What the model is asked to do, and the ordinary code that does the rest.

The model only copies terms out of the document, exactly as written. Turning "INR 4.5 crore" into 45000000,
checking the copy against the source and doing the arithmetic are all plain code.
"""
import json
import re
from collections import Counter
from fractions import Fraction as Fr

T = lambda d: {"type": ["string", "null"], "description": d}
FIELDS = {
    "round": {
        "founder_shares": ("num", "equity shares held by the founders"), "granted_options": ("num", "options granted and outstanding"),
        "unissued_pool": ("num", "option pool shares reserved but not yet granted"), "pre_money": ("money", "pre-money valuation now in force"),
        "new_money": ("money", "amount new investors subscribe"), "pool_post": ("pct", "target ungranted pool, % of capital after the new money"),
        "safe_amount": ("money", "SAFE amount"), "safe_cap": ("money", "SAFE valuation cap now in force"), "safe_discount": ("pct0", "SAFE discount, or \"none\" if it has no discount"),
        "note_principal": ("money?", "convertible note principal, or \"none\" if there is no note"), "note_rate": ("pct?", "note interest rate a year"),
        "note_issued": ("year?", "date the note was issued"), "note_closing": ("year?", "date the note converts"),
        "note_cap": ("money?", "note: amount divided by the Existing Capitalisation"), "note_discount": ("pct?", "note discount to the round price")},
    "exit": {
        "proceeds": ("money", "net sale proceeds now in force"), "common_shares": ("num", "equity shares in issue, not counting preferred"),
        "a_invested": ("money", "Series A amount invested"), "a_shares": ("num", "Series A preferred shares"), "a_multiple": ("x", "Series A liquidation preference multiple"),
        "a_participation": ("enum", "after its preference, Series A shares further: none, full (without limit) or capped"), "a_cap": ("x?", "Series A total cap multiple, or \"none\" if not capped"),
        "b_invested": ("money", "Series B amount invested"), "b_shares": ("num", "Series B preferred shares"), "b_multiple": ("x", "Series B liquidation preference multiple now in force"),
        "b_participation": ("enum", "after its preference, Series B shares further: none, full (without limit) or capped"), "b_cap": ("x?", "Series B total cap multiple, or \"none\" if not capped"),
        "ranking": ("rank", "\"b_first\" if Series B is paid before Series A, \"equal\" if they rank equally")},
    "fund": {
        "contribution_1": ("money", "first contribution of the Limited Partners"), "date_1": ("year", "date of the first contribution"),
        "contribution_2": ("money", "second contribution"), "date_2": ("year", "date of the second contribution"),
        "distribution": ("money", "amount distributed"), "date_paid": ("year", "date of the distribution"), "pref_rate": ("pct", "preferred return a year now in force"),
        "catch_up": ("pct", "share of the catch-up step paid to the General Partner (\"100%\" if entirely)"), "carry": ("pct", "carried interest percentage now in force")},
    "antidil": {
        "preferred_shares": ("num", "CCPS held by the investor"), "old_price": ("money", "conversion price now in force before the new issue"),
        "shares_before": ("num", "fully diluted share capital before the new issue"), "new_money": ("money", "money raised by the new issue"),
        "new_price": ("money", "price of each new share now in force"), "method": ("method", "\"ratchet\" if the price drops to the new issue price, \"weighted\" if weighted average")},
}
ENUM = {"enum": ["none", "full", "capped"], "rank": ["b_first", "equal"], "method": ["ratchet", "weighted"]}
ASKS = {
    "round": {"price_per_share": "Series A price per share", "founders_pct": "founders' percentage of the fully diluted capital after the new money"},
    "exit": {"common_payout": "total paid to equity shares (excluding converted preferred)", "series_a_payout": "total paid to the Series A holders"},
    "fund": {"gp_carry": "total paid to the General Partner", "lp_total": "total paid to the Limited Partners"},
    "antidil": {"conversion_price": "new conversion price", "extra_shares": "additional equity shares the investor can now claim on conversion"},
}


RULES = ("Copy each value exactly as the document writes it, with its currency and unit. If a later clause changes a term, use the changed value. "
         "Ignore other funds, lapsed offers and withdrawn proposals. If the document does not state a value, write null. Never guess and never calculate.")


def document(d):
    return f"DOCUMENT\n{d['text']}\n\n"


def ask_terms(d):
    lines = "\n".join(f'- "{k}": {desc}' for k, (_, desc) in FIELDS[d["family"]].items())
    return f"Extract these terms as one JSON object:\n{lines}\n\n{RULES}"


CHANGE_KEYS = ["changing_clause", "is_it_in_force", "field", "new_figure"]


def ask_change(d):
    names = ", ".join(FIELDS[d["family"]])
    return ("Is there a clause that replaces a figure set by an earlier clause of this same document, such as an amendment or a side letter? "
            "A lapsed offer, a withdrawn proposal, an earlier round or another fund is not a replacement. Answer with one JSON object: "
            "\"changing_clause\": the first word or two of that clause, or null; \"is_it_in_force\": \"yes\" or \"no\"; "
            f"\"field\": the term it replaces, one of: {names}; \"new_figure\": the replacement figure copied exactly. Use null if there is none.")


def ask_bare(d):
    asks = "\n".join(f'- "{k}": {v}' for k, v in ASKS[d["family"]].items())
    return (f"Work out:\n{asks}\n\nUse the terms now in force. Think step by step, briefly. Then finish with one JSON object on the last line, "
            'with plain numbers in full (no units, no commas). If the document leaves out a term you need, finish with {"missing": "<the term>"} instead.')


class Bad(Exception):
    """A value that ordinary code refuses to accept."""


def number(s, kind):
    s = s.strip().lower()
    if kind == "year":
        m = re.search(r"\b(20\d\d)\b", s)
        if not m:
            raise Bad(f"no year in '{s}'")
        return int(m.group(1))
    m = re.search(r"\d[\d,]*(?:\.\d+)?", s)
    if not m:
        raise Bad(f"no number in '{s}'")
    n = Fr(m.group(0).replace(",", ""))
    if kind == "pct":
        if "%" not in s and "per cent" not in s:
            raise Bad(f"no % in '{s}'")
        return n / 100
    for word, mult in (("crore", 10 ** 7), ("lakh", 10 ** 5), ("million", 10 ** 6), ("billion", 10 ** 9)):
        if word in s:
            return n * mult
    return n


FIG = r"\d[\d,]*(?:\.\d+)?\s*(?:crore|lakh|million|billion|%)?"


def in_document(s, text):
    """The figure, or the same value spelled another way (9000000 for 9,000,000), must be in the document."""
    if quoted(s, text):
        return True
    m = re.search(FIG, s, re.I)
    if not m:
        return False
    k = lambda x: ("%" in x, number(x, "pct" if "%" in x else "money"))
    return k(m.group(0)) in {k(x) for x in re.findall(FIG, text, re.I)}


def borrowed(fam, raw, text):
    """One figure, one job. Two terms may share a value only if the document states that value twice.

    When a term is missing, a model tends to fill it with a nearby figure that already belongs to another term.
    """
    k = lambda x: ("%" in x, number(x, "pct" if "%" in x else "money"))
    body = re.sub(r"(?m)^\d+\. |\bClause \d+", " ", text)      # clause numbers are not figures
    stated = Counter(k(x) for x in re.findall(FIG, body, re.I))
    claims = {}
    for f, (t, _) in FIELDS[fam].items():
        m = re.search(FIG, raw.get(f) or "", re.I)
        if t in ENUM or t.startswith("year") or not m:
            continue
        claims.setdefault(k(m.group(0)), []).append(f)
    return next((f for v, f in claims.items() if v in stated and len(f) > stated[v]), None)


def quoted(s, text):
    """The figure must appear in the document, with the same scale word next to it."""
    m = re.search(r"\d[\d,]*(?:\.\d+)?", s)
    if not m:
        return False
    unit = re.search(r"crore|lakh|million|billion|%", s.lower())
    tail = r"\s*" + (re.escape(unit.group(0)) if unit else r"(?!\s*(?:crore|lakh|million|billion|%))")
    return re.search(r"(?<![\d,.])" + re.escape(m.group(0)) + r"(?![\d]|,\d|\.\d)" + tail, text, re.I) is not None


def compile_terms(fam, raw, text, strict=False):
    """Model output -> engine input. Raises Bad on anything missing, unparseable or not in the document."""
    v = {}
    for k, (t, _) in FIELDS[fam].items():
        s = raw.get(k)
        s = s.strip() if isinstance(s, str) else s
        opt, kind = t.endswith("?") or t == "pct0", t.rstrip("?0")
        if s is None and not (opt and t != "pct0"):
            raise Bad(f"{k} is not stated")
        if t in ENUM:
            s = s.split("(")[0].strip().lower()          # "full (without limit)" is how the question itself words it
            if s not in ENUM[t]:
                raise Bad(f"{k}: '{s}' is not one of the allowed answers")
            v[k] = s
            continue
        if s is None or (opt and str(s).strip().lower() in ("none", "no discount", "0", "0%", "", "n/a", "null")):
            v[k] = None
            continue
        if k == "catch_up" and "100" in s and "entirely" in text:
            v[k] = Fr(1)
            continue
        if not in_document(s, text) and kind != "year":
            raise Bad(f"{k}: '{s}' is not in the document")
        v[k] = number(s, kind)
    if strict and (two := borrowed(fam, raw, text)):
        raise Bad(f"{' and '.join(two)} rest on one figure; one of them may be missing")
    try:
        return BUILD[fam](v)
    except TypeError as e:
        raise Bad(f"incomplete terms ({e})")


def conflict(change, raw, fam, text):
    """True if the targeted question found a replacement figure that the extraction did not use.

    The figure has to be in the document. If the model names the field, that field must hold the new figure;
    otherwise any field may hold it.
    """
    fig, field, live = ((change.get(k) or "").strip() for k in ("new_figure", "field", "is_it_in_force"))
    if not fig or live != "yes" or not in_document(fig, text):
        return False
    known = FIELDS[fam].get(field)
    if known and known[0] in ENUM:
        return False
    kind = "pct" if "%" in fig else "money"
    want = number(fig, kind)
    for v in ([raw.get(field)] if known else raw.values()):
        try:
            if v and number(v, kind) == want:
                return False
        except Bad:
            pass
    return True


def _round(v):
    ins = [dict(amount=v["safe_amount"], cap=v["safe_cap"], discount=v["safe_discount"] or 0, basis="post")]
    note = [v[k] for k in ("note_principal", "note_rate", "note_issued", "note_closing", "note_cap", "note_discount")]
    if note[0] is not None:
        if any(x is None for x in note):
            raise Bad("the note's terms are incomplete")
        pr, rate, a, b, cap, disc = note
        ins.append(dict(amount=pr * (1 + rate * (b - a)), cap=cap, discount=disc, basis="pre"))
    return {**{k: v[k] for k in ("founder_shares", "granted_options", "unissued_pool", "pre_money", "new_money", "pool_post")}, "instruments": ins}


def _exit(v):
    cls = []
    for s in "ab":
        if v[f"{s}_participation"] == "capped" and v[f"{s}_cap"] is None:
            raise Bad(f"Series {s.upper()} is capped but no cap was given")
        cls.append(dict(invested=v[f"{s}_invested"], shares=v[f"{s}_shares"], multiple=v[f"{s}_multiple"], participation=v[f"{s}_participation"], cap_multiple=v[f"{s}_cap"] or 0))
    return dict(proceeds=v["proceeds"], common_shares=v["common_shares"], classes=cls, senior=v["ranking"] == "b_first")


def _fund(v):
    y = v["date_paid"]
    c = [(v["contribution_1"], y - v["date_1"]), (v["contribution_2"], y - v["date_2"])]
    if min(n for _, n in c) < 0:
        raise Bad("a contribution is dated after the distribution")
    return dict(contributions=c, distribution=v["distribution"], pref_rate=v["pref_rate"], catch_up=v["catch_up"], carry=v["carry"])


BUILD = {"round": _round, "exit": _exit, "fund": _fund, "antidil": lambda v: v}


def last_json(s):
    for m in reversed(list(re.finditer(r"\{[^{}]*\}", s, re.S))):
        try:
            return json.loads(m.group(0))
        except json.JSONDecodeError:
            continue
    return None
