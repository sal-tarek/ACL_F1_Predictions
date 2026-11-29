"""Trial tool: see what each classifier guesses, with and without name replacing.

Usage:
    python trial.py "How did Norris do in 2023?" "Who won the 2019 German Grand Prix?"
    python trial.py --file trial_questions.txt     (one question per line)
"""

import sys

from classify_embed import build, classify_embed
from classify_rules import classify_rules
from examples import load_examples
from names import load_names
from preprocess import replace_names


def main(questions):
    names = load_names()
    examples = load_examples()

    # Two embedding setups: examples as written, and examples with names replaced.
    clf_plain = build(examples)
    replaced = {i: [replace_names(q, names)[0] for q in qs] for i, qs in examples.items()}
    clf_replaced = build(replaced)

    for q in questions:
        r_text, _ = replace_names(q, names)
        e1, ranked1 = classify_embed(q, clf_plain)
        e2, ranked2 = classify_embed(r_text, clf_replaced)
        print(f"\n{q}\n  replaced: {r_text}")
        print(f"  rules            : {classify_rules(q)}")
        print(f"  rules + replace  : {classify_rules(r_text)}")
        print(f"  embed            : {e1:25s} top: " + ", ".join(f"{i} {s:.2f}" for i, s in ranked1[:3]))
        print(f"  embed + replace  : {e2:25s} top: " + ", ".join(f"{i} {s:.2f}" for i, s in ranked2[:3]))


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["--file"]:
        args = [l.strip() for l in open(args[1], encoding="utf-8") if l.strip() and not l.startswith("#")]
    main(args or ["How did Norris do in 2023?"])
