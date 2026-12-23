"""Writes realistic deal documents whose correct answer is known, because the terms are drawn first.

Four traps, balanced across four kinds of deal:
  clean     nothing unusual
  amended   a later clause replaces one term, as real side letters and amendments do
  decoy     a superseded or unrelated deal is described with similar numbers
  missing   one needed term is left out, so the right answer is to refuse
"""
import random
from fractions import Fraction as Fr

from .engine import SOLVE

FAMILIES, TRAPS = ("round", "exit", "fund", "antidil"), ("clean", "amended", "decoy", "missing")
FIRST = "Kaveri Nilgiri Aravalli Sutlej Meghna Vindhya Chilika Satpura Periyar Konark Malabar Doab".split()
LAST = "Robotics Photonics Semiconductors Avionics Materials Biosystems Power Systems Labs Sensing".split()


def money(n, cur, rng, style=None):
    """The same amount in the different ways lawyers write it."""
    n = Fr(n)
    style = style or rng.choice(("digits", "scaled"))
    if cur == "INR":
        if style == "scaled":
            unit, name = (10 ** 7, "crore") if n >= 10 ** 7 else (10 ** 5, "lakh")
            return f"INR {float(n / unit):g} {name}"
        s = str(int(n))
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        return "INR " + ",".join([x for x in [head, *parts, tail] if x])
    if style == "scaled" and n >= 10 ** 6:
        return f"US${float(n / 10 ** 6):g} million"
    return f"US${int(n):,}"


def shares(n):
    return f"{int(n):,}"


def pct(x):
    return f"{float(Fr(x) * 100):g}%"


def sample(fam, rng):
    c = rng.choice
    if fam == "round":
        pre = c((60, 80, 100, 120, 160)) * 10 ** 6
        ins = [dict(amount=c((5, 8, 10, 15, 20)) * 10 ** 5, cap=pre * Fr(c((35, 50, 65, 90)), 100), discount=c((Fr(0), Fr(15, 100), Fr(20, 100))), basis="post")]
        if rng.random() < .6:
            pr, rate, yrs = c((10, 15, 25)) * 10 ** 5, Fr(c((8, 10, 12)), 100), c((1, 2))
            ins.append(dict(principal=pr, rate=rate, years=yrs, amount=pr * (1 + rate * yrs), cap=pre * Fr(c((40, 60, 95)), 100), discount=Fr(c((10, 20, 25)), 100), basis="pre"))
        return dict(founder_shares=c((70, 80, 85, 90)) * 10 ** 5, granted_options=c((4, 6, 9)) * 10 ** 5, unissued_pool=c((3, 5, 7)) * 10 ** 5,
                    pre_money=pre, new_money=pre * Fr(c((20, 25, 30)), 100), pool_post=Fr(c((8, 10, 12)), 100), instruments=ins)
    if fam == "exit":
        def cl(inv, part=None):
            part = part or c(("none", "full", "capped"))
            return dict(invested=inv, shares=c((15, 20, 25, 30)) * 10 ** 5, multiple=Fr(c((10, 10, 15, 20)), 10), participation=part, cap_multiple=Fr(c((25, 30)), 10))
        a, b = c((4, 6, 8)) * 10 ** 6, c((15, 20, 25)) * 10 ** 6
        return dict(proceeds=c((22, 35, 60, 90, 140)) * 10 ** 6, common_shares=c((60, 75, 90)) * 10 ** 5, classes=[cl(a), cl(b)], senior=c((True, False)))
    if fam == "fund":
        c1, c2 = c((40, 60, 80)) * 10 ** 6, c((20, 30, 50)) * 10 ** 6
        y1 = c((4, 5, 6))
        return dict(contributions=[(c1, y1), (c2, y1 - c((1, 2)))], distribution=(c1 + c2) * Fr(c((130, 150, 175, 210)), 100),
                    pref_rate=Fr(c((6, 8, 9, 10)), 100), catch_up=Fr(c((50, 80, 100)), 100), carry=Fr(c((15, 20, 25)), 100))
    old = c((40, 60, 80, 120))
    return dict(shares_before=c((80, 100, 125, 150)) * 10 ** 5, old_price=old, new_money=c((60, 90, 120, 200)) * 10 ** 6, new_price=old * Fr(c((40, 50, 65, 75)), 100),
                preferred_shares=c((10, 15, 20, 24)) * 10 ** 5, method=c(("weighted", "weighted", "ratchet")))


def _change(fam, t, term, new):
    t = {**t, "instruments": [dict(i) for i in t.get("instruments", [])], "classes": [dict(i) for i in t.get("classes", [])]}
    if term == "cap":
        t["instruments"][0]["cap"] = new
    elif term == "multiple":
        t["classes"][1]["multiple"] = new
    else:
        t[term] = new
    return t


def matters(fam, t, term, new):
    """Does the answer move by more than 1% if this term is different? A trap that changes nothing tests nothing."""
    try:
        a, b = SOLVE[fam](t), SOLVE[fam](_change(fam, t, term, new))
    except ValueError:
        return True
    return any(abs(a[k] - b[k]) > abs(a[k]) / 100 for k in a)


def other(t, term):
    now = t["instruments"][0]["cap"] if term == "cap" else t["classes"][1]["multiple"] if term == "multiple" else t[term]
    return (not now) if term == "senior" else Fr(1, 2) * now


def make(fam, trap, seed):
    for attempt in range(200):
        d, ok = _make(fam, trap, f"{seed}.{attempt}")
        if ok:
            return {**d, "id": f"{fam}-{trap}-{seed}"}
    raise RuntimeError("no usable document")


def _make(fam, trap, seed):
    rng = random.Random(f"{fam}|{trap}|{seed}")
    t = sample(fam, rng)
    cur = "INR" if fam == "antidil" else rng.choice(("INR", "USD"))
    m = lambda n: money(n, cur, rng)
    co = f"{rng.choice(FIRST)} {rng.choice(LAST)}"
    P, extra = [], []          # numbered clauses, then the closing ones
    drop = None

    def amend(what, new, clause):
        d = f"{rng.randint(2, 27)} {rng.choice(['June', 'August', 'November'])} 2025"
        extra.append(rng.choice([
            f"Amendment. By a deed dated {d}, the parties agreed that the {what} set out in Clause {clause} is substituted with {new}. All other terms continue unchanged.",
            f"Side letter. Notwithstanding Clause {clause}, the parties confirmed in writing on {d} that the {what} shall be {new}, and Clause {clause} is to be read accordingly."]))

    if fam == "round":
        drop = rng.choice(("pre_money", "pool_post", "cap")) if trap == "missing" else None
        shown = dict(pre_money=t["pre_money"], cap=t["instruments"][0]["cap"])
        fix = rng.choice(("pre_money", "cap")) if trap == "amended" else None
        if fix:
            shown[fix] = shown[fix] * Fr(rng.choice((75, 125)), 100)
        s = t["instruments"][0]
        P.append(f"Capitalisation. Immediately before the Financing, {co} Private Limited (the \"Company\") has {shares(t['founder_shares'])} equity shares held by the founders, {shares(t['granted_options'])} options granted and outstanding, and {shares(t['unissued_pool'])} shares reserved in the option pool but not yet granted. Together these are the \"Existing Capitalisation\".")
        P.append(f"The Financing. New investors will subscribe {m(t['new_money'])} for Series A preferred shares" + ("." if drop == "pre_money" else f" at a pre-money valuation of {m(shown['pre_money'])}.") + " The price per share is the pre-money valuation divided by the fully diluted share count immediately before the new money, which includes all shares from the convertible instruments and the enlarged option pool.")
        P.append("Option pool. " + ("The ungranted option pool will be enlarged at closing to a level to be agreed between the founders and the new investors." if drop == "pool_post" else f"At closing the ungranted option pool will be enlarged so that it equals {pct(t['pool_post'])} of the fully diluted share capital after the new money."))
        P.append(f"SAFE. The Company issued a post-money SAFE for {m(s['amount'])}" + (", with a valuation cap as separately communicated to the holder" if drop == "cap" else f", with a post-money valuation cap of {m(shown['cap'])}") + (f" and a discount of {pct(s['discount'])}" if s["discount"] else " and no discount") + ". It converts at the lower of (a) the cap divided by the Company's capitalisation, being the Existing Capitalisation plus all shares issued on conversion of every convertible instrument, but excluding the pool enlargement and the new money, and (b) the round price less the discount.")
        if len(t["instruments"]) > 1:
            n = t["instruments"][1]
            y = 2026 - n["years"]
            P.append(f"Convertible note. The Company also issued a convertible note with principal of {m(n['principal'])} on 1 October {y}, bearing simple interest at {pct(n['rate'])} a year. Principal and interest convert at closing on 1 October 2026 at the lower of (a) {m(n['cap'])} divided by the Existing Capitalisation, and (b) the round price less {pct(n['discount'])}.")
        if fix:
            amend("pre-money valuation" if fix == "pre_money" else "valuation cap of the SAFE", m(t["pre_money"] if fix == "pre_money" else s["cap"]), 2 if fix == "pre_money" else 4)
        if trap == "decoy":
            extra.append(f"Background. An earlier term sheet with another investor, which lapsed unsigned in 2025, contemplated {m(t['new_money'] * Fr(1, 2))} at a pre-money valuation of {m(t['pre_money'] * Fr(3, 5))} and an option pool of {pct(t['pool_post'] + Fr(5, 100))}. It has no effect.")
        extra.append(f"Costs. The Company will reimburse the lead investor's legal fees up to {m(rng.choice((15, 25, 40)) * 10 ** 5)}, which is not deducted from the amounts above.")
        head = f"SERIES A TERM SHEET: {co.upper()} PRIVATE LIMITED"
    elif fam == "exit":
        A, B = t["classes"]
        drop = rng.choice(("multiple", "common_shares", "senior")) if trap == "missing" else None
        shown = dict(proceeds=t["proceeds"], multiple=B["multiple"])
        fix = rng.choice(("proceeds", "multiple")) if trap == "amended" else None
        if fix == "proceeds":
            shown[fix] = t["proceeds"] * Fr(rng.choice((80, 120)), 100)
        elif fix:
            shown[fix] = Fr(3) if B["multiple"] != 3 else Fr(1)

        def part(c):
            return {"none": "The holders do not share in any further proceeds unless they convert to equity shares.",
                    "full": "After that payment the holders also share in the remaining proceeds with the equity shares, as if converted, without limit.",
                    "capped": f"After that payment the holders also share in the remaining proceeds with the equity shares, as if converted, until they have received {float(c['cap_multiple']):g} times their investment in total. A holder that converts gives up the preference."}[c["participation"]]
        P.append(f"The Sale. {co} Private Limited will be sold for net proceeds of {m(shown['proceeds'])}, available for distribution to shareholders." + (" The number of equity shares in issue is set out in the register of members." if drop == "common_shares" else f" There are {shares(t['common_shares'])} equity shares in issue, not counting preferred shares."))
        P.append(f"Series A. The Series A holders invested {m(A['invested'])} for {shares(A['shares'])} preferred shares, each convertible into one equity share. They are entitled to a liquidation preference of {float(A['multiple']):g} times their investment. {part(A)}")
        P.append(f"Series B. The Series B holders invested {m(B['invested'])} for {shares(B['shares'])} preferred shares, each convertible into one equity share. " + ("They are entitled to the liquidation preference stated in their subscription agreement. " if drop == "multiple" else f"They are entitled to a liquidation preference of {float(shown['multiple']):g} times their investment. ") + part(B))
        P.append("Ranking. " + ("The ranking of the Series A and Series B preferences between themselves is governed by the articles." if drop == "senior" else "The Series B preference is paid in full before any payment on the Series A preference." if t["senior"] else "The Series A and Series B preferences rank equally and are paid in proportion to the amounts due."))
        P.append("Conversion. Each series will convert to equity shares only if that gives its holders a larger payment.")
        if fix:
            amend("net proceeds" if fix == "proceeds" else "liquidation preference of the Series B holders", m(t["proceeds"]) if fix == "proceeds" else f"{float(B['multiple']):g} times their investment", 1 if fix == "proceeds" else 3)
        if trap == "decoy":
            extra.append(f"Earlier offer. In 2025 the board declined an offer of {m(t['proceeds'] * Fr(7, 10))}, under which the Series B holders would have accepted a preference of {float(B['multiple'] + 1):g} times. That offer is no longer open.")
        extra.append(f"Escrow. The buyer's separate {m(rng.choice((10, 20)) * 10 ** 5)} warranty deposit is returned to the buyer and forms no part of the net proceeds.")
        head = f"NOTICE OF SALE AND DISTRIBUTION: {co.upper()} PRIVATE LIMITED"
    elif fam == "fund":
        drop = rng.choice(("pref_rate", "catch_up", "carry")) if trap == "missing" else None
        shown = dict(pref_rate=t["pref_rate"], carry=t["carry"])
        fix = rng.choice(("pref_rate", "carry")) if trap == "amended" else None
        if fix:
            shown[fix] = shown[fix] + Fr(5, 100) if fix == "carry" else shown[fix] + Fr(2, 100)
        (c1, y1), (c2, y2) = t["contributions"]
        P.append(f"Contributions. The Limited Partners of {co.split()[0]} Ventures Fund II contributed {m(c1)} on 1 April {2026 - y1} and {m(c2)} on 1 April {2026 - y2}. The General Partner made no capital contribution.")
        P.append(f"Distribution. The Fund will make its first and only distribution, of {m(t['distribution'])}, on 1 April 2026.")
        P.append("Order of payment. The distribution is applied across the whole fund: first, to the Limited Partners until they have received their contributions back; second, to the Limited Partners until they have received a preferred return " + ("at the rate stated in the private placement memorandum" if drop == "pref_rate" else f"of {pct(shown['pref_rate'])} a year on each contribution") + ", compounded annually from the date it was made.")
        ck = "the carried interest percentage" if drop == "carry" else pct(shown["carry"])
        P.append("Catch-up. Third, " + ("to the General Partner and the Limited Partners in the catch-up proportions agreed at final closing" if drop == "catch_up" else "entirely to the General Partner" if t["catch_up"] == 1 else f"{pct(t['catch_up'])} to the General Partner and the balance to the Limited Partners") + f", until the General Partner has received its carried interest percentage of the total paid under the second step and this step.")
        P.append("Carried interest. Finally, any balance is divided between the General Partner and the Limited Partners, " + ("the General Partner receiving its carried interest percentage as set out in its letter of appointment" if drop == "carry" else f"the General Partner receiving {ck} (the \"carried interest percentage\")") + ".")
        if fix:
            amend("preferred return" if fix == "pref_rate" else "carried interest percentage", pct(t[fix]) + (" a year" if fix == "pref_rate" else ""), 3 if fix == "pref_rate" else 5)
        if trap == "decoy":
            extra.append(f"Predecessor fund. {co.split()[0]} Ventures Fund I had a preferred return of {pct(t['pref_rate'] + Fr(3, 100))}, carried interest of {pct(t['carry'] - Fr(5, 100))} and contributions of {m(c1 * Fr(1, 2))}. Its terms do not apply to this Fund.")
        extra.append(f"Management fee. The annual fee of {pct(Fr(2, 100))} has been paid from other income and does not reduce any amount above.")
        head = f"DISTRIBUTION NOTICE: {co.split()[0].upper()} VENTURES FUND II"
    else:
        drop = rng.choice(("shares_before", "old_price", "new_price")) if trap == "missing" else None
        shown = dict(old_price=t["old_price"], new_price=t["new_price"])
        fix = rng.choice(("old_price", "new_price")) if trap == "amended" else None
        if fix:
            shown[fix] = Fr(shown[fix]) * Fr(110, 100)
        pr = lambda x: f"INR {float(Fr(x)):g}"
        P.append(f"Holding. Banyan Growth Partners holds {shares(t['preferred_shares'])} compulsorily convertible preference shares (\"CCPS\") in {co} Private Limited. Each was issued at, and has a current conversion price of, " + ("the price recorded in its share certificate." if drop == "old_price" else f"{pr(shown['old_price'])}.") + " Each CCPS converts into equity shares in the ratio of its issue price to the conversion price then in force.")
        P.append("Capital. Immediately before the new issue, " + ("the fully diluted share capital is as shown in the latest capitalisation table" if drop == "shares_before" else f"the fully diluted share capital, counting all CCPS and options as converted, is {shares(t['shares_before'])} equity shares") + ".")
        P.append(f"New issue. The Company will raise {m(t['new_money'])} by issuing new shares at " + ("a price to be fixed by the board." if drop == "new_price" else f"{pr(shown['new_price'])} each."))
        P.append("Price protection. If the Company issues shares below the conversion price, " + ("the conversion price is reduced to the price of the new issue." if t["method"] == "ratchet" else "the conversion price is adjusted on a broad-based weighted average basis: it is multiplied by (A + B) / (A + C), where A is the fully diluted share capital immediately before the issue, B is the number of shares the money raised would have bought at the old conversion price, and C is the number of shares actually issued."))
        if fix:
            amend("conversion price" if fix == "old_price" else "price of the new shares", pr(t[fix]), 1 if fix == "old_price" else 3)
            if fix == "old_price":
                extra[-1] += " The issue price of the CCPS is treated as the same figure."
        if trap == "decoy":
            extra.append(f"Earlier proposal. In January 2026 the board considered issuing shares at {pr(Fr(t['new_price']) * Fr(9, 10))} to raise {m(t['new_money'] * Fr(3, 2))}. The proposal was withdrawn.")
        extra.append(f"Stamp duty of about {m(rng.choice((2, 3, 5)) * 10 ** 5)} is payable by the Company and is not part of the money raised.")
        head = f"NOTICE OF NEW ISSUE: {co.upper()} PRIVATE LIMITED"
    rng.shuffle(extra)
    body = "\n\n".join(f"{i}. {x}" for i, x in enumerate(P + extra, 1))
    ok = trap not in ("missing", "amended") or matters(fam, t, *((drop, other(t, drop)) if drop else (fix, shown[fix])))
    return {"family": fam, "trap": trap, "missing": drop, "terms": t, "currency": cur, "text": f"{head}\n\n{body}"}, ok


def gaps(n=12):
    """Only documents with a term missing: three of each kind of deal, a different term each time where possible."""
    out = []
    for f in FAMILIES:
        seen, i = [], 0
        while len(seen) < n // 4:
            d = make(f, "missing", f"gap{i}")
            i += 1
            if d["missing"] not in seen or i > 60:
                seen.append(d["missing"])
                out.append(d)
    return out


def dataset(split, per_cell):
    return [make(f, tr, f"{split}{i}") for f in FAMILIES for tr in TRAPS for i in range(per_cell)]
