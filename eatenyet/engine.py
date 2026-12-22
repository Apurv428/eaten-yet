"""Exact deal arithmetic. Every quantity is a Fraction, so nothing is lost to rounding.

round_    priced round with SAFEs and a convertible note, solved in closed form
exit_     sale proceeds across preferred classes, each choosing whether to convert
fund      whole-fund (European) distribution waterfall
antidil   conversion price after a down round
"""
from fractions import Fraction as Fr
from itertools import product


def round_(t):
    """Price and ownership at a priced round.

    Two circularities are solved together. A post-money SAFE converts on a capitalisation that includes its own
    shares, and the round price depends on all converting shares and on a pool sized off the post-money total.
    Each instrument converts at the better of its cap or its discount, so each combination ("regime") is a pair of
    linear equations in C (capitalisation) and x (1 / round price). The one regime consistent with itself is the answer.
    """
    F, O, U, V, M, p = (Fr(t[k]) for k in ("founder_shares", "granted_options", "unissued_pool", "pre_money", "new_money", "pool_post"))
    base, ins = F + O + U, t["instruments"]
    for regime in product(("cap", "discount"), repeat=len(ins)):
        for topup in (True, False):
            a = b = k = Fr(0)                       # converting shares = a*C + b*x + k
            for i, r in zip(ins, regime):
                if r == "discount":
                    b += Fr(i["amount"]) / (1 - Fr(i["discount"]))
                elif i["basis"] == "post":
                    a += Fr(i["amount"]) / Fr(i["cap"])
                else:
                    k += Fr(i["amount"]) * base / Fr(i["cap"])
            # C = base + aC + bx + k     and     V*x = F + O + (aC + bx + k) + pool
            A, B, D = 1 - a, -b, base + k
            E, G, H = (-a, V - b - p * (V + M), F + O + k) if topup else (-a, V - b, base + k)
            det = A * G - B * E
            if det == 0:
                continue
            C, x = (D * G - B * H) / det, (A * H - E * D) / det
            if x <= 0 or C <= 0:
                continue
            P, pool = 1 / x, (p * (V + M) * x if topup else U)
            if (pool < U) if topup else (p * (V + M) * x > U):
                continue
            capp = [Fr(i["cap"]) / (C if i["basis"] == "post" else base) for i in ins]
            disc = [(1 - Fr(i["discount"])) * P for i in ins]
            if all((c <= d) if r == "cap" else (d < c) for r, c, d in zip(regime, capp, disc)):
                return {"price_per_share": P, "founders_pct": F / ((V + M) * x) * 100}
    raise ValueError("no consistent solution: the converting instruments take more than the company")


def _pay(t, conv):
    left, pay = Fr(t["proceeds"]), {}
    cls = t["classes"]
    holds = [i for i in range(len(cls)) if not conv[i]]
    pref = {i: Fr(cls[i]["invested"]) * Fr(cls[i]["multiple"]) for i in holds}
    tiers = [[i] for i in sorted(holds, reverse=True)] if t["senior"] else ([holds] if holds else [])
    for tier in tiers:                              # later classes sit higher in the list, so they are paid first
        due = sum(pref[i] for i in tier)
        paid = min(left, due)
        for i in tier:
            pay[i] = paid * pref[i] / due
        left -= paid
    share = {"c": Fr(t["common_shares"])} | {i: Fr(cls[i]["shares"]) for i in range(len(cls)) if conv[i] or cls[i]["participation"] != "none"}
    room = {i: Fr(cls[i]["invested"]) * Fr(cls[i]["cap_multiple"]) - pay[i] for i in holds if cls[i]["participation"] == "capped"}
    got = {k: Fr(0) for k in share}
    active = set(share)
    while left > 0:
        tot = sum(share[k] for k in active)
        full = [k for k in active if k in room and left * share[k] / tot >= room[k] - got[k]]
        if not full:
            for k in active:
                got[k] += left * share[k] / tot
            break
        step = min((room[k] - got[k]) / share[k] for k in full)   # fill caps one at a time, then share again
        for k in active:
            got[k] += step * share[k]
        left -= step * tot
        active -= {k for k in full if got[k] >= room[k]}
    return got["c"], [pay.get(i, Fr(0)) + got.get(i, Fr(0)) for i in range(len(cls))]


def exit_(t):
    """Each class converts only if that pays it more, given what the others do."""
    n = len(t["classes"])
    for conv in sorted(product((False, True), repeat=n), key=sum):
        _, now = _pay(t, conv)
        if all(_pay(t, conv[:i] + (not conv[i],) + conv[i + 1:])[1][i] <= now[i] for i in range(n)):
            c, p = _pay(t, conv)
            return {"common_payout": c, "series_a_payout": p[0]}
    raise ValueError("no stable set of conversion choices")


def fund(t):
    """Return of capital, preferred return compounded annually, GP catch-up, then the carry split."""
    D, r, c, k = (Fr(t[x]) for x in ("distribution", "pref_rate", "catch_up", "carry"))
    left, gp = D, Fr(0)
    capital = sum(Fr(a) for a, _ in t["contributions"])
    pref = sum(Fr(a) * (1 + r) ** y for a, y in t["contributions"]) - capital
    left -= min(left, capital)
    paid = min(left, pref)
    left -= paid
    if left and c > k:
        tier = min(left, k * paid / (c - k))
        gp, left = gp + c * tier, left - tier
    gp += k * left
    return {"gp_carry": gp, "lp_total": D - gp}


def antidil(t):
    """New conversion price and the extra ordinary shares the preferred holder can now claim."""
    A, old, M, new, S = (Fr(t[x]) for x in ("shares_before", "old_price", "new_money", "new_price", "preferred_shares"))
    if new >= old:
        cp = old
    elif t["method"] == "ratchet":
        cp = new
    else:
        cp = old * (A + M / old) / (A + M / new)
    return {"conversion_price": cp, "extra_shares": S * old / cp - S}


SOLVE = {"round": round_, "exit": exit_, "fund": fund, "antidil": antidil}
