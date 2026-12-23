"""Draws output/progress.png from the saved results."""
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from .run import ROOT

NAMES = {"qwen1.5-4b": "Feb 2024\nQwen1.5 4B", "qwen2.5-3b": "Sep 2024\nQwen2.5 3B", "qwen3-4b": "Apr 2025\nQwen3 4B", "qwen3.5-4b": "Mar 2026\nQwen3.5 4B"}


def main():
    r = json.loads((ROOT / "output" / "results-test.json").read_text())
    rows = [r[f"{m}|terms"] for m in NAMES]
    fig, ax = plt.subplots(figsize=(8, 4.2), dpi=160)
    left = [0] * 4
    for key, color, ink in (("right", "#204097", "white"), ("flagged", "#d9dce3", "#333"), ("wrong", "#c8452d", "white")):
        v = [x[key] for x in rows]
        ax.barh(list(NAMES.values()), v, left=left, color=color, edgecolor="white", linewidth=2, height=.62, label={"right": "Right", "flagged": "Sent to a person", "wrong": "Confidently wrong"}[key])
        for i, n in enumerate(v):
            if n:
                ax.text(left[i] + n / 2, i, n, ha="center", va="center", color=ink, fontsize=11, fontweight="bold")
        left = [a + b for a, b in zip(left, v)]
    ax.invert_yaxis()
    ax.set_xlim(0, 32)
    ax.set_xticks([])
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, labelsize=10)
    ax.set_title("About the same size, same machine, same 32 deal documents", loc="left", fontsize=13, fontweight="bold", pad=30)
    ax.legend(ncol=3, frameon=False, loc="lower left", bbox_to_anchor=(-.01, .99), fontsize=10)
    fig.tight_layout()
    fig.savefig(ROOT / "output" / "progress.png")


if __name__ == "__main__":
    main()
