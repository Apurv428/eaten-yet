"""Turn raw model output into results. Pure code, so anyone can rescore the saved runs."""
import json
import math
import re
import sys
from collections import Counter, defaultdict

from . import docs, read
from .engine import SOLVE
from .run import ROOT

TOL = 0.005


def close(got, want):
    try:
        return all(abs(float(got[k]) - float(w)) <= max(TOL * abs(float(w)), 1e-6 * abs(sum(map(float, want.values())))) for k, w in want.items())
    except (KeyError, TypeError, ValueError):
        return False


NAMED = {"cap": "safe_cap", "multiple": "b_multiple", "senior": "ranking"}


def outcome(d, answer, why=None):
    """right, wrong (a confident wrong number) or flagged (sent to a person).

    When a term is missing, refusing is right only if the reason names that term. A refusal for some other reason is just a flag.
    """
    if d["trap"] == "missing":
        if answer is not None:
            return "wrong"
        return "right" if why is None or re.match(NAMED.get(d["missing"], d["missing"]) + r"\b", why) else "flagged"
    return "flagged" if answer is None else "right" if close(answer, SOLVE[d["family"]](d["terms"])) else "wrong"


def compiled(d, rec, checked, strict=False):
    raw = rec["terms"]["values"]
    try:
        t = read.compile_terms(d["family"], raw, d["text"], strict)
        if checked and read.conflict(rec["change"]["values"], raw, d["family"], d["text"]):
            return None, "a later clause changes a figure that was not used"
        return SOLVE[d["family"]](t), ""
    except (read.Bad, ValueError, ZeroDivisionError) as e:
        return None, str(e)


def bare(rec):
    a = read.last_json(rec["bare"]["text"])
    return None if a is None or "missing" in a else a


def wilson(k, n, z=1.96):
    if not n:
        return (0, 0)
    p, q = k / n, z * z / n
    mid, half = (p + q / 2) / (1 + q), z * math.sqrt(p * (1 - p) / n + q / (4 * n)) / (1 + q)
    return round(max(0, mid - half), 3), round(min(1, mid + half), 3)


def score(split="test"):
    res = {}
    for f in sorted((ROOT / "data").glob(f"{split}-*.jsonl")):
        recs = [json.loads(x) for x in open(f)]
        for mode in (("bare",) if "bare" in recs[0] else ("terms", "terms+onejob") + (("terms+check",) if "change" in recs[0] else ())):
            n, by, det, tok, sec = Counter(), defaultdict(Counter), [], [0, 0], 0
            for r in recs:
                fam, trap, s = r["id"].split("-")
                d = docs.make(fam, trap, s)
                ans, why = (bare(r), "") if mode == "bare" else compiled(d, r, mode == "terms+check", mode == "terms+onejob")
                o = outcome(d, ans, None if mode == "bare" else why)
                n[o] += 1
                by[trap][o] += 1
                by[fam][o] += 1
                parts = [r["open"]] + ([r["bare"]] if mode == "bare" else [r["terms"]] + ([r["change"]] if mode == "terms+check" else []))
                tok[0] += sum(p["in"] for p in parts)
                tok[1] += sum(p.get("out", 0) for p in parts)
                sec += sum(p["seconds"] for p in parts)
                det.append({"id": r["id"], "outcome": o, "why": why, "answer": {k: float(v) for k, v in ans.items()} if ans and mode != "bare" else ans,
                            "truth": {k: round(float(v), 4) for k, v in SOLVE[fam](d["terms"]).items()} if trap != "missing" else "refuse"})
            N = len(recs)
            res[f"{recs[0]['model']}|{mode}"] = {
                "released": recs[0]["released"], "documents": N, **{k: n[k] for k in ("right", "flagged", "wrong")}, "right_ci": wilson(n["right"], N),
                "answered_wrong_share": round(n["wrong"] / N, 3), "by": {k: dict(v) for k, v in by.items()},
                "tokens_in_per_doc": round(tok[0] / N), "tokens_out_per_doc": round(tok[1] / N), "seconds_per_doc": round(sec / N, 1), "detail": det}
    return res


if __name__ == "__main__":
    sp = sys.argv[1] if len(sys.argv) > 1 else "test"
    r = score(sp)
    (ROOT / "output" / f"results-{sp}.json").write_text(json.dumps(r, indent=1, ensure_ascii=False))
    for k, v in sorted(r.items(), key=lambda x: (x[1]["released"], x[0])):
        print(f"{v['released']} {k:28s} n={v['documents']:3d} right {v['right']:3d} flagged {v['flagged']:3d} WRONG {v['wrong']:3d}  out/doc {v['tokens_out_per_doc']:4d}  s/doc {v['seconds_per_doc']}")
        print("     ", {a: b for a, b in v["by"].items()})
