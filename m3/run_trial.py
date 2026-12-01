"""Run all 4 classifier variants on the trial questions and score them.

Variants: rules, rules + name replacing, embeddings, embeddings + name replacing.
Prints each question with the 4 guesses, then a summary per variant.

Usage (from inside m3/):
    ../.venv/bin/python run_trial.py
    ../.venv/bin/python run_trial.py --file other_questions.txt
"""

import sys

from classify_embed import build, classify_embed
from classify_rules import classify_rules
from examples import load_examples
from names import load_names
from preprocess import mentions_f1, replace_names

VARIANTS = ["rules", "rules+replace", "embed", "embed+replace"]


def load_labelled(path):
    """Read 'intent | question' lines. Skips blank lines and # comments."""
    items = []
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line and not line.startswith("#"):
            intent, question = line.split("|", 1)
            items.append((intent.strip(), question.strip()))
    return items


def short(intent):
    return intent[:22]


# Out-of-scope check (preprocess.mentions_f1): a message with no F1 name and no
# F1 word is out of scope, whatever the classifier says. Applied to all 4
# variants. Switch off to compare.
F1_CHECK = True


def predict_all(items, f1_check=None):
    """Run the 4 variants on labelled items. Returns one dict of guesses per item."""
    if f1_check is None:
        f1_check = F1_CHECK
    names = load_names()
    examples = load_examples()

    # Embeddings: one setup on set 1 as written, one on set 1 with names replaced.
    clf_plain = build(examples)
    replaced_examples = {i: [replace_names(q, names)[0] for q in qs] for i, qs in examples.items()}
    clf_replaced = build(replaced_examples)

    all_guesses = []
    for _, question in items:
        if f1_check and not mentions_f1(question, names):
            all_guesses.append({v: "out_of_scope" for v in VARIANTS})
            continue
        replaced = replace_names(question, names)[0]
        all_guesses.append({
            "rules": classify_rules(question),
            "rules+replace": classify_rules(replaced),
            "embed": classify_embed(question, clf_plain)[0],
            "embed+replace": classify_embed(replaced, clf_replaced)[0],
        })
    return all_guesses


def main(path):
    items = load_labelled(path)
    all_guesses = predict_all(items)

    results = {v: {"right": 0, "unsure": 0, "wrong": 0} for v in VARIANTS}

    print(f"{'correct':22s} | {'rules':22s} | {'rules+replace':22s} | {'embed':22s} | {'embed+replace':22s} | question")
    for (correct, question), guesses in zip(items, all_guesses):
        cells = []
        for v in VARIANTS:
            g = guesses[v]
            if g == correct:
                results[v]["right"] += 1
                cells.append(f"{'ok':22s}")
            elif g == "unsure":
                results[v]["unsure"] += 1
                cells.append(f"{'unsure':22s}")
            else:
                results[v]["wrong"] += 1
                cells.append(f"{short(g):22s}")
        print(f"{short(correct):22s} | " + " | ".join(cells) + f" | {question}")

    total = len(items)
    print(f"\n{'variant':15s} {'right':>6s} {'unsure':>7s} {'wrong':>6s} {'accuracy':>9s}")
    for v in VARIANTS:
        r = results[v]
        print(f"{v:15s} {r['right']:6d} {r['unsure']:7d} {r['wrong']:6d} {r['right'] / total:9.0%}")


if __name__ == "__main__":
    args = sys.argv[1:]
    path = args[1] if args[:1] == ["--file"] else "trial_questions.txt"
    main(path)
