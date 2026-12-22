"""A second, deliberately different implementation in floating point. Used only to check engine.py."""


def round_(t):
    F, O, U, V, M, p = (float(t[k]) for k in ("founder_shares", "granted_options", "unissued_pool", "pre_money", "new_money", "pool_post"))
    base = F + O + U

    def conv(P):
        C = base
        for _ in range(4000):
            s = sum(float(i["amount"]) / min(float(i["cap"]) / (C if i["basis"] == "post" else base), (1 - float(i["discount"])) * P)
                    for i in t["instruments"])
            if abs(base + s - C) < 1e-9 * C:
                break
            C = base + s
        return s
    lo, hi = 1e-9, V / F
    for _ in range(200):
        P = (lo + hi) / 2
        s = conv(P)
        total = F + O + s + max(U, p * (V + M) / P)
        lo, hi = (P, hi) if P * total < V else (lo, P)
    return {"price_per_share": P, "founders_pct": 100 * F * P / (V + M)}


def exit_(t, steps=200000):
    """Pour the money in small drops, for each pattern of conversion, then let classes switch until none wants to."""
    cl = t["classes"]

    def pour(conv):
        rem, got, com = float(t["proceeds"]), [0.0] * len(cl), 0.0
        order = [i for i in reversed(range(len(cl))) if not conv[i]]
        lp = {i: float(cl[i]["invested"]) * float(cl[i]["multiple"]) for i in order}
        if t["senior"]:
            for i in order:
                got[i] = min(rem, lp[i])
                rem -= got[i]
        elif order:
            f = min(1.0, rem / sum(lp.values()))
            for i in order:
                got[i] = f * lp[i]
            rem -= sum(got)
        drop = rem / steps
        for _ in range(steps if rem > 0 else 0):
            w = [float(c["shares"]) if conv[i] or c["participation"] == "full" or (
                c["participation"] == "capped" and got[i] < float(c["invested"]) * float(c["cap_multiple"])) else 0.0 for i, c in enumerate(cl)]
            tot = float(t["common_shares"]) + sum(w)
            com += drop * float(t["common_shares"]) / tot
            for i in range(len(cl)):
                got[i] += drop * w[i] / tot
        return com, got
    conv = [False] * len(cl)
    for _ in range(10):
        moved = False
        for i in range(len(cl)):
            alt = conv[:]
            alt[i] = not alt[i]
            if pour(alt)[1][i] > pour(conv)[1][i] * (1 + 1e-4) + 1:
                conv, moved = alt, True
        if not moved:
            break
    c, g = pour(conv)
    return {"common_payout": c, "series_a_payout": g[0]}


def fund(t):
    D, r, c, k = (float(t[x]) for x in ("distribution", "pref_rate", "catch_up", "carry"))
    cap = sum(float(a) for a, _ in t["contributions"])
    bal = 0.0
    years = max(y for _, y in t["contributions"])
    for y in range(years, 0, -1):                    # roll the hurdle balance forward one year at a time
        bal = (bal + sum(float(a) for a, yy in t["contributions"] if yy == y)) * (1 + r)
    profit = D - cap
    if D <= bal:
        gp = 0.0
    else:                                            # the GP gets the catch-up share of the excess, but never above full carry
        gp = min(c * (D - bal), k * profit) if c > k else k * (D - bal)
    return {"gp_carry": gp, "lp_total": D - gp}


def antidil(t):
    A, old, M, new, S = (float(t[x]) for x in ("shares_before", "old_price", "new_money", "new_price", "preferred_shares"))
    if new >= old:
        return {"conversion_price": old, "extra_shares": 0.0}
    if t["method"] == "ratchet":
        return {"conversion_price": new, "extra_shares": S * (old / new - 1)}
    ratio = (1 + (M / old) / A) / (1 + (M / new) / A)
    return {"conversion_price": old * ratio, "extra_shares": S * (1 / ratio - 1)}


SOLVE = {"round": round_, "exit": exit_, "fund": fund, "antidil": antidil}
