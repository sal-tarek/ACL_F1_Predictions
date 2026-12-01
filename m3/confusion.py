"""Accuracy and confusion matrix for each of the 4 variants.

Rows = the correct intent, columns = what the classifier guessed
(plus an "unsure" column). The diagonal is the right answers; anything off
the diagonal shows which intents get mixed up.

Usage (from inside m3/):
    ../.venv/bin/python confusion.py                         # trial questions
    ../.venv/bin/python confusion.py --file set2.txt --plot  # also save PNGs to figures/
"""

import sys
from pathlib import Path

import pandas as pd

from run_trial import VARIANTS, load_labelled, predict_all

SHORT = {
    "driver_performance": "driver", "constructor_performance": "team",
    "head_to_head": "h2h", "race_circuit_facts": "race", "qualifying_grid": "quali",
    "pit_stops": "pit", "season_history": "season", "retirements": "retire",
    "out_of_scope": "oos", "podium_prediction": "predict", "driver_profile": "profile",
    "unsure": "unsure",
}
ORDER = list(SHORT)  # the 11 intents, then "unsure"


def matrix(correct, guessed):
    """Confusion matrix as a table with every intent as a row and column."""
    m = pd.crosstab(pd.Series([SHORT[c] for c in correct], name="correct"),
                    pd.Series([SHORT[g] for g in guessed], name="guessed"))
    rows = [SHORT[i] for i in ORDER if i != "unsure"]
    cols = [SHORT[i] for i in ORDER]
    return m.reindex(index=rows, columns=cols, fill_value=0)


def plot(m, title, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import seaborn as sns

    fig, ax = plt.subplots(figsize=(8, 6))
    sns.heatmap(m, annot=True, fmt="d", cmap="Blues", cbar=False, ax=ax)
    ax.set(title=title, xlabel="guessed", ylabel="correct")
    plt.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main(path, save_plots):
    items = load_labelled(path)
    correct = [c for c, _ in items]
    all_guesses = predict_all(items)

    for v in VARIANTS:
        guessed = [g[v] for g in all_guesses]
        right = sum(c == g for c, g in zip(correct, guessed))
        m = matrix(correct, guessed)
        print(f"\n=== {v}: accuracy {right}/{len(items)} = {right / len(items):.0%} ===")
        print(m.replace(0, ".").to_string())
        if save_plots:
            out = Path(__file__).resolve().parent / "figures"
            out.mkdir(exist_ok=True)
            plot(m, f"{v}: accuracy {right / len(items):.0%} ({Path(path).stem})",
                 out / f"confusion_{Path(path).stem}_{v.replace('+', '_')}.png")


if __name__ == "__main__":
    args = sys.argv[1:]
    path = args[args.index("--file") + 1] if "--file" in args else "trial_questions.txt"
    main(path, "--plot" in args)
