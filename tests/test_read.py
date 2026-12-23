import random
from fractions import Fraction as Fr

import pytest

from eatenyet import docs, read
from eatenyet.engine import SOLVE


def test_every_spelling_reads_back():
    rng = random.Random(1)
    for n in (15 * 10 ** 5, 45 * 10 ** 6, 112 * 10 ** 6, 10 ** 8, 2 * 10 ** 5):
        for cur in ("INR", "USD"):
            for style in ("digits", "scaled"):
                s = docs.money(n, cur, rng, style)
                assert read.number(s, "money") == n and read.quoted(s, f"will pay {s} at closing.")


def test_a_figure_not_in_the_document_is_refused():
    text = "raise INR 9 crore at INR 60 each, 12,00,000 shares, 8% a year"
    assert not read.quoted("INR 9", text) and not read.quoted("INR 9 lakh", text)
    assert not read.quoted("2,00,000", text) and not read.quoted("INR 8 crore", text)
    assert read.quoted("9 crore", text) and read.quoted("8%", text) and read.quoted("INR 60", text)


def test_every_trap_changes_the_answer():
    for d in docs.dataset("unit", 6):
        if d["trap"] == "missing":
            assert d["missing"] and docs.matters(d["family"], d["terms"], d["missing"], docs.other(d["terms"], d["missing"]))


def test_documents_are_reproducible_and_distinct():
    a, b = docs.dataset("unit", 3), docs.dataset("unit", 3)
    assert a == b and len({d["text"] for d in a}) == len(a)


def gold(d):
    """What a perfect reader would copy from the document."""
    t, f, text = d["terms"], d["family"], d["text"]
    def m(n):
        for cur in ("INR", "USD"):
            for st in ("digits", "scaled"):
                s = docs.money(n, cur, random.Random(0), st)
                if read.quoted(s, text):
                    return s
        s = f"INR {float(Fr(n)):g}"
        return s if read.quoted(s, text) else None
    p = lambda x: docs.pct(x)
    x = lambda n: f"{float(n):g} times"
    if f == "antidil":
        return dict(preferred_shares=docs.shares(t["preferred_shares"]), old_price=m(t["old_price"]), shares_before=docs.shares(t["shares_before"]), new_money=m(t["new_money"]), new_price=m(t["new_price"]), method=t["method"])
    if f == "fund":
        (c1, y1), (c2, y2) = t["contributions"]
        return dict(contribution_1=m(c1), date_1=f"1 April {2026-y1}", contribution_2=m(c2), date_2=f"1 April {2026-y2}", distribution=m(t["distribution"]), date_paid="1 April 2026", pref_rate=p(t["pref_rate"]), catch_up=p(t["catch_up"]), carry=p(t["carry"]))
    if f == "exit":
        o = dict(proceeds=m(t["proceeds"]), common_shares=docs.shares(t["common_shares"]), ranking="b_first" if t["senior"] else "equal")
        for s, c in zip("ab", t["classes"]):
            o |= {f"{s}_invested": m(c["invested"]), f"{s}_shares": docs.shares(c["shares"]), f"{s}_multiple": x(c["multiple"]), f"{s}_participation": c["participation"], f"{s}_cap": x(c["cap_multiple"]) if c["participation"] == "capped" else "none"}
        return o
    s, n = t["instruments"][0], (t["instruments"] + [None])[1]
    o = dict(founder_shares=docs.shares(t["founder_shares"]), granted_options=docs.shares(t["granted_options"]), unissued_pool=docs.shares(t["unissued_pool"]), pre_money=m(t["pre_money"]), new_money=m(t["new_money"]), pool_post=p(t["pool_post"]),
             safe_amount=m(s["amount"]), safe_cap=m(s["cap"]), safe_discount=p(s["discount"]) if s["discount"] else "none")
    keys = ("note_principal", "note_rate", "note_issued", "note_closing", "note_cap", "note_discount")
    return o | (dict(zip(keys, (m(n["principal"]), p(n["rate"]), f"1 October {2026-n['years']}", "1 October 2026", m(n["cap"]), p(n["discount"])))) if n else dict.fromkeys(keys, "none"))


def test_a_perfect_reader_scores_100():
    """If this fails the test is unfair: the document, the checks and the engine must agree on every answerable case."""
    for d in docs.dataset("unit", 8):
        if d["trap"] == "missing":
            with pytest.raises(read.Bad):
                read.compile_terms(d["family"], {**gold(d), **dict.fromkeys([{"cap": "safe_cap", "multiple": "b_multiple", "senior": "ranking"}.get(d["missing"], d["missing"])])}, d["text"])
        else:
            assert SOLVE[d["family"]](read.compile_terms(d["family"], gold(d), d["text"])) == SOLVE[d["family"]](d["terms"]), d["id"]


def test_choices_are_checked_not_trusted():
    """Regression: "none " with a trailing space was once read as a participating preference."""
    d = docs.make("exit", "clean", "unit0")
    g = gold(d)
    spaced = {k: v + " " for k, v in g.items()}
    assert read.compile_terms("exit", spaced, d["text"]) == read.compile_terms("exit", g, d["text"])
    with pytest.raises(read.Bad):
        read.compile_terms("exit", {**g, "a_participation": "without limit"}, d["text"])


def test_conflict_flags_only_an_unused_live_change():
    text = "pre-money valuation of INR 10 crore. The pre-money valuation shall be INR 8 crore."
    ch = {"is_it_in_force": "yes", "field": "pre_money ", "new_figure": "INR 8 crore "}
    assert read.conflict(ch, {"pre_money": "INR 10 crore"}, "round", text)
    assert not read.conflict(ch, {"pre_money": "INR 8 crore"}, "round", text)
    assert not read.conflict({**ch, "is_it_in_force": "no"}, {"pre_money": "INR 10 crore"}, "round", text)


def test_same_value_other_spelling_is_accepted():
    text = "9,000,000 equity shares, INR 9 crore, 8% a year"
    assert read.in_document("9000000", text) and read.in_document("INR 90000000", text) and read.in_document("INR 9,00,00,000", text)
    assert not read.in_document("8", text) and not read.in_document("INR 8 crore", text) and not read.in_document("900000", text)


def test_refusing_for_the_wrong_reason_earns_nothing():
    from eatenyet.score import outcome
    d = next(x for x in docs.dataset("unit", 1) if x["trap"] == "missing")
    assert outcome(d, None, "something else is not in the document") == "flagged" and outcome(d, {"x": 1}, "") == "wrong"


def test_one_figure_cannot_do_two_jobs():
    d = next(x for i in range(40) if (x := docs.make("exit", "missing", f"job{i}"))["missing"] == "multiple" and x["terms"]["classes"][1]["participation"] == "capped")
    g = gold(d)
    with pytest.raises(read.Bad, match="b_multiple"):
        read.compile_terms("exit", {**g, "b_multiple": g["b_cap"]}, d["text"], strict=True)


def test_the_one_job_rule_never_blocks_a_perfect_reader():
    for d in docs.dataset("job", 10):
        if d["trap"] != "missing":
            read.compile_terms(d["family"], gold(d), d["text"], strict=True)


def test_api_runner_reads_json_wrapped_in_words(monkeypatch):
    from eatenyet.models import API
    a = API("x")
    a.open("DOC ")
    monkeypatch.setattr(a, "_call", lambda *k: {"text": 'Sure:\n```json\n{"p": "8%"}\n```', "in": 1, "out": 1, "seconds": 0})
    assert a.fill("q", ["p", "z"])["values"] == {"p": "8%", "z": None}
    monkeypatch.setattr(a, "_call", lambda *k: {"text": "I cannot", "in": 1, "out": 1, "seconds": 0})
    assert a.fill("q", ["p"])["values"] == {"p": None}
