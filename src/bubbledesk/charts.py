"""One picture for the README."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

INK, SOFT = "#16324a", "#5b7083"


def rules(result: dict, out: Path) -> None:
    calls = list(result["rules"])
    x = [int(c) for c in calls]
    lines = [("promise", "Nearest promised date", "#1f4fa8"), ("oldest", "Longest on the road", "#d1573f"), ("random", "Any order", "#8a97a3")]
    fig, ax = plt.subplots(figsize=(8.4, 4.3), dpi=150)
    for key, name, colour in lines:
        y = [result["rules"][c][key]["caught"] * 100 for c in calls]
        ax.plot(x, y, color=colour, lw=2, marker="o", ms=7, mec="white", mew=1.5)
        ax.annotate(name, (x[-1], y[-1]), (10, 0), textcoords="offset points", va="center", color=INK, fontsize=10)
        at = calls.index(str(result["usual_calls"]))
        ax.annotate(f"{y[at]:.0f}%", (x[at], y[at]), (0, 9), textcoords="offset points", ha="center", color=INK, fontsize=10, fontweight="bold")
    ax.set(ylim=(0, 108), xlim=(5, 112), xticks=x, yticks=[0, 25, 50, 75, 100])
    ax.set_yticklabels([f"{v}%" for v in (0, 25, 50, 75, 100)])
    ax.set_xlabel("Calls a day", color=SOFT)
    ax.set_title("Late orders found at least 2 days before the promised date", loc="left", color=INK, fontsize=12, fontweight="bold")
    ax.grid(axis="y", color="#e3e9ee", lw=0.8)
    ax.tick_params(length=0, colors=SOFT)
    ax.spines[:].set_visible(False)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
