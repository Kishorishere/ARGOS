"""Figures for the final report. Run from the repo root: python docs/paper/build_report_figures.py"""
import pickle
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

sys.path.insert(0, "scripts/diagnostics")
import protocol_compare as pc  # noqa: E402

OUT = "docs/paper/figures/"
G, A, R, L, D = "#555555", "#333333", "#777777", "#EBEBEB", "#111111"  # greys only: the report is black and white
plt.rcParams.update({"font.family": "Times New Roman", "font.size": 8.5, "axes.spines.top": False, "axes.spines.right": False})


def save(fig, name):
    fig.savefig(OUT + name, dpi=400, bbox_inches="tight")
    plt.close(fig)


def pipeline():
    fig, ax = plt.subplots(figsize=(7.2, 2.7))
    ax.set(xlim=(0, 14.4), ylim=(0.6, 5.2)); ax.axis("off")

    def box(x, y, t, c, w=1.75, h=0.85, tc="white"):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.1", fc=c, ec="none"))
        ax.text(x + w / 2, y + h / 2, t, ha="center", va="center", color=tc, fontsize=7.8)
    for i, (a, b) in enumerate([("Prices", "Technicals"), ("Filings", "Fundamentals"), ("News", "Sentiment")]):
        box(0, 4.2 - i * 1.15, a, L, tc="black"); box(2.1, 4.2 - i * 1.15, b, G)
    box(4.2, 3.65, "Kronos\nforecast", A); box(4.2, 2.4, "Skip or\ndebate gate", L, tc="black")
    box(6.3, 3.65, "Bull", G); box(6.3, 2.4, "Bear", R)
    for x, t in ((8.4, "Blind\njudge"), (10.5, "Risk\nmanager"), (12.6, "Portfolio\nmanager")):
        box(x, 3.02, t, D)
    for x in (1.75, 3.85, 5.95, 8.05, 10.15, 12.25):
        ax.annotate("", (x + 0.35, 3.45), (x + 0.02, 3.45), arrowprops=dict(arrowstyle="->", lw=0.9, color="#444"))
    box(0, 0.75, "Journal: every prompt, answer, confidence, vote and final action", L, w=14.35, h=0.65, tc="black")
    save(fig, "fig1_pipeline.png")


def nvda():
    px = pickle.load(open("data/cache/signal_panel/prices.pkl", "rb"))  # local cache made by signal_panel_build.py
    g = pc.decisions(px); g = g[g.ticker == "NVDA"].sort_values("date")
    desk, hold = ((1 + x / 100).cumprod() * 100 for x in (g.pos * g.r, g.r))
    assert round(desk.iloc[-1]) == 184 and round(hold.iloc[-1]) == 304
    fig, ax = plt.subplots(figsize=(3.4, 2.1))
    w = range(1, len(g) + 1)
    ax.plot(w, hold, color="#777777", lw=1.3, ls="--"); ax.plot(w, desk, color="black", lw=1.6)
    ax.text(53.5, hold.iloc[-1], "Hold: $304", va="center", color="#555555"); ax.text(53.5, desk.iloc[-1], "Desk: $184", va="center", color="black")
    ax.set(xlabel="Week of 2024", ylabel="Value of $100", xlim=(1, 53))
    save(fig, "fig2_nvda.png")


def bars(name, labels, vals, colors, ylabel, ylim, fmt, w=3.4):
    fig, ax = plt.subplots(figsize=(w, 2.0))
    b = ax.bar(labels, vals, color=colors, width=0.55)
    ax.bar_label(b, fmt=fmt, padding=3); ax.set(ylabel=ylabel, ylim=ylim)
    save(fig, name)


pipeline(); nvda()
bars("fig3_auc.png", ["Up or down?", "Big move or small?"], [0.519, 0.786], [R, D], "AUC (0.5 = guessing)", (0.5, 0.9), "%.2f")
bars("fig4_ranker.png", ["2016 to 2019", "2020 to 2023", "2024 to 2026"], [1.531, 1.074, 1.353], [G] * 3, "% per month, after costs", (0, 2), "+%.2f")
