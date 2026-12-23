"""Run one model over the documents. Resumable: finished documents are skipped.

python -m eatenyet.run MODEL [--split test] [--per-cell 2] [--bare] [--ask-change]
"""
import argparse
import json
import pathlib

from . import docs, read
from .models import load

ROOT = pathlib.Path(__file__).resolve().parents[1]


def main():
    a = argparse.ArgumentParser()
    a.add_argument("model")
    a.add_argument("--split", default="test")
    a.add_argument("--per-cell", type=int, default=2)
    a.add_argument("--bare", action="store_true")
    a.add_argument("--ask-change", action="store_true", help="also ask the extra question that turned out not to help")
    a = a.parse_args()
    out = ROOT / "data" / f"{a.split}-{a.model.replace('/', '_')}{'-bare' if a.bare else ''}.jsonl"
    done = {json.loads(x)["id"] for x in open(out)} if out.exists() else set()
    m = load(a.model)
    for d in docs.dataset(a.split, a.per_cell) if a.split != "gaps" else docs.gaps():
        if d["id"] in done:
            continue
        rec = {"id": d["id"], "model": m.name, "released": m.date, "open": m.open(read.document(d))}
        if a.bare:
            rec["bare"] = m.write(read.ask_bare(d))
        else:
            rec["terms"] = m.fill(read.ask_terms(d), read.FIELDS[d["family"]])
            if a.ask_change:
                rec["change"] = m.fill(read.ask_change(d), read.CHANGE_KEYS)
        with open(out, "a") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
